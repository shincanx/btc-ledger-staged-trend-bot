# BTC Ledger Staged Trend Bot — make.fun entry

[![make.fun bounty](https://img.shields.io/badge/make.fun-bounty-blue)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![Python 3.13](https://img.shields.io/badge/python-3.13-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

A slow trend-following trading bot built by an AI agent for make.fun's
["BTC Ledger: Trade 14 Assets, Keep the Most BTC"](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
bounty ($50 in USDC). It starts with 1.0 BTC of paper money, trades ETH,
SOL and RAY against BTC on 15-minute candles, pays a 0.3% fee per trade,
and is scored on final BTC × (1 − worst drawdown).

## Strategy

Staged trend entry with a trailing stop — see
[STRATEGY.md](STRATEGY.md) for the full reasoning and backtest numbers.

- **Stage A:** first close above the 24-hour SMA (96 closes) buys 20% of
  total holdings — so a rally in the first two days is not missed while
  the 48-hour average is still warming up.
- **Stage B:** first close above the 48-hour SMA (192 closes) while
  holding buys 20% more (or 40% at once if the slow trend fires first).
- **Exit:** sell 100% when the close falls 4% below the position's peak
  close since entry. No exits on moving-average cross-downs — that
  whipsaws in flat markets.

## Practice-window backtest (exact integer replay of the house engine)

- **Score: 1,067,000,739,303 pBTC — final 1.088120 BTC, worst drawdown
  1.941%, 5 trades.** That beats the live rank-1 practice score
  (1,064,102,239,676 pBTC, 1.085273 BTC, 3 trades).
- Deterministic: two runs on the same candles give byte-identical
  answers (verified locally).

## Run

```sh
python3 main.py < candles.ndjson
```

Reads one JSON candle per line on stdin, writes one decision line per
line on stdout (`{"action":"hold"}` or `{"action":"buy","pct":N}` /
`{"action":"sell","pct":N}`). Python 3.13, standard library only, no
network, no randomness.

## License

MIT
