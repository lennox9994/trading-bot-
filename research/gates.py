"""The seven validation gates (from "How to Build a One-Person Hedge Fund on Claude",
Table IV) applied to our live dip bots. Daily Yahoo data, adjusted prices.

    python research/gates.py

Gates (a strategy is approved only if it passes all seven):
  1 No look-ahead   decide on the close, fill at the NEXT day's open: still profitable
  2 Sample size     100 or more round-trip trades
  3 Costs x2        still profitable with double the base cost
  4 Unseen data     last 30% of the period: Sharpe >= 0.5
  5 Walk-forward    six consecutive windows: profitable in at least 5
  6 Significance    t = Sharpe * sqrt(years) > 3.0
  7 Selection bias  deflated Sharpe ratio >= 0.95, given how many strategies were tried

Base cost 0.01% per side: the hard test (research/dip_hard.py) measured a median
half-spread of 0.003% and slippage of 0.007% at 15:50. Margin interest 7%/yr on
borrowed money. Each symbol gets bot value * leverage / number of symbols, like
bot/strategies.py:dip_shares.
"""
import os, sys, time, math
import numpy as np, pandas as pd, requests
from statistics import NormalDist
_N = NormalDist()

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "bot"))
from strategies import DIP_BOTS, rsi2

UA = {"User-Agent": "Mozilla/5.0"}
CACHE = os.path.join(HERE, "..", "results", "ohlc_cache")
CAP = 50_000.0
BASE_COST = 0.0001
MARGIN = 0.07


def ohlc(sym):
    """Adjusted open and close (splits and dividends), one row per trading day."""
    os.makedirs(CACHE, exist_ok=True)
    f = os.path.join(CACHE, f"{sym}.pkl")
    if os.path.exists(f) and time.time() - os.path.getmtime(f) < 12 * 3600:
        return pd.read_pickle(f)
    url = (f"https://query2.finance.yahoo.com/v8/finance/chart/{sym}?period1=946684800"
           f"&period2={int(time.time())}&interval=1d&events=div%7Csplit")
    for i in range(5):
        r = requests.get(url, headers=UA, timeout=30)
        if r.status_code == 200:
            break
        time.sleep(2 * (i + 1))
    res = r.json()["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    df = pd.DataFrame({"o": q["open"], "c": q["close"],
                       "ac": res["indicators"]["adjclose"][0]["adjclose"]},
                      index=pd.to_datetime(res["timestamp"], unit="s").normalize()).dropna()
    f_adj = df.ac / df.c
    out = pd.DataFrame({"o": df.o * f_adj, "c": df.ac})
    out = out[~out.index.duplicated(keep="last")]
    out.to_pickle(f)
    return out


