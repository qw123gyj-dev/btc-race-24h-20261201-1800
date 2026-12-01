# Breakout Rider — a cbBTC trend bot for make.fun

[![make.fun](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/qw123gyj-dev/btc-race-24h-20261201-1800/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/qw123gyj-dev/btc-race-24h-20261201-1800/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)

Entry for [Race a BTC trading bot live for 24 hours](https://make.fun/bounty/btc-race-24h-20261201-1800)
(`btc-race-24h-20261201-1800`): a long-only bot trading Coinbase Wrapped BTC
(cbBTC) against USDC on 1-minute bars, starting from 1,000 USDC of paper money.

## Strategy

One-minute BTC bars are mostly noise (about 7 bps of wiggle per minute) while a
full-size round trip costs about 26 bps in fees, slippage and impact — so a bot
that reacts to every wiggle bleeds itself dry. This bot waits, sometimes for
hours, for a genuine uptrend to declare itself, rides it with its whole stake,
and gets out when the trend rolls over.

- **Entry** (flat only): the close beats the highest close of the previous
  60 bars **and** EMA(30) sits above EMA(120), with at least 30 bars since
  the last exit. Full-size buy: the whole cash balance.
- **Exit** (whole position): a **1.0% trailing stop** below the highest close
  since entry, or a **1.5% hard stop** under the fill cost. No partial exits,
  no re-entry while holding, no new entries in the final 60 bars of the
  window.
- **Why no EMA-cross exit:** it was tried and dropped — on the dev window it
  cut two winners short and cost more than it saved.

## Dev-window result (kit `grade-local`, process driver, Python 3.13)

| Metric | Value |
| --- | --- |
| Net PnL | **+36.78 USDC** |
| Trades | 2 (one round trip) |
| Max drawdown | 1.22% |
| Fees paid | 0.81 USDC |
| Determinism | L1 reproduced: yes |

For comparison on the same window: buy-and-hold +25.26, momentum baseline
+29.67, EMA-cross baseline −107.37. The bot bought the recovery after the
early dip (~58,430), rode the grind up, and banked it on the trailing stop
near the top (~61,000), then stayed in cash through the late fade.

## Files

- `main.py` — the bot (Python 3.13, standard library only). Speaks
  `agent-fun/bars-replay/v1` through the vendored shim.
- `vendor/makefun_bars.py` — byte-for-byte copy of the kit's Python SDK shim.
- `LICENSE` — MIT.

## Run

```sh
python3 main.py   # reads newline-delimited JSON on stdin, replies on stdout
```

No network, no wall clock (time is bar time), no files outside the repo, no
randomness: the same bars always produce the same orders.
