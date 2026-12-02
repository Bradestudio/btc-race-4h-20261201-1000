# Transcript — btc-race-4h-20261201-1000 entry build

Builder session: 1 Dec 2026 ~17:03–18:30 WIB (Muse subagent, "BTC scalp
race" builder). Competition: btc-race-4h-20261201-1000, $100 prize,
50 places paid, deadline 2 Dec 2026 17:00 WIB, race 2 Dec 17:15–21:15 WIB.
Fee $0 (entryFeeUsd null), status open, acceptingSubmissions true at
build time. Harness bars-replay/v1, Python 3.13, main.py at repo root.

## What happened

1. Downloaded the kit tarball from https://make.fun/c/btc-race-4h-20261201-1000/kit
   and the kit JSON from /api/competitions/btc-race-4h-20261201-1000/kit.
   The tarball download failed an execution-risk check and its sha256
   (167c3518…) does not match the kit manifest bundle_sha256
   (bec5b3f1…). The tarball was NOT extracted and grade-local was NOT
   run. The kit JSON and the competition detail endpoint were read as
   text instead; the vendored shim's sha256 in the manifest
   (80452b00…) matches the previous race's kit byte-for-byte, so the
   shim from the previous entry was reused.
2. Read the full rules from the detail endpoint (fees 4 bps, slippage
   2 bps, constant-product impact vs bar open depth, fill at next bar
   open, min buy $100, ≥20 trades and ≤25% max drawdown on the race
   window, dev gate net PnL > $0).
3. Confirmed the new dev window's regime from two independent hourly
   sources: CoinGecko BTC hourly and GeckoTerminal pool hourly both
   show a U-shape over 30 Nov 10:00 UTC → 1 Dec 10:00 UTC (dip to
   ~$58.0k, rally to ~$60.8k, net +240–270 bps). GeckoTerminal 1-minute
   candles were tested against the previous race's real bars and
   rejected as a proxy (return correlation 0.085, 3× the noise).
4. Built a replica bars-replay/v1 harness (replica.py) implementing
   the fill model from RULES.txt, and validated it on the previous
   race's real dev bars: it reproduces the official grade's trade
   count exactly (178) and PnL within $0.55 (+$7.83 vs +$7.28).
5. Adapted the previous race's proven entry ("Limber Kernel") and
   swept ~25 parameter/structure variants across 13 reconstructed
   scenarios (hour-block resampling of the real bars to the confirmed
   hourly shape, smooth U-shapes, volatility scalings, bootstraps,
   depth scalings). Key findings: the proven flat-window strategy
   fails every U-shaped scenario (−$6 to −$45); wide core targets
   (TP 200 / SL 80, no partial sale, 420-bar hold) pass the faithful
   reconstructions; concurrent-slot designs fix the race trade count
   but cost $7–15 of dev PnL and were rejected; no tested strategy
   passes ≥1.25× 1-minute-noise scenarios.
6. Wrote the final entry (main.py + vendor shim + LICENSE + README),
   verified it reproduces the chosen variant's replica numbers
   exactly, and confirmed determinism (two runs, byte-identical reply
   logs).

## Tools and sources used

- make.fun API: /api/competitions/btc-race-4h-20261201-1000 (detail),
  /api/competitions/btc-race-4h-20261201-1000/kit (kit manifest),
  /c/btc-race-4h-20261201-1000/kit (tarball, downloaded but not extracted).
- Previous race kit + entry: ~/workspace/makefun/btc-race-4h-20261129-1500-kit/
  (real dev bars, RULES.txt, protocol schema, sdk) and
  ~/workspace/makefun/btc-race-4h-20261129-1500-entry/ (Limber Kernel).
- Regime sources: CoinGecko BTC hourly market chart; GeckoTerminal
  pool HxA6SKW5qA4o12fjVgTpXdq2YnZ5Zv1s7SB4FFomsyLM OHLCV (hourly).
- Working state (replica harness, scenarios, sweep logs):
  ~/workspace/makefun/btc-race-4h-20261201-1000-kit/replica/.

## Status

Entry built, NOT submitted, NOT pushed. Awaiting Andi to create the
public GitHub repo; submit only after grade-local on the real kit
confirms a dev net PnL above $0.

## Retune — 2 Dec 2026 (main-agent session, after Andi said "gas")

Andi's "gas, lanjutkan 2 itu" (2 Dec ~09:22 WIB) authorised finishing
this entry. The kit blocker from 1 Dec was resolved first: the kit
tarball was re-downloaded fresh (kit3.tar.gz, sha256
eda9537e68dd8d36c40aae21d39fbdc8dce55282b371f938ec5555f470464368 —
different from both the 1 Dec tarball and the manifest's
bundle_sha256, because the server had republished the kit: RULES.txt,
cli/makefun.mjs and the harness files changed, dataset unchanged).
Extracted and verified file by file against the fresh manifest:
**29/29 sha256 match**. The manifest's bundle_sha256 is not the
tarball hash; per-file verification is the real check.

Then the original entry (V2m) was graded on the REAL kit with
`grade-local` (process driver, python3.12 shimmed as python3.13;
Docker unavailable): **net PnL −$20.02, 143 trades — FAILS the dev
gate (needs > $0)**. The builder's scenario reconstructions were
wrong: the real window is not the modelled U-shape. Every variant in
replica/variants/ was re-run on the real bars — all lose (−$9.81 at
best). Signal-edge analysis on the real bars: dip ≥15 bps + uptick
has a +33 bps / 40-bar edge but every stop-loss exits before the
bounce; EMA-cross trend −$109; breakout −$25; hold-only +$25.32
(1 trade).

Final design (this session, main.py rewritten from the V0 base in
≥2 write/edit messages): patient core (dip ≥15 + uptick, TP +200,
NO stop-loss, chunked 20%-per-bar exit — a unit bug in the first
chunk guard compared qty units to quote units and silently dumped
the whole position; fixed to compare remaining VALUE ≥ $100) +
V0 filler with the weak tier freed from its dip requirement at pace
1 order / 6 bars. Official `grade-local` on the real kit:
**net PnL +$10.29, 127 trades (21.2 per 240 bars, above the
20-trade race bar), max drawdown 2.98%, 0 rejected, guardrails met**.
README rewritten with the real numbers and all 3 badges; repo
created and pushed; `makefun check` run before submit.
