"""Hard backtest of the two planned dip-buying bots with Alpaca data (GitHub Actions).

  dip_idx: QQQ + SPY. Buy after 3 down closes in a row; sell at the first close
           above the buy price, or if the close is 5% below it, or after 20 days.
           2x the bot's money (each symbol gets 1x).
  dip_3x:  TQQQ, UPRO, SOXL, TECL. Buy when RSI(2) < 20; same exit, stop 10%.
           1x (each symbol gets 1/4 of the bot's money), no margin.

Real data instead of assumptions: decisions on the 15:49 price (the live bot
acts at 15:50), fills at the real bid/ask a few seconds after 15:50, whole
shares, regulatory fees on sales, margin interest on borrowed money.

    python research/dip_hard.py          (needs the Alpaca keys; ALPACA_DATA_FEED=sip)
"""
import sys, os, time, math, datetime as dt
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "bot"))
import pandas as pd, numpy as np
from alpaca import Alpaca, DATA_URL
from strategies import rsi2

NY, UTC = ZoneInfo("America/New_York"), dt.timezone.utc
CAP = 50_000.0
SEC_FEE, TAF = 27.80e-6, 0.000166        # assumptions: SEC fee per $ sold, FINRA TAF per share sold
MARGIN_RATE = 0.07                       # assumed yearly interest on borrowed money
BOTS = {
    "dip_idx": dict(symbols=["QQQ", "SPY"], rule="down3", lev=2.0, stop=0.05, tmax=20),
    "dip_3x": dict(symbols=["TQQQ", "UPRO", "SOXL", "TECL"], rule="rsi20", lev=1.0, stop=0.10, tmax=20),
}
api = Alpaca()
N = [0]


def req(path, **params):
    for attempt in range(8):
        N[0] += 1
        time.sleep(0.25)
        r = api.s.get(DATA_URL + path, params=params, timeout=60)
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(min(60, 5 * (attempt + 1))); continue
        if r.status_code >= 400:
            raise RuntimeError(f"{path} {params} -> {r.status_code}: {r.text}")
        return r.json()
    raise RuntimeError(f"{path}: gave up")


def paged(path, key, sym, **params):
    tok = None
    while True:
        p = dict(params, feed="sip", limit=10000)
        if tok:
            p["page_token"] = tok
        d = req(path, **p)
        rows = d.get(key) or []
        if isinstance(rows, dict):
            rows = rows.get(sym) or []
        yield from rows
        tok = d.get("next_page_token")
        if not tok:
            return


def iso(t):
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def quote(sym, t):
    for w in (1, 5, 30):
        q = None
        for row in paged(f"/v2/stocks/{sym}/quotes", "quotes", sym, start=iso(t), end=iso(t + dt.timedelta(seconds=w))):
            if row["bp"] > 0 and row["ap"] >= row["bp"]:
                q = (row["bp"], row["ap"])
        if q:
            return q
    return None


def sell_fees(usd, shares):
    return usd * SEC_FEE + min(8.30, shares * TAF)


cal = {}
for c in api.get("/v2/calendar", start="2016-01-04", end=dt.date.today().isoformat()):
    d = dt.date.fromisoformat(c["date"])
    if d < dt.date.today():
        cal[d] = dt.datetime.combine(d, dt.time.fromisoformat(c["close"]), NY)
days = sorted(cal)
t0 = time.time()


def load(symbols):
    adj, raw = {}, {}
    for s in symbols:
        for kind, out in (("all", adj), ("raw", raw)):
            out[s] = pd.Series({pd.Timestamp(b["t"][:10]): b["c"] for b in paged(
                "/v2/stocks/bars", "bars", s, symbols=s, timeframe="1Day", adjustment=kind, start="2015-01-01")})
    adj, raw = pd.DataFrame(adj), pd.DataFrame(raw)
    p1549 = {s: {} for s in symbols}
    for s in symbols:
        for b in paged("/v2/stocks/bars", "bars", s, symbols=s, timeframe="1Min", adjustment="raw",
                       start=f"{days[0]}T19:00:00Z", end=f"{days[-1]}T21:30:00Z"):
            t = dt.datetime.fromisoformat(b["t"].replace("Z", "+00:00")).astimezone(NY)
            if t.date() in cal and t == cal[t.date()] - dt.timedelta(minutes=11):
                p1549[s][t.date()] = b["c"]
    print(f"  data for {symbols} loaded: {N[0]} requests, {time.time() - t0:.0f}s", flush=True)
    return adj, adj / raw, p1549


