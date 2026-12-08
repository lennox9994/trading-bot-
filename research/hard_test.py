"""Hard backtest of both live bots with measured costs (runs in GitHub Actions).

Everything that research/orb.py and backtest.py assumed is replaced by data:
  * entry and 15:50 exit at the real bid/ask (SIP quotes) at the second the
    live bot acts, instead of a flat cost guess;
  * day-trading stops filled at the first real trade through the stop, minus
    half the spread, instead of exactly at the stop price;
  * targets filled only if the price trades 1 cent beyond the target;
  * day trades closed at 15:50 (12:50 on half days), like the live bot;
  * swing decisions on the 15:49 price, not the 16:00 close;
  * regulatory fees on every sale, whole shares, sizing exactly as live
    (strategies.orb_plan / strategies.size).
Assumptions that remain are printed at the end.

    python research/hard_test.py      (needs the Alpaca keys; ALPACA_DATA_FEED=sip)
"""
import sys, os, time, math, datetime as dt
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "bot"))
import pandas as pd, numpy as np
from alpaca import Alpaca, DATA_URL, PAPER_URL
from strategies import (ORB_SYMBOL, SWING_SYMBOLS, STOP_ATR, orb_plan, size,
                        swing_indicators, swing_entry, swing_exit, swing_stop)

NY, UTC = ZoneInfo("America/New_York"), dt.timezone.utc
START_DAY = dt.date(2016, 1, 4)
CAP = 25_000.0
SEC_FEE = 27.80e-6          # $ per $ sold (SEC Section 31 rate of 2024-25; assumption for all years)
TAF = 0.000166              # FINRA TAF $ per share sold, max $8.30 per trade
BORROW = 0.005              # assumed yearly borrow fee on overnight ETF shorts
api = Alpaca()
N_REQ = [0, time.time()]


def req(path, **params):
    """Throttled GET on the data API with patient retries."""
    for attempt in range(8):
        N_REQ[0] += 1
        time.sleep(0.25)
        r = api.s.get(DATA_URL + path, params=params, timeout=60)
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(min(60, 5 * (attempt + 1)))
            continue
        if r.status_code >= 400:
            raise RuntimeError(f"{path} {params} -> {r.status_code}: {r.text}")
        return r.json()
    raise RuntimeError(f"{path}: gave up after retries")


def iso(t):
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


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


def quote(sym, t, secs=1):
    """Last (bid, ask) in [t, t+secs); widens the window if it is empty."""
    for w in (secs, 5, 30):
        q = None
        for row in paged(f"/v2/stocks/{sym}/quotes", "quotes", sym, start=iso(t), end=iso(t + dt.timedelta(seconds=w))):
            if row["bp"] > 0 and row["ap"] > 0 and row["ap"] >= row["bp"]:
                q = (row["bp"], row["ap"])
        if q:
            return q
    return None


def first_trade_through(sym, t0, side, stop):
    """Price of the first trade in the minute starting t0 at/through the stop."""
    for row in paged(f"/v2/stocks/{sym}/trades", "trades", sym, start=iso(t0), end=iso(t0 + dt.timedelta(minutes=1))):
        p = row["p"]
        if (side == 1 and p <= stop) or (side == -1 and p >= stop):
            return p
    return None


def fees(sell_usd, shares):
    return sell_usd * SEC_FEE + min(8.30, shares * TAF)


# ------------------------------------------------------------------ calendar
cal = {}
for c in api.get("/v2/calendar", start=START_DAY.isoformat(), end=dt.date.today().isoformat()):
    d = dt.date.fromisoformat(c["date"])
    if d < dt.date.today():
        cal[d] = (dt.datetime.combine(d, dt.time.fromisoformat(c["open"]), NY),
                  dt.datetime.combine(d, dt.time.fromisoformat(c["close"]), NY))
