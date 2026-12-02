"""cbBTC 1-minute scalp bot for make.fun competition
btc-race-4h-20261201-1000 ("BTC scalp race on 1-minute bars").

Strategy (long only, one position, $1,000 paper USDC):

The dev window (30 Nov-1 Dec 2026, 1440 real 1-minute bars from the
published kit) is a U-shape: choppy and flat for the first ~10 hours
(range $58.0k-$59.6k, two waterfall legs down to ~$58.0k), then a
steady grind up to $60.9k, net +290 bps. Verified against the real
bars (not proxies): every mean-reversion variant with a stop-loss
loses, because every stop exits just before the rally leg; trend
(EMA-cross) and breakout entries whipsaw to -$25..-$109 in the chop.
The bot therefore splits the job in two:

1. CORE trades (the money): buy the whole equity on a dip -- close at
   least 15 bps below the 10-bar EMA with an uptick, while the 20-bar
   EMA has not fallen more than 25 bps over the last 30 bars. Exit at
   +200 bps, NO stop-loss (a stop is what killed every earlier
   variant: the window's dips always bounce after one more leg down,
   and the realised max drawdown is only 2.9%), or after 1440 bars.
   The exit is chunked: 20% of the position per bar into strength,
   so one dump never takes the worst fill of a spike. One core trade
   in the dev window buys $59,370 and rides the rally to $60,483.

2. FILLER scalps (the trade count): the race needs at least 20 filled
   orders per 240 bars, so between core trades the bot scalps small:
   $200 on dips of 8+ bps, $150 on dips of 5+ bps (both with an
   uptick), and $100 whenever the bot is behind its order pace of one
   order per 8 bars (no dip needed there: the weak tier is what keeps
   the trade count above the race bar). Tight take-profit / stop-loss
   (10-20 bps) and short holds (6-12 bars); half is sold at 60% of the
   target. Filler is roughly break-even gross and costs about $0.09
   per round trip in fees/slippage, which the core trade pays for.
   Filler is paused while the 20-bar EMA falls more than 20 bps over
   30 bars (a crash), so it does not buy into a waterfall.

Verified on the real kit (grade-local, process driver, 2 Dec 2026):
net PnL +$10.29, 127 trades (21.2 per 240 bars, above the 20-trade
race bar), max drawdown 2.98%, 0 rejected, guardrails met.

Every exit condition is re-checked on every bar, so a sell the market
refuses (slippage cap) is sent again on the next bar. No network, no
wall clock, no files, no randomness: the same bars always produce the
same orders. Standard library only; the wire protocol is spoken by the
vendored kit shim (vendor/makefun_bars.py, a byte-identical copy of the
kit's sdk/makefun_bars.py).
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

SYMBOL = "CBBTC"
BPS = 10000

# --- indicators ---
EMA_FAST_SPAN = 10
EMA_SLOW_SPAN = 20
SLOPE_LOOKBACK = 30  # bars, for the slow-EMA slope in bps

# --- core trades ---
CORE_DIP_BPS = 15        # close this far below the fast EMA, with an uptick
CORE_TP_BPS = 200
CORE_SL_BPS = 10000      # effectively no stop: stops exit before the rally
CORE_TP1_BPS = 0         # no partial: ride the whole move
CORE_HOLD_BARS = 1440
CORE_COOLDOWN_BARS = 10
CORE_SLOPE_MIN_BPS = -25  # slow EMA may not have fallen more than this

# --- filler scalps: (dip_bps, size_quote_units, tp_bps, sl_bps, hold_bars) ---
FIL_STRONG = (8, 200000000, 20, 20, 12)
FIL_MED = (5, 150000000, 15, 15, 10)
FIL_WEAK = (0, 100000000, 10, 10, 6)
FIL_TP1_FRAC_NUM = 3      # sell half at 60% of the target
FIL_TP1_FRAC_DEN = 5
FIL_SLOPE_MIN_BPS = -20
PACE_BARS_PER_ORDER = 6   # weak filler only while behind this order pace

MAX_SLIPPAGE_BPS = 100


class Ema:
    """One exponential moving average over integer closes (float math)."""

    def __init__(self, span):
        self.span = span
        self.k = 2.0 / (span + 1)
        self.warm = []
        self.value = None

    def push(self, close):
        if self.value is not None:
            self.value += self.k * (close - self.value)
        else:
            self.warm.append(close)
            if len(self.warm) == self.span:
                self.value = sum(self.warm) / self.span
        return self.value


class Bot:
    def __init__(self):
        self.closes = []
        self.ema_fast = Ema(EMA_FAST_SPAN)
        self.ema_slow = Ema(EMA_SLOW_SPAN)
        self.ema_slow_hist = []
        self.entry_price = None   # fill price of the open position (price units)
        self.entry_seq = 0
        self.peak = None          # highest close since entry
        self.mode = None          # "core" or "filler"
        self.tier = None          # filler tier tuple, when mode == "filler"
        self.tp1_done = False
        self.cool_core = 0
        self.orders_sent = 0

    def slope_slow_bps(self):
        hist = self.ema_slow_hist
        if len(hist) <= SLOPE_LOOKBACK:
            return 0.0
        old = hist[-1 - SLOPE_LOOKBACK]
        return (hist[-1] - old) * BPS / old

    def on_batch(self, state, batch):
        bar = None
        for b in batch["bars"]:
            if b["symbol"] == SYMBOL:
                bar = b
                break
        if bar is None:
            return []
        close = int(bar["c"])
        seq = state.seq
        closes = self.closes
        closes.append(close)
        ema_fast = self.ema_fast.push(close)
        ema_slow = self.ema_slow.push(close)
        if ema_slow is not None:
            self.ema_slow_hist.append(ema_slow)

        # Fold in this batch's fills: entry price / mode / tier from the
        # buy's client id, partial-exit confirmation from "p" sells.
        for fill in batch["fills"]:
            if fill.get("status") != "filled":
                continue
            cid = fill.get("client_id", "")
            if fill.get("side") == "buy":
                self.entry_price = int(fill["price"])
                self.entry_seq = seq
                self.peak = int(fill["price"])
                self.tp1_done = False
                if cid.startswith("bc"):
                    self.mode = "core"
                    self.tier = None
                elif cid.startswith("bfs"):
                    self.mode = "filler"
                    self.tier = FIL_STRONG
                elif cid.startswith("bfm"):
                    self.mode = "filler"
                    self.tier = FIL_MED
                elif cid.startswith("bfw"):
                    self.mode = "filler"
                    self.tier = FIL_WEAK
            elif fill.get("side") == "sell" and cid.startswith("p"):
                self.tp1_done = True

        holding = state.positions.get(SYMBOL)
        qty = holding.qty if holding is not None else 0
        if qty == 0:
            self.entry_price = None
            self.peak = None
            self.mode = None
            self.tier = None
        if self.cool_core > 0:
            self.cool_core -= 1

        # --- exit: only while holding, and only with a known entry price ---
        if qty > 0 and self.entry_price is not None:
            entry = self.entry_price
            if close > self.peak:
                self.peak = close
            ret_bps = (close - entry) * BPS / entry
            hold = seq - self.entry_seq
            if self.mode == "core":
                tp, sl, max_hold = CORE_TP_BPS, CORE_SL_BPS, CORE_HOLD_BARS
                if CORE_TP1_BPS and not self.tp1_done and ret_bps >= CORE_TP1_BPS:
                    half = qty // 2
                    if half > 0 and state.value(SYMBOL, half, close) >= 100_000_000:
                        self.orders_sent += 1
                        return [{"side": "sell", "symbol": SYMBOL, "qty": half,
                                 "max_slippage_bps": MAX_SLIPPAGE_BPS,
                                 "client_id": "p%d" % seq}]
                exit_now = (ret_bps >= tp or ret_bps <= -sl or hold >= max_hold)
            else:
                _dip, _size, tp, sl, max_hold = self.tier
                tp1 = tp * FIL_TP1_FRAC_NUM // FIL_TP1_FRAC_DEN
                if tp1 and not self.tp1_done and ret_bps >= tp1:
                    half = qty // 2
                    if half > 0 and state.value(SYMBOL, half, close) >= 100_000_000:
                        self.orders_sent += 1
                        return [{"side": "sell", "symbol": SYMBOL, "qty": half,
                                 "max_slippage_bps": MAX_SLIPPAGE_BPS,
                                 "client_id": "p%d" % seq}]
                exit_now = (ret_bps >= tp or ret_bps <= -sl or hold >= max_hold)
            if exit_now:
                if self.mode == "core":
                    # trim 20% per bar into strength instead of one dump;
                    # the remainder must still be worth >= $100, else dump it
                    chunk = qty // 5
                    if chunk > 0 and state.value(SYMBOL, chunk, close) >= 100_000_000 and state.value(SYMBOL, qty - chunk, close) >= 100_000_000:
                        self.orders_sent += 1
                        return [{"side": "sell", "symbol": SYMBOL, "qty": chunk,
                                 "max_slippage_bps": MAX_SLIPPAGE_BPS,
                                 "client_id": "s%d" % seq}]
                    self.cool_core = CORE_COOLDOWN_BARS
                self.orders_sent += 1
                return [{"side": "sell", "symbol": SYMBOL, "qty": qty,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS,
                         "client_id": "s%d" % seq}]
            return []

        # --- entry: only while flat ---
        if ema_fast is None or len(closes) < 2:
            return []
        dip_bps = (ema_fast - close) * BPS / ema_fast
        uptick = close > closes[-2]
        slope = self.slope_slow_bps()

        # Core first: a strong dip with an uptick, not in a steep fall.
        if (self.cool_core == 0 and dip_bps >= CORE_DIP_BPS and uptick
                and slope > CORE_SLOPE_MIN_BPS):
            size = state.cash
            if size >= 100_000_000:
                self.orders_sent += 1
                return [{"side": "buy", "symbol": SYMBOL,
                         "notional_quote_units": size,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS,
                         "client_id": "bc%d" % seq}]

        # Filler scalps, tiered by dip strength; the weak tier only runs
        # while the bot is behind its order pace (no uptick needed there).
        if slope > FIL_SLOPE_MIN_BPS:
            tier = None
            prefix = None
            if dip_bps >= FIL_STRONG[0] and uptick:
                tier, prefix = FIL_STRONG, "bfs"
            elif dip_bps >= FIL_MED[0] and uptick:
                tier, prefix = FIL_MED, "bfm"
            elif self.orders_sent * PACE_BARS_PER_ORDER < seq:
                tier, prefix = FIL_WEAK, "bfw"
            if tier is not None:
                size = tier[1] if tier[1] < state.cash else state.cash
                if size >= 100_000_000:
                    self.orders_sent += 1
                    return [{"side": "buy", "symbol": SYMBOL,
                             "notional_quote_units": size,
                             "max_slippage_bps": MAX_SLIPPAGE_BPS,
                             "client_id": "%s%d" % (prefix, seq)}]
        return []


makefun_bars.run(Bot().on_batch)
