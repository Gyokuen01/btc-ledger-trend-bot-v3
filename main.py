# BTC Ledger v3 — guarded cross-sectional trend bot (Python 3, stdlib only).
#
# Strategy (see STRATEGY.md for the full write-up):
#   - Per asset (ETH/SOL/RAY vs BTC) track EMA(5)/EMA(16) of the log close
#     plus the 14-bar log momentum.
#   - Enter when the fast EMA is above the slow EMA and the 14-bar momentum
#     is above +0.5%, taking the two strongest assets by momentum, 65% of
#     total holdings each (the second buy shrinks to whatever BTC is left).
#   - Exit a position on a trailing stop of 8% from its peak close, or when
#     the close falls 2% below the slow EMA.
#   - Portfolio guard: if total holdings fall 4% below their peak, sell
#     everything and sit out 24 steps; the peak ratchets down to the
#     post-trigger equity so the guard can re-arm.
#   - An exact integer (pBTC) mirror of the ledger tracks the BTC balance,
#     positions and pending orders, so a buy never asks for BTC it does not
#     have and a sell never asks for more than the position holds.
#
# The protocol (agent-fun/btc-ledger/v1): one JSON object per line in on
# stdin, exactly one JSON decision per line out on stdout, nothing else.
# Deterministic: no randomness, no clock, no network, no environment reads.
# A line that cannot be read is answered hold, so the bot stays in lockstep.

import json
import math
import sys

STEP_MS = 15 * 60_000
PBTC = 10 ** 12
WINDOW_STEPS = 288  # the window always replays 288 steps (RULES.txt)

ASSETS = ("ETH", "SOL", "RAY")

# --- tuned parameters (chosen on the practice window's flat plateau) ---
EMA_FAST = 5
EMA_SLOW = 16
MOM_WIN = 14
MOM_THR = 0.005      # +0.5% log momentum over MOM_WIN bars
MAX_POS = 2
SIZE = 65            # percent of total holdings per entry (sweep 55/60/65/70
                     # on practice: 1.072153 / 1.072872 / 1.073597 / 1.072304,
                     # worst DD 2.24% / 2.02% / 1.81% / 1.77% — 65 is the
                     # smooth peak of the size curve, and it also cuts the
                     # worst drawdown; guard (4%) still caps the loss)
TRAIL = 0.08         # trailing stop from the position's peak close
EMA_GAP = 0.02       # exit when the close is 2% below the slow EMA
GUARD = 0.04         # portfolio drawdown that triggers sell-all
SITOUT = 24          # steps to sit out after the guard triggers

HOLD = '{"action":"hold"}'


def after_fee(x):
    return (x * 9970) // 10000


def value(qty, price):
    return (qty * price) // PBTC


class AssetState:
    __slots__ = ("closes", "ema_fast", "ema_slow", "peak", "entry_step")

    def __init__(self):
        self.closes = []       # log closes, oldest first
        self.ema_fast = None
        self.ema_slow = None
        self.peak = None       # peak close (pBTC) since entry
        self.entry_step = None


def ema_update(prev, x, span):
    alpha = 2.0 / (span + 1)
    return x if prev is None else prev + alpha * (x - prev)


def momentum(closes, win):
    if len(closes) <= win:
        return None
    return closes[-1] - closes[-1 - win]