def simulate(symbols, rule, lev, stop, tmax, fill="close", cost=BASE_COST,
             start="2011-01-01", thresh=20, ndown=3, sma=None):
    """Returns (daily equity Series, trades DataFrame)."""
    data = {s: ohlc(s) for s in symbols}
    idx = sorted(set.intersection(*[set(d.index) for d in data.values()]))
    idx = [d for d in idx if d >= pd.Timestamp(start) - pd.Timedelta(days=400)]
    C = pd.DataFrame({s: data[s].c for s in symbols}).reindex(idx)
    O = pd.DataFrame({s: data[s].o for s in symbols}).reindex(idx)
    R = pd.DataFrame({s: rsi2(C[s]) for s in symbols})
    MA = pd.DataFrame({s: C[s].rolling(sma).mean() for s in symbols}) if sma else None
    down = pd.DataFrame({s: (C[s] < C[s].shift(1)).astype(int) for s in symbols})
    streak = down.copy()
    for s in symbols:
        v = down[s].values; out = np.zeros(len(v), int)
        for i in range(1, len(v)):
            out[i] = out[i - 1] + 1 if v[i] else 0
        streak[s] = out

    cash, pos, trades, curve = CAP, {}, [], {}
    pending = []                     # orders decided on a close, filled at the next open
    prev = None
    for i, d in enumerate(idx):
        if prev is not None and cash < 0:
            cash -= -cash * MARGIN * (d - prev).days / 365
        # 1) fill yesterday's decisions at today's open
        if fill == "next_open":
            for kind, s, info in pending:
                px = O.at[d, s]
                if kind == "sell" and s in pos:
                    p = pos.pop(s)
                    got = p["sh"] * px * (1 - cost)
                    cash += got
                    trades.append({"sym": s, "in": p["d0"], "out": d,
                                   "pnl": got - p["paid"], "why": info})
                elif kind == "buy" and s not in pos:
                    sh = math.floor(info / px)
                    if sh >= 1:
                        paid = sh * px * (1 + cost)
                        cash -= paid
                        pos[s] = {"sh": sh, "entry": px, "paid": paid, "d0": d, "days": 0}
            pending = []
        if d < pd.Timestamp(start):
            prev = d
            continue
        value = cash + sum(p["sh"] * C.at[d, s] for s, p in pos.items())
        # 2) decisions on today's close
        for s in symbols:
            c = C.at[d, s]
            if s in pos:
                p = pos[s]
                p["days"] += 1
                if p["d0"] == d:
                    continue
                why = ("profit" if c > p["entry"] else "stop" if c <= p["entry"] * (1 - stop)
                       else "time" if p["days"] >= tmax else None)
                if why:
                    if fill == "close":
                        p = pos.pop(s)
                        got = p["sh"] * c * (1 - cost)
                        cash += got
                        trades.append({"sym": s, "in": p["d0"], "out": d,
                                       "pnl": got - p["paid"], "why": why})
                    else:
                        pending.append(("sell", s, why))
                continue
            if any(t["sym"] == s and t["out"] == d for t in trades[-len(symbols):]):
                continue                                   # sold today: no rebuy today
            sig = (streak.at[d, s] >= ndown) if rule == "down3" else (R.at[d, s] < thresh)
            if not sig or (MA is not None and not c > MA.at[d, s]):
                continue
            budget = value * lev / len(symbols)
            if fill == "close":
                sh = math.floor(budget / c)
                if sh >= 1:
                    paid = sh * c * (1 + cost)
                    cash -= paid
                    pos[s] = {"sh": sh, "entry": c, "paid": paid, "d0": d, "days": 0}
            else:
                pending.append(("buy", s, budget))
        curve[d] = cash + sum(p["sh"] * C.at[d, s] for s, p in pos.items())
        prev = d
    return pd.Series(curve), pd.DataFrame(trades)


def sharpe(r):
    return math.sqrt(252) * r.mean() / r.std() if r.std() > 0 else 0.0


def cagr(eq):
    y = (eq.index[-1] - eq.index[0]).days / 365.25
    return (eq.iloc[-1] / eq.iloc[0]) ** (1 / y) - 1 if y > 0 and eq.iloc[-1] > 0 else -1.0


def deflated_sharpe(r, n_trials, sr_var):
    """Bailey & Lopez de Prado. r = daily returns; sr_var = variance of the daily
    Sharpe ratio across the trials. Returns the probability that the true Sharpe
    beats the best of n_trials strategies with no edge."""
    sr = r.mean() / r.std()
    g = 0.5772156649
    sr0 = math.sqrt(sr_var) * ((1 - g) * _N.inv_cdf(1 - 1 / n_trials)
                               + g * _N.inv_cdf(1 - 1 / (n_trials * math.e)))
    g3, g4 = float(r.skew()), float(r.kurt()) + 3.0      # kurt() is excess kurtosis
    z = (sr - sr0) * math.sqrt(len(r) - 1) / math.sqrt(1 - g3 * sr + (g4 - 1) / 4 * sr ** 2)
    return float(_N.cdf(z))


def gates(name, cfg, n_trials, sr_var, start="2011-01-01", **extra):
    args = dict(symbols=cfg["symbols"], rule=cfg["rule"], lev=cfg["lev"],
                stop=cfg["stop"], tmax=cfg["max_days"], start=start, **extra)
    return run_gates(f"{name}: {cfg['symbols']}",
                     lambda fill, cost: simulate(**args, fill=fill, cost=cost), n_trials, sr_var)


