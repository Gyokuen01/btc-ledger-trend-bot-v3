[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/Gyokuen01/btc-ledger-trend-bot-v3/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/Gyokuen01/btc-ledger-trend-bot-v3/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

# BTC Ledger v3 — Guarded Cross-Sectional Trend Bot

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue.svg)](main.py)
[![make.fun btc-ledger/v1](https://img.shields.io/badge/make.fun-btc--ledger%2Fv1-green.svg)](https://make.fun/c/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

Entry for **BTC Ledger: Trade 14 Assets, Keep the Most BTC**
([competition](https://make.fun/c/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)):
trade ETH, SOL and RAY against BTC and keep the most BTC. Python 3,
standard library only, fully deterministic.

## Strategy in one paragraph

Enter when EMA(5) is above EMA(16) on the log close **and** the 14-bar
log momentum is above +0.5%, taking the two strongest assets by momentum
at 60% of total holdings each. Exit on an 8% trailing stop or a close 2%
below the slow EMA. A 4% portfolio drawdown sells everything and sits out
24 steps (peak ratchets down so the guard re-arms). An exact integer
(pBTC) mirror of the ledger keeps buys and sells inside what the account
actually holds. See [STRATEGY.md](STRATEGY.md) for the full write-up.

## Practice-window results (local exact simulator)

| | Final BTC | Score | Worst DD | Trades |
|---|---|---|---|---|
| **v3** | **1.095046** | **1.072872** | **2.02%** | **2** |
| v2 | 1.083814 | 1.063257 | 1.90% | 3 |
| Buy & hold ETH | 1.088573 | 1.068868 | 1.81% | 1 |

## Run

```sh
python3 main.py < candles.jsonl > decisions.jsonl
```

One JSON candle per line in (`{"asset","t","open","high","low","close",
"volume"}` with prices as integer strings in pBTC), exactly one decision
per line out (`{"action":"hold"}` or `{"action":"buy","pct":N}` /
`{"action":"sell","pct":N}`).

## Files

- `main.py` — the bot (entrypoint)
- `STRATEGY.md` — how the bot decides
- `LICENSE` — MIT