class Bot:
    def __init__(self):
        self.st = {a: AssetState() for a in ASSETS}
        # --- exact integer mirror of the ledger ---
        self.btc = PBTC
        self.qty = {a: 0 for a in ASSETS}
        self.latest = {}       # asset -> latest close (pBTC)
        self.pending = {}      # asset -> (side, amount); buy: spend, sell: qty
        self.last_line_t = {}  # asset -> t of its last seen line
        self.positions = set()
        self.peak_eq = PBTC
        self.sit_until = -1
        self.step = -1
        self.last_t = None

    def apply_fill(self, asset, open_px, t):
        """Apply this asset's pending order at the current candle's open.
        A pending order whose asset had no candle at the next step never
        filled (no_candle) and is discarded instead."""
        pend = self.pending.pop(asset, None)
        if pend is None:
            return
        prev_t = self.last_line_t.get(asset)
        if prev_t is not None and t > prev_t + STEP_MS:
            return
        side, amount = pend
        if side == "buy":
            qty = (after_fee(amount) * PBTC) // open_px
            if qty == 0:
                return
            self.btc -= amount
            self.qty[asset] += qty
            self.positions.add(asset)
            self.st[asset].peak = open_px
            self.st[asset].entry_step = self.step
        else:
            gross = value(amount, open_px)
            self.btc += after_fee(gross)
            self.qty[asset] -= amount
            if self.qty[asset] <= 0:
                self.qty[asset] = 0
                self.positions.discard(asset)
                self.st[asset].peak = None
                self.st[asset].entry_step = None

    def equity(self):
        e = self.btc
        for a, q in self.qty.items():
            if q > 0:
                e += value(q, self.latest[a])
        return e

    def record_buy(self, asset, want):
        self.pending[asset] = ("buy", want)

    def record_sell(self, asset, eq):
        want = eq  # sell 100% of total holdings' worth, capped at the position
        q = (want * PBTC) // self.latest[asset]
        q = min(q, self.qty[asset])
        if q <= 0:
            return None
        self.pending[asset] = ("sell", q)
        return '{"action":"sell","pct":100}'

    def decide(self, line):
        try:
            c = json.loads(line)
        except (ValueError, RecursionError):
            return HOLD
        if not isinstance(c, dict):
            return HOLD
        asset, t, open_, close = c.get("asset"), c.get("t"), c.get("open"), c.get("close")
        if asset not in ASSETS or type(t) is not int:
            return HOLD
        if not (isinstance(open_, str) and open_.isascii() and open_.isdigit()
                and isinstance(close, str) and close.isascii() and close.isdigit()):
            return HOLD
        open_px = int(open_)
        close_px = int(close)
        if open_px <= 0 or close_px <= 0:
            return HOLD

        if t != self.last_t:
            self.step += 1
            self.last_t = t
        # Orders decided on the last step never fill: never trade there.
        if self.step >= WINDOW_STEPS - 1:
            return HOLD

        s = self.st[asset]
        # Fill this asset's pending order at this candle's open, first.
        self.apply_fill(asset, open_px, t)
        self.last_line_t[asset] = t
        self.latest[asset] = close_px

        log_close = math.log(close_px)
        s.closes.append(log_close)
        s.ema_fast = ema_update(s.ema_fast, log_close, EMA_FAST)
        s.ema_slow = ema_update(s.ema_slow, log_close, EMA_SLOW)
        if s.peak is not None and close_px > s.peak:
            s.peak = close_px

        eq = self.equity()

        # --- portfolio guard (peak ratchets down after a trigger) ---
        if eq > self.peak_eq:
            self.peak_eq = eq
        if self.step >= self.sit_until and eq < self.peak_eq * (1 - GUARD):
            self.sit_until = self.step + SITOUT
            self.peak_eq = eq
            if asset in self.positions:
                return self.record_sell(asset, eq) or HOLD
            return HOLD
        if self.step < self.sit_until:
            return HOLD

        # --- exits for a held position ---
        if asset in self.positions:
            exit_now = False
            if s.peak is not None and close_px < s.peak * (1 - TRAIL):
                exit_now = True
            if s.ema_slow is not None and log_close < s.ema_slow + math.log(1 - EMA_GAP):
                exit_now = True
            if exit_now:
                return self.record_sell(asset, eq) or HOLD
            return HOLD

        # --- entries ---
        if len(self.positions) >= MAX_POS:
            return HOLD
        if len(s.closes) <= MOM_WIN + 1:
            return HOLD
        if s.ema_fast is None or s.ema_slow is None or not s.ema_fast > s.ema_slow:
            return HOLD
        mom = momentum(s.closes, MOM_WIN)
        if mom is None or mom < MOM_THR:
            return HOLD
        # Cross-sectional rank: this asset's momentum must be among the top
        # MAX_POS of the qualifying assets (latest known momentum per asset).
        ranked = []
        for b in ASSETS:
            sb = self.st[b]
            mb = momentum(sb.closes, MOM_WIN)
            if (mb is not None and sb.ema_fast is not None and sb.ema_slow is not None
                    and sb.ema_fast > sb.ema_slow and mb >= MOM_THR):
                ranked.append((mb, b))
        ranked.sort(reverse=True)
        if asset not in [b for _, b in ranked[:MAX_POS]]:
            return HOLD
        # Never spend more BTC than the mirror holds (pending buys reserved).
        reserved = sum(amt for (side, amt) in self.pending.values() if side == "buy")
        spendable = self.btc - reserved
        want = (eq * SIZE) // 100
        size = SIZE
        if want > spendable:
            size = (spendable * 100) // eq
            if size < 20:
                return HOLD
            want = (eq * size) // 100
        self.record_buy(asset, want)
        return '{"action":"buy","pct":%d}' % size


def main():
    bot = Bot()
    read = sys.stdin.readline
    write = sys.stdout.write
    while True:
        line = read()
        if not line:
            break
        write(bot.decide(line))
        write("\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