days = sorted(cal)
# today counts too once the close has passed by 20 minutes (SIP data delay)
today = dt.datetime.now(NY)
tc = api.get("/v2/calendar", start=today.date().isoformat(), end=today.date().isoformat())
if tc and tc[0]["date"] == today.date().isoformat():
    o, c = (dt.datetime.combine(today.date(), dt.time.fromisoformat(tc[0][k]), NY) for k in ("open", "close"))
    if today > c + dt.timedelta(minutes=20):
        cal[today.date()] = (o, c); days.append(today.date())
print(f"{len(days)} trading days {days[0]} .. {days[-1]}", flush=True)

# ------------------------------------------------------------------ data: QQQ 1-minute bars (raw prices)
t0 = time.time()
qb = {}
for b in paged("/v2/stocks/bars", "bars", ORB_SYMBOL, symbols=ORB_SYMBOL, timeframe="1Min", adjustment="raw",
               start=f"{days[0]}T13:00:00Z", end=f"{days[-1]}T21:30:00Z"):
    t = dt.datetime.fromisoformat(b["t"].replace("Z", "+00:00")).astimezone(NY)
    qb.setdefault(t.date(), []).append((t, b["o"], b["h"], b["l"], b["c"]))
print(f"QQQ 1-min bars loaded ({sum(map(len, qb.values())):,}) in {time.time() - t0:.0f}s", flush=True)


# ------------------------------------------------------------------ ORB
def orb_day(d, equity):
    """Returns a dict describing the day's trade (or None)."""
    op, cl = cal[d]
    bars = [b for b in qb.get(d, []) if op <= b[0] < cl]
    first = [b for b in bars if b[0] < op + dt.timedelta(minutes=5)]
    if len(first) < 3 or first[0][0] != op:
        return None
    fb = {"o": first[0][1], "h": max(b[2] for b in first), "l": min(b[3] for b in first), "c": first[-1][4]}
    last = first[-1][4]                                        # last price the live bot sees at 9:35:05
    plan = orb_plan(fb, last, equity)
    if not plan:
        return None
    side, qty, stop, target = plan["side"], plan["qty"], plan["stop"], plan["target"]
    t_entry = op + dt.timedelta(minutes=5, seconds=10)
    q = quote(ORB_SYMBOL, t_entry)
    if not q:
        return None
    entry = q[1] if side == 1 else q[0]
    hs = (q[1] - q[0]) / 2
    if (side == 1 and entry <= stop) or (side == -1 and entry >= stop):
        return None                                            # the bracket order would be rejected
    t_exit = cl - dt.timedelta(minutes=10)
    exit_px, how = None, "15:50"
    for (t, o, h, l, c) in bars:
        if t < op + dt.timedelta(minutes=5) or t >= t_exit:
            continue
        if (side == 1 and l <= stop) or (side == -1 and h >= stop):
            trig = first_trade_through(ORB_SYMBOL, t, side, stop)
            base = trig if trig is not None else o
            exit_px = (min(stop, base) - hs) if side == 1 else (max(stop, base) + hs)
            how = "stop"; break
        if (side == 1 and h >= target + 0.01) or (side == -1 and l <= target - 0.01):
            exit_px, how = target, "target"; break
    if exit_px is None:
        q2 = quote(ORB_SYMBOL, t_exit + dt.timedelta(seconds=5))
        mid_last = [b for b in bars if b[0] < t_exit][-1][4]
        exit_px = (q2[0] if side == 1 else q2[1]) if q2 else mid_last
    gross = side * qty * (exit_px - entry)
    sold = qty * (exit_px if side == 1 else entry)
    fee = fees(sold, qty)
    return {"day": d, "side": side, "qty": qty, "signal": last, "entry": entry, "exit": exit_px, "how": how,
            "stop": stop, "target": target, "half_spread_pct": hs / entry, "pnl": gross - fee, "fee": fee,
            "lev": qty * entry / equity}


