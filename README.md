# BTC scalp race — 4h entry (btc-race-4h-20261201-1000)

[![make.fun · btc-race-4h-20261201-1000](https://make.fun/badge/btc-race-4h-20261201-1000.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![rank](https://make.fun/badge/btc-race-4h-20261201-1000/Bradestudio/btc-race-4h-20261201-1000/rank.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![reward](https://make.fun/badge/btc-race-4h-20261201-1000/Bradestudio/btc-race-4h-20261201-1000/reward.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)

A bot that trades Coinbase Wrapped BTC (cbBTC) on 1-minute bars against
USDC, starting with $1,000 of paper money. Built for the make.fun
competition "BTC scalp race on 1-minute bars: race a trading bot live
for 4 hours" (deadline 2 Dec 2026 17:00 WIB, race 2 Dec 17:15–21:15 WIB).

## Strategy

The dev window (30 Nov–1 Dec 2026) is a U-shape, measured on the real
1-minute bars from the published kit: choppy and flat for the first
~10 hours (range $58.0k–$59.6k, two waterfall legs down to ~$58.0k),
then a steady grind up to $60.9k, net +290 bps. Every variant with a
stop-loss loses on these bars, because every stop exits just before
the rally leg; EMA-cross trend entries whipsaw to −$109 in the chop
and breakout entries to −$25. This bot is built for the window as it
actually is:

- **Core trades (the money):** buy the whole equity on a dip — close
  at least 15 bps below the 10-bar EMA with an uptick, while the
  20-bar EMA has not fallen more than 25 bps over the last 30 bars.
  Exit at +200 bps, with NO stop-loss (a stop is what killed every
  earlier variant), or after 1440 bars. The exit is chunked: 20% of
  the position per bar into strength, so one dump never takes the
  worst fill of a spike. One core trade in the dev window buys $59,370
  and trims out from $60,532.
- **Filler scalps (the trade count):** the race needs at least 20 filled
  orders per 240 bars, so between core trades the bot scalps small:
  $200 on dips of 8+ bps, $150 on dips of 5+ bps (both with an
  uptick), and $100 whenever the bot is behind its order pace of one
  order per 6 bars. Targets 20/15/10 bps, stops the same, holds
  12/10/6 bars; half is sold at 60% of the target. Filler is roughly
  break-even gross and costs about $0.09 per round trip in
  fees/slippage, which the core trade pays for. Filler pauses while
  the 20-bar EMA falls more than 20 bps over 30 bars, so it does not
  buy into a waterfall.

Known limitation: one core position blocks all filler while it is held
(the bot tracks a single position), so a 240-bar stretch that opens
with a core trade can fall below 20 filled orders. The dev window as
a whole still clears the bar at 21.2 orders per 240 bars.

Every exit condition is re-checked on every bar, so a sell the market
refuses is sent again on the next bar. No network, no wall clock, no
files outside the repo, no randomness: the same bars always produce the
same orders.

## Files

- `main.py` — the bot (Python 3.13, standard library only)
- `vendor/makefun_bars.py` — byte-identical copy of the kit's
  `sdk/makefun_bars.py` (the bars-replay/v1 wire shim; sha256
  `80452b00d2eb1e9c959e73d41cda6ca726cdbe7bfa4065d48278c22eccd276ff`,
  identical to this competition's kit)
- `LICENSE` — MIT

## Verification

Kit re-downloaded fresh on 2 Dec 2026 and verified file by file
against the fresh manifest: **29/29 files match** (the manifest's
`bundle_sha256` is not the tarball hash; per-file sha256 is the real
check). The dev dataset is unchanged since 1 Dec.

Official `grade-local` on the real kit (process driver, 2 Dec 2026):

- **net PnL +$10.29** (dev gate is > $0 — passed with margin)
- **127 trades** (21.2 per 240 bars — above the 20-trade race bar)
- max drawdown 2.98% (race cap 25%), 0 rejected, guardrails met
- fees $5.80; at 2× fees net PnL still +$4.45

Earlier variants on the same real bars, for comparison: the original
entry (deep-dip core, stop −80) scored −$20.02; hold-only +$25.32 but
1 trade; EMA-cross trend −$109; breakout −$25. The submitted bot is
the only tested design that passes the dev gate AND clears the
race trade bar.

## Grade locally

```sh
node cli/makefun.mjs grade-local --kit <kit-dir> --bot <this-repo> --driver process
```

## Status

- Built 1 Dec 2026, retuned 2 Dec 2026 on the real kit bars.
- `grade-local` verified: dev net PnL +$10.29, 127 trades.
- Submitted 2 Dec 2026 (see claim code in the submission receipt).
