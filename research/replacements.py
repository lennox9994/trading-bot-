"""Replacements for dip_idx that trade more often (2026-12-21), each one fixed rule,
through the seven gates. Run from the repo root: python research/replacements.py"""
import sys; import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd, numpy as np
from gates import simulate, run_gates, cagr, sharpe
SRV = 9.96e-05; N = (200, 808)
C = {
 "R1 QQQ+SPY 2x RSI(2)<20":  dict(symbols=["QQQ","SPY"], rule="rsi", lev=2.0, stop=0.05, tmax=20, thresh=20),
 "R2 QQQ+SPY 2x 2 down days": dict(symbols=["QQQ","SPY"], rule="down3", lev=2.0, stop=0.05, tmax=20, ndown=2),
 "R3 QQQ+SPY 2x RSI(2)<10":  dict(symbols=["QQQ","SPY"], rule="rsi", lev=2.0, stop=0.05, tmax=20, thresh=10),
 "R4 TNA/FAS/CURE 1x RSI(2)<20": dict(symbols=["TNA","FAS","CURE"], rule="rsi", lev=1.0, stop=0.10, tmax=20, thresh=20),
}
d3, t3 = simulate(["TQQQ","UPRO","SOXL","TECL"], "rsi", 1.0, 0.10, 20)
di, ti = simulate(["QQQ","SPY"], "down3", 2.0, 0.05, 20)
rows = []
for name, a in [("dip_idx today", dict(symbols=["QQQ","SPY"], rule="down3", lev=2.0, stop=0.05, tmax=20))] + list(C.items()):
    if name != "dip_idx today":
        run_gates(name, lambda fill, cost, a=a: simulate(**a, fill=fill, cost=cost), N, SRV); eq, tr = simulate(**a)
    else:
        eq, tr = di, ti
    tr = tr.copy(); tr["in"] = pd.to_datetime(tr["in"])
    both = pd.concat([d3, eq], axis=1).dropna().sum(axis=1)
    y = len(eq) / 252
    rows.append(dict(bot=name, cagr=f"{cagr(eq):+.1%}", dd=f"{(eq/eq.cummax()-1).min():.0%}",
        win=f"{(tr.pnl>0).mean():.0%}", per_year=round(len(tr)/y), in_2026=int((tr["in"].dt.year==2026).sum()),
        since_dec9=int((tr["in"]>="2026-12-09").sum()), worst=f"{tr.pnl.min():,.0f}",
        corr=round(eq.pct_change().corr(d3.pct_change()),2),
        pair=f"{cagr(both):+.1%}", pair_sh=round(sharpe(both.pct_change().dropna()),2),
        pair_dd=f"{(both/both.cummax()-1).min():.0%}"))
print(pd.DataFrame(rows).to_string(index=False))