eq, rows = CAP, []
for i, d in enumerate(days):
    r = orb_day(d, eq)
    if r:
        eq += r["pnl"]; r["equity"] = eq; rows.append(r)
    if i % 250 == 0:
        print(f"  ORB {d}: equity ${eq:,.0f}, {len(rows)} trades, {N_REQ[0]} requests, {time.time() - t0:.0f}s", flush=True)
orb = pd.DataFrame(rows).set_index("day")
os.makedirs("results", exist_ok=True)
orb.to_csv("results/hard_orb.csv")

# ------------------------------------------------------------------ swing: daily (adjusted + raw) and 15:49 bars
def daily(adj):
    out = {}
    for s in SWING_SYMBOLS:
        out[s] = pd.Series({pd.Timestamp(b["t"][:10]): b["c"] for b in paged(
            "/v2/stocks/bars", "bars", s, symbols=s, timeframe="1Day", adjustment=adj, start="2015-01-01")})
    return pd.DataFrame(out)

adj, raw = daily("all"), daily("raw")
factor = adj / raw
px1549 = {s: {} for s in SWING_SYMBOLS}
for s in SWING_SYMBOLS:
    for b in paged("/v2/stocks/bars", "bars", s, symbols=s, timeframe="1Min", adjustment="raw",
                   start=f"{days[0]}T13:00:00Z", end=f"{days[-1]}T21:30:00Z"):
        t = dt.datetime.fromisoformat(b["t"].replace("Z", "+00:00")).astimezone(NY)
        if t.date() in cal and t == cal[t.date()][1] - dt.timedelta(minutes=11):
            px1549[s][t.date()] = b["c"]
print(f"swing data loaded, {N_REQ[0]} requests, {time.time() - t0:.0f}s", flush=True)

seq, pos, srows, curve = CAP, {}, [], {}
prev_day = None
for d in days:
    ts = pd.Timestamp(d)
    if any(d not in px1549[s] or ts not in factor.index for s in SWING_SYMBOLS):
        continue
    live = {s: px1549[s][d] * factor.at[ts, s] for s in SWING_SYMBOLS}      # adjusted 15:49 price
    if prev_day is not None:
        for s, p in pos.items():                                         # mark to market + borrow
            seq += p["sh"] * (live[s] - p["last"]); p["last"] = live[s]
            if p["sh"] < 0:
                seq -= abs(p["sh"]) * live[s] * BORROW * (d - prev_day).days / 365
    t_act = cal[d][1] - dt.timedelta(minutes=10, seconds=-5)
    gross_used = sum(abs(p["sh"]) * live[s] for s, p in pos.items())
    for s in SWING_SYMBOLS:
        hist = adj[s][adj.index < ts].dropna()
        ind = swing_indicators(pd.concat([hist, pd.Series([live[s]], index=[ts])]))
        row = ind.iloc[-1]
        if s in pos:
            p = pos[s]
            why = swing_exit(row, p["side"], p["stop"], (ts - p["d0"]).days)
            if not why:
                continue
            q = quote(s, t_act) or (px1549[s][d],) * 2
            fill = (q[0] if p["side"] == 1 else q[1]) * factor.at[ts, s]
            sh = abs(p["sh"])
            fee = fees(sh * fill, sh) if p["side"] == 1 else 0.0       # closing a long is a sale; covering a short is a buy
            seq += p["sh"] * (fill - live[s]) - fee
            srows.append({"symbol": s, "side": p["side"], "entry_day": p["d0"].date(), "exit_day": d, "why": why,
                          "entry": p["entry"], "exit": fill, "pnl": p["sh"] * (fill - p["entry"]) - fee - p["fee"]})
            gross_used -= sh * live[s]
            del pos[s]
            continue
        side = swing_entry(row)
        if not side:
            continue
        q = quote(s, t_act) or (px1549[s][d],) * 2
        fill = (q[1] if side == 1 else q[0]) * factor.at[ts, s]
        qty = math.floor(size(seq, STOP_ATR * row.move, gross_used) / fill)
        if qty < 1:
            continue
        fee = fees(qty * fill, qty) if side == -1 else 0.0          # a short sale is a sale
        seq += side * qty * (live[s] - fill) - fee
        gross_used += qty * fill
        pos[s] = {"sh": side * qty, "side": side, "entry": fill, "last": live[s], "d0": ts, "fee": fee,
                  "stop": swing_stop(fill, side, row.move)}
    curve[ts] = seq
    prev_day = d
