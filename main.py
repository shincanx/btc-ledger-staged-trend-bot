# BTC Ledger staged trend bot — make.fun entry.
#
# Strategy (see STRATEGY.md for the full reasoning): slow trend-following
# with a staged entry and a trailing stop, one independent position per
# asset (ETH, SOL, RAY, each quoted in pBTC per whole unit).
#
#   Stage A — early entry: the first close above the 24-hour SMA (96
#     fifteen-minute closes) buys 20% of total holdings.
#   Stage B — late top-up: while holding the stage-A position, the first
#     close above the 48-hour SMA (192 closes) buys 20% more. If the slow
#     trend fires before any early entry, the bot enters with the full 40%
#     at once instead of waiting for a stage A that may never come.
#   Exit — trailing stop: when the close falls 4% (400 bps) below the
#     position's peak close since entry, sell 100%.
#
#   A stop-out resets the stage, so a fresh trend signal can re-enter.
#
# Why staged: the 48-hour SMA only warms up at step 192 (the last 24 h of
# a 288-step window), so a pure 48-hour bot is blind to any rally in the
# first two days. The 24-hour stage gives every asset a 20% position from
# day one, and the 48-hour stage concentrates the other 20% once the slow
# trend confirms. In the flat first half of the practice window the early
# stage costs under 1%; in the rally it catches the move from lower prices.
#
# The protocol (agent-fun/btc-ledger/v1): one JSON candle per line on
# stdin, exactly one decision per line on stdout, flushed at once:
#   {"action":"hold"} | {"action":"buy","pct":N} | {"action":"sell","pct":N}
# N is a whole number 20..100. Anything else counts as a hold.
#
# Determinism: pure integer arithmetic on the closes (prices are exact
# pBTC integers; SMAs are integer sums // n). No randomness, no clock, no
# network, no file or environment access, no float anywhere — two runs on
# the same candles give byte-identical answers.
#
# Orders fill at the next candle's open, so the bot tracks its own pending
# order per asset: a position only counts as held once the fill step
# arrives (this asset's next line closing exactly 15 minutes later); if
# the next line is later, the order was rejected and nothing changed.
#
# Grader runs: `python3 -P -s /bot/main.py` with this directory at /bot.

import json
import sys

STEP_MS = 15 * 60_000
EARLY_N = 96          # 24-hour SMA (96 x 15-minute closes)
LATE_N = 192          # 48-hour SMA (192 x 15-minute closes)
EARLY_PCT = 20        # stage-A buy, % of total holdings
LATE_PCT = 20         # stage-B top-up, % of total holdings
FULL_PCT = EARLY_PCT + LATE_PCT  # one-shot entry when the slow trend fires first
SELL_PCT = 100        # trailing-stop exit sells the whole position
TRAIL_BPS = 400       # exit when the close is 4% below the position peak
HOLD = {"action": "hold"}


class AssetState:
    """One asset's view: its closes, whether a position is held, the order
    decided on its last line (side, t) still waiting to fill, the peak
    close since the position was entered, the run of closes above the
    early SMA, and which entry stage it is in (0 none, 1 early, 2 topped)."""

    def __init__(self):
        self.closes = []
        self.held = False
        self.pending = None
        self.peak = 0
        self.above = 0
        self.stage = 0


states = {}


def sma(closes, n):
    """Integer SMA of the last n closes, or None while warming up."""
    if len(closes) < n:
        return None
    return sum(closes[-n:]) // n


def settle(state, t):
    """The order decided on this asset's previous line filled at this
    candle's open only when this is the very next step; otherwise (a gap,
    or the asset had no candle) it was rejected and nothing changed."""
    pending = state.pending
    if pending is not None and t == pending[1] + STEP_MS:
        state.held = pending[0] == "buy"
        if state.held:
            state.peak = 0
    elif pending is not None:
        state.pending = None
    state.pending = None


def decide(line):
    """The decision for one candle line. A line it cannot read (never sent
    by the replay: not JSON, a price that is not a U64 decimal of at most
    20 digits) is answered hold, so it stays in lockstep whatever comes."""
    try:
        c = json.loads(line)
    except (ValueError, RecursionError):
        return HOLD
    if not isinstance(c, dict):
        return HOLD
    asset, t, open_, close = c.get("asset"), c.get("t"), c.get("open"), c.get("close")
    if not isinstance(asset, str) or type(t) is not int:
        return HOLD
    if not (isinstance(open_, str) and open_.isascii() and open_.isdigit()
            and isinstance(close, str) and close.isascii() and close.isdigit()):
        return HOLD
    # A U64 has at most 20 digits; a longer string would compare nonsense.
    if len(open_) > 20 or len(close) > 20:
        return HOLD
    state = states.setdefault(asset, AssetState())
    settle(state, t)
    state.closes.append(int(close))
    close = int(close)
    early = sma(state.closes, EARLY_N)
    late = sma(state.closes, LATE_N)
    if state.held and state.pending is None:
        if close > state.peak:
            state.peak = close
        # Trailing stop first: a 4% pullback from the position's peak
        # closes the whole position, whatever the trend says.
        if state.peak > 0 and close * 10000 < state.peak * (10000 - TRAIL_BPS):
            state.pending = ("sell", t)
            state.stage = 0
            state.above = 0
            return {"action": "sell", "pct": SELL_PCT}
        # Top-up: the slow trend has now confirmed the early entry.
        if state.stage == 1 and late is not None and close > late:
            state.pending = ("buy", t)
            state.stage = 2
            return {"action": "buy", "pct": LATE_PCT}
        return HOLD
    if state.pending is None and state.stage == 0 and early is not None:
        if close > early:
            state.above += 1
            if state.above >= 1:
                state.pending = ("buy", t)
                state.stage = 1
                state.above = 0
                return {"action": "buy", "pct": EARLY_PCT}
        else:
            state.above = 0
    # No early position and the slow trend already fires (the market jumped
    # straight above the 48-hour SMA without an early signal): enter with
    # the full intended size at once instead of waiting for a stage A that
    # may never come. The top-up branch above still adds nothing more.
    if state.pending is None and state.stage == 0 and late is not None and close > late:
        state.pending = ("buy", t)
        state.stage = 2
        return {"action": "buy", "pct": FULL_PCT}
    return HOLD


def main():
    """Answer every line on stdin (split on "\n" alone; an empty one too,
    with a hold) with one decision line on stdout, flushed at once, until
    end of input."""
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        out.write(json.dumps(decide(line), separators=(",", ":")) + "\n")
        out.flush()


main()
