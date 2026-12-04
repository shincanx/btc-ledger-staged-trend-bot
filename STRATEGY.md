# STRATEGY.md — BTC Ledger staged trend bot

## The game

Start with 1.0 BTC of paper money. On every 15-minute candle of ETH, SOL
and RAY (each quoted in pBTC per whole unit) answer with `hold`, or `buy` /
`sell` of 20–100% of total holdings. Orders fill at the next candle's
open and pay a 0.3% fee. Score = final BTC × (1 − worst drawdown) over the
288 steps (72 h) of the final window, 11–14 Dec 2026, recorded after
entries close — so the strategy must generalise, not fit the practice
window.

## What the practice window (1–4 Dec 2026) taught us

- The window was flat for two days (all three assets within ±1% of their
  start), then all three rallied together on day 3: ETH +9.4%, SOL +8.1%,
  RAY +8.6% in the second half. The whole game was catching that rally
  and not churning in the chop before it.
- The live leaderboard (160 entries) is unanimous: the entire top 10 are
  slow trend-followers with only 2–5 trades, final ~1.08 BTC, drawdown
  ~1.9–2.5%. Rank 1 (1.064102239676 pBTC) is exactly a 48-hour-SMA
  crossover buying 33% per asset — our simulator reproduces its score,
  final BTC, drawdown and trade count to the pBTC, which validates the
  local replay used to develop this bot.
- Fast signals lose: a 1-candle momentum baseline churns 440 trades and
  scores 0.62; a 24-hour SMA with cross-down exits makes 45 trades and
  scores 0.96. Every exit on a moving-average cross-down whipsaws; the
  winners exit on a trailing/drawdown stop or not at all.

## The bot

One independent position per asset. All arithmetic is exact integer math
on pBTC closes (SMAs are integer sums // n); no floats, no randomness, no
clock, no network — two runs on the same candles give byte-identical
answers.

1. **Stage A — early entry (24-hour trend).** The first close above the
   SMA of the last 96 closes buys **20%** of total holdings. The 48-hour
   SMA only warms up at step 192 (the last 24 h of a 288-step window), so
   a pure 48-hour bot is blind to any rally in the first two days; the
   24-hour stage gives every asset a position from day one.
2. **Stage B — late top-up (48-hour trend).** While holding the stage-A
   position, the first close above the SMA of the last 192 closes buys
   **20% more**. If the slow trend fires before any early entry (the
   market jumps straight above the 48-hour SMA), the bot enters with the
   full 40% at once.
3. **Exit — trailing stop.** When the close falls **4% (400 bps)** below
   the position's peak close since entry, sell **100%**. The stop never
   fired in the practice window; it is insurance for the final window, in
   case a rally reverses into a crash after entry. A stop-out resets the
   stage, so a fresh trend signal can re-enter.
4. **Fill tracking.** Orders fill at the next candle's open, so the bot
   counts a position as held only once the fill step arrives (this
   asset's next line closing exactly 15 minutes later). A later line means
   the order was rejected (no candle) and nothing changed.

Sizing is deliberately equal (20% + 20% per asset, at most ~100% of
holdings across the three assets) so no single asset's timing decides the
score: in the practice window the three assets signalled at different
steps (ETH 195, RAY 201, SOL 230) and returned different amounts, and a
50%-per-asset sizing would have left the last-signalling asset out
entirely.

## Local backtest (exact integer replay of the house engine)

Practice window, 288 steps, 864 lines:

| variant | score (pBTC) | final BTC | worst DD | trades |
|---|---|---|---|---|
| **this bot (staged 96/192, trail 4%)** | **1,067,000,739,303** | **1.088120** | **1.941%** | **5** |
| rank 1 live (SMA-192, 33%) | 1,064,102,239,676 | 1.085273 | 1.951% | 3 |
| rank 10 live | 1,057,670,493,070 | 1.0814 | 2.199% | 3 |
| buy-and-hold all three from step 0 | 1,054,375,555,056 | 1.080864 | 2.451% | 3 |
| SMA-96, cross-down exit | 963,837,065,549 | 1.021666 | 5.660% | 45 |
| 1-candle momentum baseline | 620,892,344,722 | 0.787967 | 21.203% | 440 |

The staged bot beats rank 1's practice score by ~0.27% while also
covering regimes the pure 48-hour bot misses: on the rally half of the
window run standalone (cold start, rally from step 0) it scores 1.0178
where the 48-hour bot scores 1.0000 with no trades, and in the flat half
it scores 0.9906 (three small early entries, stopped out cheaply) — it
never churns. The 4% trailing stop is set wide enough that it did not
fire once in the practice window (the 3.5% variant did, and scored
lower); it only bites on a genuine reversal.

## Robustness notes

- No parameter was tuned to a knife edge: trailing stops of 400, 500 and
  600 bps give identical practice scores, and the early window (72 vs 96
  closes) moves the full-window score by under 0.1%.
- The bot never sells on a moving-average cross-down, the failure mode
  that cost the fast variants 4–9% in the flat half.
- If the final window is flat or a sell-off, the bot mostly stays in BTC
  (score ≈ 1.0, at least one trade placed) instead of bleeding fees in
  chop.
- Malformed input lines are answered `hold`; the bot exits cleanly at
  end of input and writes nothing to stderr.

## Run

```sh
python3 main.py < candles.ndjson
```

Reads candle lines on stdin, writes one decision line per line on stdout.
Python 3.13, standard library only.