swing = pd.DataFrame(srows)
swing.to_csv("results/hard_swing.csv", index=False)
swing_curve = pd.Series(curve)
swing_curve.to_csv("results/hard_swing_curve.csv")


# ------------------------------------------------------------------ report
def summary(name, eqs, pnl, start=CAP):
    full = pd.concat([pd.Series([start], index=[eqs.index[0] - pd.Timedelta(days=10)]), eqs])
    y = (eqs.index[-1] - eqs.index[0]).days / 365.25
    end = eqs.iloc[-1]
    m = full.resample("ME").last().ffill().pct_change().dropna()
    yrs = full.resample("YE").last().ffill().pct_change().dropna()
    print(f"\n=== {name}")
    print(f"$25,000 -> ${end:,.0f} | {((end / start) ** (1 / y) - 1) if end > 0 else -1:+.1%}/yr | worst drop "
          f"{(full / full.cummax() - 1).min():.1%} | avg ${(end - start) / (y * 12):,.0f}/month | trades {len(pnl)}, "
          f"win rate {(pnl > 0).mean():.0%} | losing months {(m < 0).mean():.0%}")
    print("by year: " + "  ".join(f"{d.year}:{v:+.0%}" for d, v in yrs.items()))

orb.index = pd.to_datetime(orb.index)
summary("DAY TRADING (ORB, QQQ), measured costs", orb.equity, orb.pnl)
print(f"exits: {orb.how.value_counts().to_dict()} | avg leverage {orb.lev.mean():.1f}x")
print(f"half spread at entry: median {orb.half_spread_pct.median():.4%}, mean {orb.half_spread_pct.mean():.4%}")
entry_slip = (orb.side * (orb.entry - orb.signal) / orb.signal)
st = orb[orb.how == "stop"]
stop_slip = (-st.side * (st.exit - st.stop) / st.stop)
print(f"entry vs. last price: median {entry_slip.median():.4%}, mean {entry_slip.mean():.4%}")
print(f"stop fills worse than the stop: median {stop_slip.median():.4%}, mean {stop_slip.mean():.4%}")
print(f"fees: ${orb.fee.sum():,.0f} total")
print(f"long pnl ${orb.pnl[orb.side == 1].sum():,.0f}, short pnl ${orb.pnl[orb.side == -1].sum():,.0f}")
if len(swing_curve):
    summary("SWING (RSI 2, SPY/IWM/DIA), measured costs", swing_curve, swing.pnl if len(swing) else pd.Series(dtype=float))
    if len(swing):
        print(f"exits: {swing.why.value_counts().to_dict()} | long pnl ${swing.pnl[swing.side == 1].sum():,.0f}, "
              f"short pnl ${swing.pnl[swing.side == -1].sum():,.0f}")
last = orb.iloc[-1]
print(f"\nCheck against the live account: last simulated day {orb.index[-1].date()}: "
      f"{'long' if last.side == 1 else 'short'} {last.qty:.0f} @ {last.entry:.2f} (signal {last.signal:.2f}), "
      f"exit {last.how} @ {last.exit:.2f}, P&L ${last.pnl:,.0f}")
print(f"\nRemaining assumptions: SEC fee ${SEC_FEE * 1e6:.2f}/million and FINRA TAF for all years; borrow fee "
      f"{BORROW:.1%}/yr on overnight shorts; orders fill at the quoted bid/ask (no queue, no partial fills); "
      f"day-trading entry at 9:35:10; stop = first trade through the stop minus half the entry spread; "
      f"target fills only if traded 1 cent through. Requests: {N_REQ[0]}, time {time.time() - t0:.0f}s.")
