"""Opening-range-breakout (ORB) day-trading backtest on QQQ 5-minute bars.

Based on Zarattini, Barbon & Aziz (2024), "Can Day Trading Really Be
Profitable?". Rules per day:
  * first 5-minute bar (9:30-9:35 NY) up -> go long at 9:35, down -> go short;
    doji -> no trade;
  * stop at the low (long) / high (short) of that first bar; target 10x the risk;
  * otherwise exit at the 16:00 close.
Long = TQQQ, short = SQQQ, modelled as 3x the QQQ move within the day (both
reset daily, so intraday they track 3x closely).

Run in GitHub Actions (needs the Alpaca keys):  python research/orb.py
"""
import sys, os, datetime as dt
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "bot"))
import pandas as pd
from alpaca import Alpaca

NY = ZoneInfo("America/New_York")
START, COST = 50_000.0, 0.0005            # cost per side (spread/slippage)


def load():
    api = Alpaca()
    end = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    raw = api.bars(["QQQ"], "5Min", "2016-01-01T00:00:00Z", end, adjustment="all")["QQQ"]
    df = pd.DataFrame(raw)
    df["t"] = pd.to_datetime(df["t"], utc=True).dt.tz_convert(NY)
    df = df.set_index("t")[["o", "h", "l", "c"]]
    df = df.between_time("09:30", "15:55")
    return df


def simulate(df, mode, lev=3.0, short=True, target_r=10.0):
    """mode 'fixed10': 10% of equity into the 3x ETF per trade.
       mode 'risk1':  risk 1% of equity per trade (stop distance), max 4x equity in QQQ terms."""
    eq, rows = START, []
    for day, g in df.groupby(df.index.date):
        if len(g) < 70 or g.index[0].strftime("%H:%M") != "09:30":
            continue
        first = g.iloc[0]
        if first.c == first.o:
            continue
        side = 1 if first.c > first.o else -1
        if side == -1 and not short:
            continue
        entry = g.iloc[1].o
        stop = first.l if side == 1 else first.h
        risk = abs(entry - stop) / entry
        if risk <= 0:
            continue
        target = entry * (1 + side * target_r * risk)
        exit_px = g.iloc[-1].c
        for _, b in g.iloc[1:].iterrows():
            if side == 1 and b.l <= stop:   exit_px = stop; break
            if side == -1 and b.h >= stop:  exit_px = stop; break
            if side == 1 and b.h >= target: exit_px = target; break
            if side == -1 and b.l <= target: exit_px = target; break
        move = side * (exit_px / entry - 1)                 # QQQ move in our favour
        if mode == "fixed10":
            exposure = 0.10 * lev                           # QQQ exposure as share of equity
        else:
            exposure = min(float(mode[4:]) / 100 / risk, 4.0)   # "risk1" -> 1%, "risk2" -> 2%
        pnl = eq * (exposure * move - exposure * 2 * COST)
        eq += pnl
        rows.append((pd.Timestamp(day), side, move, pnl, eq))
        if eq <= 0:
            break
    return pd.DataFrame(rows, columns=["day", "side", "move", "pnl", "equity"]).set_index("day")


def report(name, t):
    eq = t.equity
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = (eq.iloc[-1] / START) ** (1 / yrs) - 1 if eq.iloc[-1] > 0 else -1
    full = pd.concat([pd.Series([START], index=[eq.index[0] - pd.Timedelta(days=1)]), eq])
    dd = (full / full.cummax() - 1).min()
    m = full.resample("ME").last().pct_change().dropna()
    by_year = full.resample("YE").last().pct_change().dropna()
    print(f"\n=== {name}")
    print(f"{eq.index[0].date()} .. {eq.index[-1].date()}  trades {len(t)}  win rate {(t.pnl > 0).mean():.0%}")
    print(f"$50k -> ${eq.iloc[-1]:,.0f}  | {cagr:.1%}/yr | worst drop {dd:.1%} | avg month ${(eq.iloc[-1] - START) / (yrs * 12):,.0f}"
          f" | months >= +10%: {(m >= 0.10).mean():.0%} | losing months {(m < 0).mean():.0%}")
    print("long pnl ${:,.0f}  short pnl ${:,.0f}".format(t.pnl[t.side == 1].sum(), t.pnl[t.side == -1].sum()))
    print("by year: " + "  ".join(f"{d.year}:{v:+.0%}" for d, v in by_year.items()))


if __name__ == "__main__":
    df = load()
    print(f"bars: {len(df)}  from {df.index[0]} to {df.index[-1]}")
    for cost in (0.0, 0.00005, 0.0001, 0.0002):
        COST = cost
        print(f"\n################ cost per side: {cost:.3%} of QQQ-equivalent exposure")
        for mode, name in (("risk1", "ORB as in the paper: risk 1% per trade, up to 4x"),
                           ("risk2", "ORB live rules: risk 2% per trade, up to 4x")):
            t = simulate(df, mode)
            report(name, t)
            os.makedirs("results", exist_ok=True)
            t.to_csv(f"results/orb_{mode}_cost{cost * 100:.3f}.csv")
