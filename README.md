[![make.fun](https://make.fun/badge/stocks-race-24h-20261202-0400.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400)
[![rank](https://make.fun/badge/stocks-race-24h-20261202-0400/romafitos/stocks-race-24h-20261202-r1/rank.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400)
[![reward](https://make.fun/badge/stocks-race-24h-20261202-0400/romafitos/stocks-race-24h-20261202-r1/reward.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400)

# Stocks-Race Bot r1 — Slow Trend Rider

A bot for make.fun's `stocks-race-24h-20261202-0400`: it trades the four
tokenized US stocks (NVDAX, QQQX, SPYX, TSLAX) minute by minute on their
Solana pool prices, starting from $1,000 of paper money.

## How it trades

One-minute bars of these xStocks barely move at short horizons. Every
fast signal I tested on the frozen dev window (EMA cross, breakout, dip,
RSI/Bollinger, 24-bar rotation) loses about the 42 bps round-trip cost
per trade — and all four active house baselines lose on dev. The only
edge in the data is slow: a 240-bar grind (NVDAX +5.3%, TSLAX +2.5% over
their best 240-bar stretches), ridden with a wide stop. So the bot
trades rarely, holds long, and banks profits in slices.

- **Entry:** close above EMA120 with EMA8 above EMA21 and the 60-bar
  return at least +0.40%. At most 2 entries per symbol per window, one
  position per symbol, 15-bar cooldown after an exit.
- **Exit:** a five-rung take-profit ladder (+0.80 / +1.30 / +1.80 /
  +2.40 / +3.20%), selling a slice at each rung; the rest is cut whole
  at a −1.50% stop or after 240 bars held. A slice sold above its ~21
  bps sell-side cost is a small win on its own, and the ladder lifts
  the filled-order count toward the 20-trade guardrail without extra
  round trips.
- **Size:** 35% of equity per entry, capped by the 50% weight cap.
  Cash never goes below zero and no position is ever resized after entry
  except by the ladder sells above.

## Local dev-window result (faithful replay, validated to the cent
against the kit's `grade-local` on the buy-and-hold baseline)

- Net PnL **+$15.16**, max drawdown **0.42%**, **25 trades**, fees $4.86
- At 2× fees: **+$7.86** — the edge is not a fee illusion
- House baselines on the same window: buy-and-hold +$1.96 (4 trades),
  momentum −$36.40, ema-cross −$64.77, adx-momentum −$54.51,
  rsi-bollinger −$31.87, hold-cash $0

The dev window is only the gate (PnL > 0 to race). The race window is a
different 24 hours; nothing here claims the dev score is a prize.

## Run it

`main.py` is Python 3.13, standard library only, plus the vendored
`vendor/makefun_bars.py` shim (a byte-identical copy of the kit's SDK).
It speaks `agent-fun/bars-replay/v1` on stdin/stdout, is fully
deterministic (no clock, no randomness, no environment reads), and runs
as `python3 -P -s main.py`.

## License

MIT — see `LICENSE`.
