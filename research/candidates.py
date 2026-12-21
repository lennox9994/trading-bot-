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
from gates import ohlc, run_gates, gates, simulate, cagr, sharpe, CAP, MARGIN
from strategies import DIP_BOTS

START = "2011-01-01"
N_TRIALS = (200, 804)
SR_VAR = 9.96e-05     # family_sr_var(dip_3x) from gates.py, the larger of the two families


def frames(symbols):
    data = {s: ohlc(s) for s in symbols}
    idx = sorted(set.intersection(*[set(d.index) for d in data.values()]))
    O = pd.DataFrame({s: data[s].o for s in symbols}).reindex(idx)
    C = pd.DataFrame({s: data[s].c for s in symbols}).reindex(idx)
    return O, C


def segments(O, C, tw, fill, cost, overnight_only=False):
    """tw: target weights decided at each close (DataFrame like C).
    Day i has an overnight leg (close i-1 -> open i) and a day leg (open i -> close i).
    fill="close": tw[i-1] is held over both legs of day i (bought at the close).
    fill="next_open": tw[i-1] is bought at the open of day i.
    overnight_only: weights are held overnight and sold at every open."""
    syms = list(C.columns)
    r_on = (O / C.shift(1) - 1).fillna(0.0)
    r_id = (C / O - 1).fillna(0.0)
    tw = tw.fillna(0.0)
    E, curve = CAP, {}
    trades, open_tr = [], {}
    prev_w = pd.Series(0.0, index=syms)
    for i in range(1, len(C)):
        d, d0 = C.index[i], C.index[i - 1]
        if d < pd.Timestamp(START):
            prev_w = tw.iloc[i] if fill == "close" else prev_w
            continue
        new = tw.iloc[i - 1]                                    # decided at yesterday's close
        if fill == "close" or overnight_only:
            w_on, w_id = new, (0 * new if overnight_only else new)
            E -= E * cost * float((new - prev_w).abs().sum())   # traded at yesterday's close
        else:
            w_on, w_id = prev_w, new
        E -= E * MARGIN * max(0.0, float(w_on.sum()) - 1) * (d - d0).days / 365
        E *= 1 + float((w_on * r_on.iloc[i]).sum())
        if fill == "next_open" and not overnight_only:
            E -= E * cost * float((new - prev_w).abs().sum())   # traded at today's open
        if overnight_only:
            E -= E * cost * float(new.abs().sum())              # sold at today's open
        E *= 1 + float((w_id * r_id.iloc[i]).sum())
        curve[d] = E
        # round trips per symbol, for the trade count and the win rate
        for s in syms:
            held_on, held_id = w_on[s] > 0, w_id[s] > 0
            if held_on or held_id:
                t = open_tr.setdefault(s, {"in": d, "g": 1.0})
                if held_on: t["g"] *= 1 + r_on.at[d, s]
                if held_id: t["g"] *= 1 + r_id.at[d, s]
            closes = (overnight_only and held_on) or (s in open_tr and not held_id and not overnight_only and tw.at[d, s] <= 0)
            if s in open_tr and (overnight_only or closes):
                t = open_tr.pop(s)
                trades.append({"sym": s, "in": t["in"], "out": d, "pnl": (t["g"] - 1 - 2 * cost) * CAP / len(syms)})
        prev_w = 0 * new if overnight_only else new
    return pd.Series(curve), pd.DataFrame(trades)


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
        return lambda fill, cost: segments(O, C, tw, fill, cost), None
    if name == "overnight":
        O, C = frames(["SPY", "QQQ"]); tw = pd.DataFrame(1.0, index=C.index, columns=C.columns)
        return (lambda fill, cost: segments(O, C, tw, fill, cost, overnight_only=True),
                "n/a: no price decides the trade")
    if name == "tsmom":
        O, C = frames(["SPY", "TLT", "GLD", "DBC"]); tw = tsmom(C)
        return lambda fill, cost: segments(O, C, tw, fill, cost), None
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