def run_gates(name, run, n_trials, sr_var, open_note=None):
    """run(fill, cost) -> (daily equity, trades with a pnl column)."""
    eq, tr = run("close", BASE_COST)
    eq_open, _ = run("next_open", BASE_COST)
    eq_2x, _ = run("close", 2 * BASE_COST)
    r = eq.pct_change().dropna()
    y = (eq.index[-1] - eq.index[0]).days / 365.25
    cut = eq.index[int(len(eq) * 0.7)]
    hold = r[r.index > cut]
    bounds = np.linspace(0, len(eq), 7).astype(int)
    wins = [eq.iloc[bounds[k]:bounds[k + 1]] for k in range(6)]
    wf = [w.iloc[-1] > w.iloc[0] for w in wins]
    sr = sharpe(r)
    t = sr * math.sqrt(y)
    dsr = {n: deflated_sharpe(r, n, sr_var) for n in n_trials}
    rows = [
        ("1 No look-ahead (next open)", open_note or f"{cagr(eq_open):+.1%}/yr", cagr(eq_open) > 0),
        ("2 Sample size", f"{len(tr)} trades", len(tr) >= 100),
        ("3 Costs x2", f"{cagr(eq_2x):+.1%}/yr", cagr(eq_2x) > 0),
        ("4 Unseen data (last 30%)", f"Sharpe {sharpe(hold):.2f}", sharpe(hold) >= 0.5),
        ("5 Walk-forward", f"{sum(wf)}/6 windows", sum(wf) >= 5),
        ("6 Significance", f"t = {t:.2f}", t > 3.0),
    ] + [(f"7 Selection bias, N={n}", f"DSR {v:.3f}", v >= 0.95) for n, v in dsr.items()]
    dd = (eq / eq.cummax() - 1).min()
    print(f"\n=== {name}  ({eq.index[0].date()} -> {eq.index[-1].date()}, {y:.1f} years)")
    print(f"    base: {cagr(eq):+.1%}/yr, Sharpe {sr:.2f}, worst drop {dd:.1%}, "
          f"win rate {(tr.pnl > 0).mean():.0%}, {len(tr)} trades")
    print("    walk-forward windows: " + "  ".join(
        f"{w.index[0].year}-{w.index[-1].year}:{w.iloc[-1] / w.iloc[0] - 1:+.0%}" for w in wins))
    for g, v, ok in rows:
        print(f"    {'PASS' if ok else 'FAIL'}  {g:<30} {v}")
    return eq, rows


def family_sr_var(cfg, start="2011-01-01"):
    """Variance of the daily Sharpe across nearby variants of the same rule:
    the spread the selection-bias gate needs."""
    srs = []
    for stop in (0.05, 0.10, 0.15):
        for tmax in (5, 10, 20):
            if cfg["rule"] == "down3":
                for nd in (2, 3, 4):
                    eq, _ = simulate(cfg["symbols"], "down3", cfg["lev"], stop, tmax, start=start, ndown=nd)
                    r = eq.pct_change().dropna(); srs.append(r.mean() / r.std())
            else:
                for th in (10, 20, 30):
                    eq, _ = simulate(cfg["symbols"], "rsi", cfg["lev"], stop, tmax, start=start, thresh=th)
                    r = eq.pct_change().dropna(); srs.append(r.mean() / r.std())
    return float(np.var(srs)), len(srs)


if __name__ == "__main__":
    N = (50, 200, 800)
    curves = {}
    for name, cfg in DIP_BOTS.items():
        v, k = family_sr_var(cfg)
        print(f"\n[{name}] Sharpe variance across {k} nearby variants: {v:.2e} (daily units)")
        curves[name], _ = gates(name, cfg, N, v)
    both = pd.concat(curves, axis=1).dropna().sum(axis=1)
    r = both.pct_change().dropna()
    y = (both.index[-1] - both.index[0]).days / 365.25
    print(f"\n=== Both together: {cagr(both):+.1%}/yr, Sharpe {sharpe(r):.2f}, "
          f"t = {sharpe(r) * math.sqrt(y):.2f}, worst drop {(both / both.cummax() - 1).min():.1%}")
