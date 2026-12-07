"""Backtest the swing bot (RSI(2), SPY/IWM/DIA, long + short) on Yahoo daily data,
with exactly the rules in bot/strategies.py.

Usage:  python backtest.py
The day-trading bot needs 5-minute data: research/orb.py (runs in GitHub Actions).

Assumption: the bot decides and trades at ~15:50 New York, so the backtest
trades at that day's close. Costs per side are varied below.
"""
import sys, time, requests, pandas as pd, numpy as np
sys.path.insert(0, "bot")
from strategies import (SWING_SYMBOLS, swing_indicators, swing_entry, swing_exit,
                        swing_stop, size)

START = 25_000.0
UA = {"User-Agent": "Mozilla/5.0"}


def yahoo(sym):
    url = f"https://query2.finance.yahoo.com/v8/finance/chart/{sym}?period1=946684800&period2={int(time.time())}&interval=1d&events=div%7Csplit"
    for i in range(5):
        r = requests.get(url, headers=UA, timeout=30)
        if r.status_code == 200:
            res = r.json()["chart"]["result"][0]
            idx = pd.to_datetime(res["timestamp"], unit="s").normalize()
            return pd.Series(res["indicators"]["adjclose"][0]["adjclose"], index=idx, name=sym)
        time.sleep(2 * (i + 1))
    raise RuntimeError(f"download failed for {sym}: {r.status_code}")


def swing_backtest(px, cost=0.0002, start="2011-01-03", short=True):
    ind = {s: swing_indicators(px[s]) for s in SWING_SYMBOLS}
    eq, pos, curve, trades = START, {}, {}, []
    idx = px.index[px.index >= start]
    prev = None
    for d in idx:
        if prev is not None:                                   # mark to market
            eq += sum(p["sh"] * (px.at[d, s] - px.at[prev, s]) for s, p in pos.items())
        for s in list(pos):                                    # exits at today's close
            p = pos[s]; row = ind[s].loc[d]
            if swing_exit(row, p["side"], p["stop"], (d - p["d0"]).days):
                eq -= abs(p["sh"]) * row.close * cost
                trades.append(p["sh"] * (row.close - p["e"]))
                del pos[s]
        gross = sum(abs(p["sh"]) * px.at[d, s] for s, p in pos.items())
        for s in SWING_SYMBOLS:                                # entries at today's close
            if s in pos:
                continue
            row = ind[s].loc[d]
            side = swing_entry(row)
            if side == 0 or (side == -1 and not short):
                continue
            usd = size(eq, 3.0 * row.move, gross)
            if usd < 100:
                continue
            eq -= usd * cost; gross += usd
            pos[s] = {"sh": side * usd / row.close, "e": row.close, "side": side, "d0": d,
                      "stop": swing_stop(row.close, side, row.move)}
        curve[d] = eq
        prev = d
    return pd.Series(curve), trades


def report(label, c, trades):
    y = (c.index[-1] - c.index[0]).days / 365.25
    part = lambda a, b: (c[a:b].iloc[-1] / c[a:b].iloc[0]) ** (1 / ((c[a:b].index[-1] - c[a:b].index[0]).days / 365.25)) - 1
    m = c.resample("ME").last().pct_change().dropna()
    print(f"{label:34} 2011-18 {part('2011', '2018'):6.1%} | 2019-26 {part('2019', '2026'):6.1%} | "
          f"total {(c.iloc[-1] / START) ** (1 / y) - 1:6.1%}/yr | worst drop {(c / c.cummax() - 1).min():6.1%} | "
          f"{len(trades) / y:3.0f} trades/yr, win {np.mean(np.array(trades) > 0):3.0%} | "
          f"avg ${(c.iloc[-1] - START) / (y * 12):,.0f}/month on $25k | months >= +10%: {(m >= .1).mean():3.0%}")


if __name__ == "__main__":
    px = pd.concat([yahoo(s) for s in SWING_SYMBOLS], axis=1, sort=True).ffill().loc["2009":]
    print("Swing bot (RSI 2), 2% risk per trade, up to 4x, long + short")
    for cost in (0.0, 0.0002, 0.0005):
        report(f"cost {cost:.2%} per side", *swing_backtest(px, cost))
    report("long only, cost 0.02%", *swing_backtest(px, short=False))
