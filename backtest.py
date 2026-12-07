"""Backtest both sleeves on real historical data (Yahoo Finance adjusted closes).

Usage:  python backtest.py            (prints a report, writes backtest_results.csv)
Assumptions: decisions at the close, executed at the NEXT day's close,
0.10% cost per unit of turnover (commission-free broker, slippage only).
"""
import sys, time, requests, pandas as pd, numpy as np
sys.path.insert(0, "bot")
from strategies import SLEEVES
from sim import simulate

START_CAPITAL = 25_000          # per sleeve ($50k total)
MONTHLY_TARGET = 2_500          # each sleeve's half of the $5,000 goal
COST = 0.001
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


def run(name, cfg, px, start):
    p = px.copy()
    if "SGOV" in p:                      # SGOV launched 2020: use BIL before that
        first = p["SGOV"].first_valid_index()
        p["SGOV"] = p["SGOV"].fillna(px["BIL"] * (p.at[first, "SGOV"] / px.at[first, "BIL"]))
    return simulate(cfg, p, start, START_CAPITAL, COST).rename(name)


def stats(s, label):
    yrs = (s.index[-1] - s.index[0]).days / 365.25
    cagr = (s.iloc[-1] / START_CAPITAL) ** (1 / yrs) - 1
    dd = (s / s.cummax() - 1).min()
    m = s.resample("ME").last()
    m = pd.concat([pd.Series([START_CAPITAL], index=[m.index[0] - pd.offsets.MonthEnd()]), m])
    mpct = m.pct_change().dropna()
    dollars_on_start = mpct * START_CAPITAL          # $ per month if you always ran $25k
    yearly = s.resample("YE").last().pct_change()
    yearly.iloc[0] = s.resample("YE").last().iloc[0] / START_CAPITAL - 1
    print(f"\n=== {label} ===")
    print(f"Period            {s.index[0].date()} -> {s.index[-1].date()}  ({yrs:.1f} yrs)")
    print(f"$25k became       ${s.iloc[-1]:,.0f}")
    print(f"Yearly return     {cagr:6.1%}  (CAGR)")
    print(f"Worst drop        {dd:6.1%}  (max drawdown)")
    print(f"Avg month         {mpct.mean():6.2%}  = ${dollars_on_start.mean():,.0f} on $25k")
    print(f"Losing months     {(mpct < 0).mean():6.1%}")
    print(f"Months >= 10%     {(mpct >= 0.10).mean():6.1%}   (the $5k-on-$50k pace)")
    print(f"Best / worst mo.  {mpct.max():6.1%} / {mpct.min():6.1%}")
    print("By year:", "  ".join(f"{d.year}:{v:+.0%}" for d, v in yearly.items()))
    return {"label": label, "cagr": cagr, "maxdd": dd, "avg_month": mpct.mean(),
            "hit10": (mpct >= 0.10).mean(), "end": s.iloc[-1]}


if __name__ == "__main__":
    syms = sorted({s for c in SLEEVES.values() for s in c["tradeable"] + c["signal_symbols"]} | {"BIL"})
    px = pd.concat([yahoo(s) for s in syms], axis=1, sort=True)
    px = px[~px.index.duplicated()].ffill()
    start = pd.Timestamp("2011-01-03")
    curves = {n: run(n, c, px, start) for n, c in SLEEVES.items()}
    spy = px["SPY"][px.index >= start]
    curves["SPY buy & hold"] = spy / spy.iloc[0] * START_CAPITAL
    for n, s in curves.items():
        stats(s.dropna(), n)
    combo = curves["steady"] + curves["aggressive"]
    yrs = (combo.index[-1] - combo.index[0]).days / 365.25
    cm = combo.resample("ME").last().pct_change().dropna()
    print(f"\n=== BOTH SLEEVES TOGETHER ($50k) ===")
    print(f"$50k became ${combo.iloc[-1]:,.0f} | CAGR {(combo.iloc[-1]/50000)**(1/yrs)-1:.1%} | "
          f"max drawdown {(combo/combo.cummax()-1).min():.1%} | avg month ${cm.mean()*50000:,.0f} on $50k | "
          f"months >= $5k pace: {(cm >= 0.10).mean():.1%}")
    pd.DataFrame(curves).assign(combined=combo).to_csv("backtest_results.csv")
