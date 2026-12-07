"""Simulate a sleeve on a price table. Used by the backtest AND by the live
paper-vs-backtest comparison, so both use identical rules."""
import pandas as pd


def simulate(cfg, px, start, capital, cost=0.001):
    """Decide at each close, hold from the next day. Returns daily equity."""
    syms = sorted(set(cfg["tradeable"]) | set(cfg["signal_symbols"]))
    p = px[[s for s in syms if s in px]].copy()
    rets = p.pct_change().fillna(0)
    dates = p.index[p.index >= pd.Timestamp(start)]
    w, eq, out = {}, 1.0, {}
    if len(dates):
        out[dates[0]] = 1.0
    for i, d in enumerate(dates[:-1]):
        nxt = dates[i + 1]
        new_week = i == 0 or d.isocalendar()[1] != dates[i - 1].isocalendar()[1]
        if cfg["rebalance"] == "daily" or new_week:
            tgt = cfg["fn"](p.loc[:d])
            turnover = sum(abs(tgt.get(s, 0) - w.get(s, 0)) for s in set(tgt) | set(w))
            if turnover > 0.05 or not w:
                eq *= 1 - cost * turnover
                w = tgt
        g = {s: 1 + rets.at[nxt, s] for s in w}
        tot = sum(wt * g[s] for s, wt in w.items())
        eq *= tot
        w = {s: wt * g[s] / tot for s, wt in w.items()}
        out[nxt] = eq
    return pd.Series(out) * capital
