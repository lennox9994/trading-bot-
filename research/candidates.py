"""One-time focused search for the $50k now in dip_idx (2026-12-21).
Four candidates, each written down with ONE specification before it was run
(no tuning afterwards), each put through the seven gates of research/gates.py.

  tom        Turn of the month, SPY+QQQ, 2x: buy at the close two trading days
             before month end, sell at the close of the 3rd trading day.
             (Ariel 1987; McConnell & Xu 2008)
  overnight  SPY+QQQ, 2x: buy at the close, sell at the next open.
             (Cliff, Cooper & Gulen 2008)
  dip_trend  today's dip_idx rules, but buy only above the 200-day average.
  tsmom      SPY, TLT, GLD, DBC, 2x: at each month end hold every asset whose
             12-month return is positive, 50% of the bot each.
             (Moskowitz, Ooi & Pedersen 2012)

All 2x to match the bot they would replace. Trial count: about 800 strategies
were tested in this project before; these four make it 804.

    python research/candidates.py
"""
import math, os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "bot"))
from gates import run_gates, gates, simulate, cagr, sharpe
from backtest import frames, segments
from strategies import DIP_BOTS

START = "2011-01-01"
N_TRIALS = (200, 804)
SR_VAR = 9.96e-05     # family_sr_var(dip_3x) from gates.py, the larger of the two families


def turn_of_month(C, lev=2.0):
    days = pd.Series(C.index, index=C.index)
    month = days.dt.to_period("M")
    k_end = days.groupby(month).transform(lambda x: np.arange(len(x))[::-1])   # 0 = last trading day
    j_start = days.groupby(month).transform(lambda x: np.arange(1, len(x) + 1))  # 1 = first
    on = (k_end <= 1) | (j_start <= 2)            # bought at close of k=1, held through close of j=3
    return pd.DataFrame({s: np.where(on, lev / C.shape[1], 0.0) for s in C.columns}, index=C.index)


def tsmom(C, lev=2.0):
    month_end = pd.Series(C.index, index=C.index).dt.to_period("M")
    is_end = month_end != month_end.shift(-1)
    sig = (C / C.shift(252) > 1).astype(float) * lev / C.shape[1]
    tw = sig.where(is_end).ffill()
    return tw


def candidate(name):
    if name == "tom":
        O, C = frames(["SPY", "QQQ"]); tw = turn_of_month(C)
        return lambda fill, cost: segments(O, C, tw, fill, cost, start=START), None
    if name == "overnight":
        O, C = frames(["SPY", "QQQ"]); tw = pd.DataFrame(1.0, index=C.index, columns=C.columns)
        return (lambda fill, cost: segments(O, C, tw, fill, cost, start=START, overnight_only=True),
                "n/a: no price decides the trade")
    if name == "tsmom":
        O, C = frames(["SPY", "TLT", "GLD", "DBC"]); tw = tsmom(C)
        return lambda fill, cost: segments(O, C, tw, fill, cost, start=START), None
    raise KeyError(name)


if __name__ == "__main__":
    curves = {}
    d3, _ = simulate(**{k: v for k, v in dict(symbols=DIP_BOTS["dip_3x"]["symbols"], rule="rsi",
                        lev=1.0, stop=0.10, tmax=20, start=START).items()})
    di, _ = simulate(DIP_BOTS["dip_idx"]["symbols"], "down3", 2.0, 0.05, 20, start=START)
    for name in ("tom", "overnight", "tsmom"):
        run, note = candidate(name)
        curves[name], _ = run_gates(name, run, N_TRIALS, SR_VAR, open_note=note)
    curves["dip_trend"], _ = gates("dip_trend (dip_idx + 200-day filter)", DIP_BOTS["dip_idx"], N_TRIALS, SR_VAR, sma=200)
    print("\n=== Portfolio: dip_3x ($50k) + candidate ($50k), 2011-2026")
    r3 = d3.pct_change().dropna()
    for name, eq in [("dip_idx (today)", di)] + list(curves.items()):
        both = pd.concat([d3, eq], axis=1).dropna().sum(axis=1)
        rb = both.pct_change().dropna()
        corr = eq.pct_change().dropna().corr(r3)
        print(f"  {name:<18} {cagr(both):+.1%}/yr  Sharpe {sharpe(rb):.2f}  worst drop "
              f"{(both / both.cummax() - 1).min():.1%}  corr with dip_3x {corr:+.2f}  "
              f"alone {cagr(eq):+.1%}/yr, drop {(eq / eq.cummax() - 1).min():.1%}")
