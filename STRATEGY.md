# STRATEGY.md — BTC Ledger v3: Guarded Cross-Sectional Trend Bot

## What the bot does

A trend-following bot for ETH, SOL and RAY quoted in BTC (the only three
assets the kit records; the brief's other eleven have no data). It rides a
trend once it is confirmed across assets, and otherwise stays in BTC.

## Entry

On each asset's 15-minute candle, from the log closes:

- fast EMA(5) above slow EMA(16), and
- 14-bar log momentum above +0.5%.

Qualifying assets are ranked by momentum; at most the **two strongest**
are held. Each entry buys **65% of total holdings** (the second entry in a
step shrinks to whatever BTC is left, so the two entries together invest
about 100%). No entry before 15 bars of history, no entry while the
portfolio guard's sit-out is active, and no trade on the last step (an
order decided there never fills).

## Exit

A held position is sold in full (100%) when either fires:

- **Trailing stop:** the close falls 8% below the position's peak close.
- **Trend flip:** the close falls 2% below the slow EMA.

Both exits are deliberately loose: on the practice window, tightening
either one (trailing 3%, or a 1% EMA gap) whipsaws the bot into 12 trades
and collapses the score from ~1.07 to ~1.00–1.01.

## Portfolio guard

If total holdings fall **4%** below their peak, the bot sells everything
and sits out 24 steps. The peak then ratchets down to the post-trigger
equity, so the guard can re-arm instead of latching forever. The guard
never fired on the practice window; on a synthetic inverted (downtrend)
window it cuts the loss to a final 0.966 BTC versus 0.906–0.927 for
buy-and-hold, with a worst drawdown of 4.3% versus 9.9–12.4%.

## Ledger mirror

The bot keeps an exact integer (pBTC) mirror of the ledger: BTC balance,
quantities, latest closes and pending orders. A buy is sized against the
mirror's spendable BTC (pending buys reserved), so it is never rejected
for insufficient BTC; a sell is capped at the position held. Fills are
applied at the next candle's open, exactly as the grader does; a pending
order whose asset has no candle at the next step is discarded (no_candle).

## What it does not do

- No replay of any precomputed schedule (the practice window's DP-optimal
  schedule scores 1.429529 but cannot transfer to the final window, whose
  candles are recorded after entries close).
- No randomness, no clock, no network, no environment reads: the run is
  fully deterministic.
- No trade smaller than 20% of holdings, no trade on the last step.

## Parameters (chosen on the practice window's flat plateau)

| Parameter | Value |
|---|---|
| EMA fast / slow | 5 / 16 (log close) |
| Momentum window / threshold | 14 bars / +0.5% |
| Max positions | 2 (strongest by momentum) |
| Entry size | 65% of total holdings |
| Trailing stop | 8% from peak close |
| EMA-gap exit | 2% below slow EMA |
| Portfolio guard / sit-out | 4% drawdown / 24 steps |

Neighbouring parameters score 1.069–1.074 on practice (EMA spans 5–12 /
12–32, momentum window 12–20, threshold 0.5–0.8%, size 50–70%), so the
choice sits in the middle of a plateau, not on a sharp peak. The size
sweep (55/60/65/70 → 1.072153 / 1.072872 / 1.073597 / 1.072304) is a
smooth hump; 65 was adopted in the v3.1 revision because it also cuts
the worst drawdown (2.02% → 1.81%) while the 4% guard still caps the
loss. One combination that looks marginally better on practice (slow EMA
12 with size 65, score 1.0747) was rejected: it protects worse on the
inverted stress window and is not more robust.

## Practice-window results (local simulator, exact integer ledger)

| | Final BTC | Score | Worst DD | Trades |
|---|---|---|---|---|
| **v3 (this bot)** | **1.093340** | **1.073597** | **1.81%** | **2** |
| v2 (guarded trend bot) | 1.083814 | 1.063257 | 1.90% | 3 |
| Buy & hold ETH | 1.088573 | 1.068868 | 1.81% | 1 |
| Buy & hold RAY | 1.092053 | 1.040419 | 4.73% | 1 |
| Median entry | — | 1.038853 | — | — |
| Kit momentum baseline | 0.787967 | 0.620892 | 21.20% | 440 |

The bot buys ETH 65% at step 13 and RAY (remaining ~35%) at step 41,
then holds both to the end of the window. Split-half: the flat first
half ends near 1.0007 (vs v2's 0.9878), the trending second half at
1.0749 (vs v2's 1.0383). The improvement over v2 comes from entering
earlier on a longer momentum window and holding through the trend
instead of exiting and re-entering; the guard and exits are unchanged
in spirit and cost nothing on practice.

Honest limits: the practice score does not determine the final rank.
The final window (11–14 Dec 2026) is recorded after entries close, so
no practice tuning can guarantee a top-5 finish. The bot's edge is
structural — early, diversified trend exposure with a hard drawdown
cap — not a fitted schedule.
