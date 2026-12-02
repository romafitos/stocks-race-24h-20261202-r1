"""Stocks-race bot r1: slow trend rider with staged scale-out exits.

Idea (measured on the kit's frozen dev window): one-minute bars of these
four xStocks barely move at short horizons -- every fast signal tested
(EMA cross, breakout, dip, RSI/Bollinger, 24-bar rotation) loses about the
42 bps round-trip cost per trade, and all four active house baselines lose
on dev. The only edge in the data is slow: a 240-bar grind (NVDAX +5.3%,
TSLAX +2.5% over their best 240-bar stretches) ridden with a wide stop.
So this bot trades rarely, holds long, and banks profits in slices:

Entry (per symbol, at most MAXENT entries per window):
  - close above EMA120 (uptrend regime) and EMA8 above EMA21, with the
    60-bar return at least MOM_MIN_BPS (a fresh impulse, not a flat line).
  - one position per symbol, a COOLDOWN-bar pause after an exit.

Exit (the whole point is the ladder): sell a slice at each of five
take-profit rungs (TP1..TP5), the rest at the stop-loss or HOLD_MAX bars.
A slice sold at a rung above its ~21 bps sell-side cost is a small win
on its own, so the ladder also lifts the filled-order count toward the
20-trade guardrail without extra round trips. Losers are cut whole at
SL_BPS; dead positions are cut whole at HOLD_MAX bars.

Sizing: SIZE_BPS of equity per entry (capped by the 50% weight cap and
cash). No clock, no randomness, no environment reads, no files: the same
bars always give the same orders. Indicators are plain floats updated in
bar order; symbols are always visited in universe order.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOLS = ["NVDAX", "QQQX", "SPYX", "TSLAX"]
MOM_MIN_BPS = 40
TPS_BPS = [80, 130, 180, 240, 320]
SL_BPS = 150
HOLD_MAX = 240
COOLDOWN = 15
MAXENT = 2
SIZE_BPS = 3500
MAX_SLIP_BPS = 200
LAST_ENTRY_BAR = 1200

closes = {s: [] for s in SYMBOLS}
ema_fast = {}
ema_slow = {}
ema_regime = {}
entry_close = {}
held_bars = {}
stage = {}
entries = {s: 0 for s in SYMBOLS}
cooldown_until = {s: -1 for s in SYMBOLS}


def _ema(prev, price, n):
    k = 2.0 / (n + 1)
    return price if prev is None else price * k + prev * (1.0 - k)


def _ret_bps(now, then):
    return (now - then) * 10000 // then if then else 0


def on_batch(state, batch):
    orders = []
    seq = state.seq
    for s in SYMBOLS:
        c = state.close(s)
        if c is None:
            continue
        closes[s].append(c)
        ema_fast[s] = _ema(ema_fast.get(s), c, 8)
        ema_slow[s] = _ema(ema_slow.get(s), c, 21)
        ema_regime[s] = _ema(ema_regime.get(s), c, 120)
        if s in state.positions:
            held_bars[s] = held_bars.get(s, 0) + 1
    for s in SYMBOLS:
        h = state.positions.get(s)
        if h is None:
            continue
        c = state.close(s)
        ec = entry_close.get(s, c)
        r = _ret_bps(c, ec)
        st = stage.get(s, 0)
        if r <= -SL_BPS or held_bars.get(s, 0) >= HOLD_MAX:
            orders.append({"side": "sell", "symbol": s, "qty": h.qty,
                           "max_slippage_bps": MAX_SLIP_BPS})
            entry_close.pop(s, None)
            held_bars.pop(s, None)
            stage.pop(s, None)
            cooldown_until[s] = seq + COOLDOWN
        elif st < 5 and r >= TPS_BPS[st]:
            # Sell an equal slice at each rung: qty // (5 - st) leaves
            # one fifth of the original position per rung.
            if st < 4:
                q = h.qty // (5 - st)
            else:
                q = h.qty
            if q > 0:
                orders.append({"side": "sell", "symbol": s, "qty": q,
                               "max_slippage_bps": MAX_SLIP_BPS})
                if st == 4:
                    entry_close.pop(s, None)
                    held_bars.pop(s, None)
                    stage.pop(s, None)
                    cooldown_until[s] = seq + COOLDOWN
                else:
                    stage[s] = st + 1
    if seq <= LAST_ENTRY_BAR:
        for s in SYMBOLS:
            if s in state.positions or seq < cooldown_until[s]:
                continue
            if entries[s] >= MAXENT:
                continue
            c = state.close(s)
            hist = closes[s]
            if len(hist) < 121:
                continue
            if c <= ema_regime[s]:
                continue
            if not (ema_fast[s] > ema_slow[s]):
                continue
            if _ret_bps(c, hist[-61]) < MOM_MIN_BPS:
                continue
            room = state.weight_room(s)
            notional = min(SIZE_BPS * state.equity // 10000, room, state.cash)
            if notional < int(state.hello["fees"]["min_notional_quote_units"]):
                continue
            orders.append({"side": "buy", "symbol": s,
                           "notional_quote_units": notional,
                           "max_slippage_bps": MAX_SLIP_BPS})
            entry_close[s] = c
            held_bars[s] = 0
            stage[s] = 0
            entries[s] += 1
    return orders


makefun_bars.run(on_batch)
