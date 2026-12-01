"""Breakout Rider: a long-only cbBTC trend bot for agent-fun/bars-replay/v1.

Idea
----
One-minute BTC bars are mostly noise (about 7 bps of wiggle per minute) while a
full-size round trip costs about 26 bps, so a bot that reacts to every wiggle
bleeds itself dry in fees. This bot does the opposite: it waits, sometimes for
hours, for a genuine uptrend to declare itself, rides it with its whole stake,
and gets out on the first sign the trend has turned.

Entry (flat only, all three must hold on a bar's close):
  1. Breakout: the close beats the highest close of the previous 60 bars.
     A fresh 60-bar high means buyers have just pushed through an hour of
     supply; a sideways market almost never prints one.
  2. Trend: EMA(30) sits above EMA(120). The breakout must agree with the
     two-hour trend, not fight it.
  3. Patience: at least 30 bars have passed since our last exit, so one
     whipsaw cannot make us re-enter on the very next bar.

Exit (holding, first trigger wins, whole position):
  1. Trailing stop: the close falls 1.0% below the highest close seen since
     entry. This is the workhorse: it lets a slow grind run for hours and
     banks most of it when the market rolls over. (An EMA-cross exit was
     tried and dropped: on the dev window it cut winners short twice and
     cost more than it saved.)
  2. Hard stop: the position is worth 1.5% less than its fill cost. A breakout
     that fails right away is cut before it can do real damage.

Sizing: one asset, one position, the whole cash balance on every entry
(max_weight is 100% of equity). No partial exits, no re-entry while holding,
no entries in the final 60 bars of the window (a position opened there has
no time to earn its round-trip cost before the forced flatten).

Determinism: closes only, float arithmetic, no clock, no network, no files,
no randomness, no environment reads. The same bars always give the same
orders. Indicators are seeded on every batch, warm-up included, and no
order is ever sent while warming up.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

# --- strategy constants (chosen by offline grid search on the dev window,
# then confirmed with the kit's own grade-local; see README) ---
FAST_SPAN = 30        # fast EMA, in 1-minute bars
SLOW_SPAN = 120       # slow EMA, in 1-minute bars
BREAKOUT_BARS = 60    # entry needs a close above the high of these bars
TRAIL_PCT = 0.010     # trailing stop: 1.0% below the peak close since entry
STOP_PCT = 0.015      # hard stop: position worth 1.5% under its fill cost
COOLDOWN_BARS = 30    # bars to wait after an exit before re-entering
MIN_HISTORY = 120     # bars of closes needed before the first entry
LAST_ENTRY_BAR = 1380  # no new entries in the final 60 bars of a 1440-bar window
MAX_SLIPPAGE_BPS = 100  # 1% past the close the order was decided on


class Ema:
    """One EMA: the mean of its first span of closes, then 2/(span+1) steps."""

    def __init__(self, span):
        self.span = span
        self.warm = []
        self.value = None

    def step(self, close):
        if self.value is not None:
            self.value += (2.0 / (self.span + 1)) * (close - self.value)
            return
        self.warm.append(close)
        if len(self.warm) == self.span:
            self.value = sum(self.warm) / self.span


class Bot:
    def __init__(self):
        self.closes = []          # closes seen, oldest first
        self.fast = Ema(FAST_SPAN)
        self.slow = Ema(SLOW_SPAN)
        self.peak = None          # highest close since entry
        self.last_exit_bar = -10 ** 9
        self.bars_seen = 0

    def on_batch(self, state, batch):
        for bar in batch["bars"]:
            if bar["symbol"] != SYMBOL:
                continue
            close = int(bar["c"])
            self.closes.append(close)
            self.fast.step(close)
            self.slow.step(close)
            self.bars_seen += 1

        if state.warming_up:
            return []
        if not self.closes:
            return []

        close = self.closes[-1]
        held = state.positions.get(SYMBOL)
        orders = []

        if held is not None:
            if self.peak is None or close > self.peak:
                self.peak = close
            value = state.value(SYMBOL, held.qty)
            if (
                value * 1000 <= held.cost * int((1 - STOP_PCT) * 1000)
                or close <= self.peak * (1 - TRAIL_PCT)
            ):
                orders.append(
                    {
                        "side": "sell",
                        "symbol": SYMBOL,
                        "qty": held.qty,
                        "max_slippage_bps": MAX_SLIPPAGE_BPS,
                    }
                )
                self.last_exit_bar = self.bars_seen
                self.peak = None
            return orders

        # Flat: look for a breakout entry.
        self.peak = None
        if self.bars_seen > LAST_ENTRY_BAR:
            return []
        if self.bars_seen - self.last_exit_bar < COOLDOWN_BARS:
            return []
        if len(self.closes) < MIN_HISTORY:
            return []
        if self.fast.value is None or self.slow.value is None:
            return []
        if self.fast.value <= self.slow.value:
            return []
        window = self.closes[-BREAKOUT_BARS - 1:-1]
        if not window or close <= max(window):
            return []

        cash = state.cash
        min_notional = int(state.hello["fees"]["min_notional_quote_units"])
        if cash < min_notional:
            return []
        room = state.weight_room(SYMBOL)
        stake = cash if cash < room else room
        if stake < min_notional:
            return []
        self.peak = close
        return [
            {
                "side": "buy",
                "symbol": SYMBOL,
                "notional_quote_units": stake,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            }
        ]


makefun_bars.run(Bot().on_batch)