def run(name, symbols, rule, lev, stop, tmax):
    adj, factor, p1549 = load(symbols)
    cash, pos, curve, trades, prev = CAP, {}, {}, [], None
    for d in days:
        ts = pd.Timestamp(d)
        if any(d not in p1549[s] or ts not in factor.index or pd.isna(factor.at[ts, s]) for s in symbols):
            continue
        live = {s: p1549[s][d] * factor.at[ts, s] for s in symbols}         # adjusted 15:49 price
        if prev is not None:                                              # margin interest overnight
            borrowed = max(0.0, -cash)
            cash -= borrowed * MARGIN_RATE * (d - prev).days / 365
        t_act = cal[d] - dt.timedelta(minutes=10, seconds=-5)
        value = cash + sum(p["sh"] * live[s] for s, p in pos.items())
        for s in symbols:
            hist = adj[s][adj.index < ts].dropna()
            series = pd.concat([hist, pd.Series([live[s]], index=[ts])])
            if s in pos:
                p = pos[s]
                p["days"] += 1
                c = live[s]
                if c > p["entry"] or c < p["entry"] * (1 - stop) or p["days"] >= tmax:
                    q = quote(s, t_act)
                    fill = (q[0] if q else p1549[s][d]) * factor.at[ts, s]
                    fee = sell_fees(p["sh"] * fill / factor.at[ts, s], p["sh"])
                    cash += p["sh"] * fill - fee
                    trades.append({"bot": name, "symbol": s, "entry_day": p["d0"], "exit_day": d, "entry": p["entry"],
                                   "exit": fill, "shares": p["sh"], "pnl": p["sh"] * (fill - p["entry"]) - fee,
                                   "why": "profit" if c > p["entry"] else "stop" if c < p["entry"] * (1 - stop) else "time"})
                    del pos[s]
                continue
            if len(series) < 3:
                continue
            sig = (series.iloc[-1] < series.iloc[-2] < series.iloc[-3] < series.iloc[-4]) if rule == "down3" \
                else rsi2(series).iloc[-1] < 20
            if not sig:
                continue
            q = quote(s, t_act)
            fill = (q[1] if q else p1549[s][d]) * factor.at[ts, s]
            sh = math.floor(value * lev / len(symbols) / fill)
            if sh < 1:
                continue
            cash -= sh * fill
            pos[s] = {"sh": sh, "entry": fill, "d0": d, "days": 0}
        curve[ts] = cash + sum(p["sh"] * live[s] for s, p in pos.items())
        prev = d
    c = pd.Series(curve)
    t = pd.DataFrame(trades)
    full = pd.concat([pd.Series([CAP], index=[c.index[0] - pd.Timedelta(days=10)]), c])
    y = (c.index[-1] - c.index[0]).days / 365.25
    cagr = (c.iloc[-1] / CAP) ** (1 / y) - 1
    m = full.resample("ME").last().ffill().pct_change().dropna()
    yrs = full.resample("YE").last().ffill().pct_change().dropna()
    rec = c["2022":]
    rc = (rec.iloc[-1] / rec.iloc[0]) ** (1 / ((rec.index[-1] - rec.index[0]).days / 365.25)) - 1
    print(f"\n=== {name}: {symbols}, rule {rule}, {lev}x, stop {stop:.0%}, max {tmax} days — measured costs")
    print(f"$50,000 -> ${c.iloc[-1]:,.0f} | {cagr:+.1%}/yr (2022-26: {rc:+.1%}/yr) | worst drop {(full / full.cummax() - 1).min():.1%} | "
          f"avg ${(c.iloc[-1] - CAP) / (y * 12):,.0f}/month | pace now ${CAP * rc / 12:,.0f}/month")
    print(f"trades {len(t)} ({len(t) / y:.0f}/yr) | win rate {(t.pnl > 0).mean():.0%} | avg win ${t.pnl[t.pnl > 0].mean():,.0f} | "
          f"avg loss ${t.pnl[t.pnl <= 0].mean():,.0f} | worst trade ${t.pnl.min():,.0f} | losing months {(m < 0).mean():.0%}")
    print(f"exits: {t.why.value_counts().to_dict()}")
    print("by year: " + "  ".join(f"{d.year}:{v:+.0%}" for d, v in yrs.items()))
    os.makedirs("results", exist_ok=True)
    t.to_csv(f"results/{name}_trades.csv", index=False)
    c.to_csv(f"results/{name}_curve.csv")
    return c


curves = {n: run(n, **cfg) for n, cfg in BOTS.items()}
tot = pd.concat(curves, axis=1).ffill().dropna().sum(axis=1)
y = (tot.index[-1] - tot.index[0]).days / 365.25
rec = tot["2022":]
rc = (rec.iloc[-1] / rec.iloc[0]) ** (1 / ((rec.index[-1] - rec.index[0]).days / 365.25)) - 1
print(f"\n=== BOTH TOGETHER ($100,000): -> ${tot.iloc[-1]:,.0f} | {(tot.iloc[-1] / 1e5) ** (1 / y) - 1:+.1%}/yr "
      f"(2022-26: {rc:+.1%}/yr) | worst drop {(tot / tot.cummax() - 1).min():.1%} | pace now ${1e5 * rc / 12:,.0f}/month")
print(f"\nAssumptions left: SEC fee ${SEC_FEE * 1e6:.2f}/million + FINRA TAF all years; margin interest {MARGIN_RATE:.0%}/yr "
      f"on borrowed money; fills at the quoted bid/ask 5 s after 15:50 (no partial fills); no dividends missed (adjusted prices). "
      f"Requests {N[0]}, {time.time() - t0:.0f}s.")
