"""Build the dashboard website (site/index.html) from the Alpaca paper account.

    python bot/dashboard.py            # writes site/index.html

Shows all-time P&L, today's P&L and trades, a chart with every buy/sell,
today's intraday chart, why the bot is positioned the way it is, and what
the learning step chose each month.
"""
import json, os, sys, datetime as dt
from zoneinfo import ZoneInfo
import pandas as pd
from alpaca import Alpaca
from config import START_CAPITAL, START_DATE, KILL_DRAWDOWN
from history import sleeve_equity, kill_status, _day
from sim import simulate
from sleeves import sleeve_books, owner_of
from strategies import SLEEVES, PAIRS, CASH, GRID, learned_params, _weights_series
import run as runmod

NY = ZoneInfo("America/New_York")
SLEEVE = "aggressive"
CHART_SYMBOLS = ["TQQQ", "UPRO", "QQQ", "SPY"]


def _ny_epoch(iso):
    """Alpaca UTC timestamp -> 'wall clock New York' seconds, so the chart shows NY time."""
    t = dt.datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(NY)
    return int(t.replace(tzinfo=dt.timezone.utc).timestamp())


def collect(api):
    clock = api.clock()
    now_ny = dt.datetime.fromisoformat(clock["timestamp"]).astimezone(NY)
    today = now_ny.date()
    px = runmod.load_prices(api, today)                      # completed days, fully adjusted
    px_raw = runmod.load_prices(api, today, "split")         # completed days, real prices
    acts = api.activities(after=START_DATE)
    books = sleeve_books(api)
    book = books[SLEEVE]
    eq = sleeve_equity(api, px_raw, acts)[SLEEVE]
    value_now = book["value"]
    start_cap = START_CAPITAL[SLEEVE]

    # ---- equity curves: bot, QQQ buy & hold, same rules in the backtest
    curve = [{"time": str(d.date()), "value": round(v, 2)} for d, v in eq.items()]
    if not curve or curve[-1]["time"] < str(today):
        curve.append({"time": str(today), "value": round(value_now, 2)})
    q = px_raw["QQQ"][px_raw.index >= pd.Timestamp(START_DATE)]
    qqq_curve = [{"time": str(d.date()), "value": round(start_cap * v / q.iloc[0], 2)} for d, v in q.items()] if len(q) else []
    bt = simulate(SLEEVES[SLEEVE], px, START_DATE, start_cap) if len(q) else pd.Series(dtype=float)
    bt_curve = [{"time": str(d.date()), "value": round(v, 2)} for d, v in bt.items()]

    prev_close_value = float(eq.iloc[-1]) if len(eq) and eq.index[-1].date() < today else start_cap
    if len(eq) >= 2 and eq.index[-1].date() == today:
        prev_close_value = float(eq.iloc[-2])

    # ---- trades
    fills = []
    for a in acts:
        if a.get("activity_type") != "FILL" or owner_of(a.get("symbol")) != SLEEVE:
            continue
        q_, p_ = float(a["qty"]), float(a["price"])
        fills.append({"date": _day(a), "time": a.get("transaction_time", _day(a)), "symbol": a["symbol"],
                      "side": "buy" if a["side"].startswith("buy") else "sell",
                      "qty": round(q_, 4), "price": round(p_, 4), "amount": round(q_ * p_, 2)})
    fills.sort(key=lambda f: f["time"])
    today_fills = [f for f in fills if f["date"] == str(today)]

    # ---- daily candles (1 year) + intraday bars (today or the last session)
    start_1y = (today - dt.timedelta(days=400)).isoformat()
    daily = api.bars(CHART_SYMBOLS, "1Day", start_1y)
    candles = {s: [{"time": b["t"][:10], "open": b["o"], "high": b["h"], "low": b["l"], "close": b["c"]}
                   for b in daily.get(s, [])] for s in CHART_SYMBOLS}
    last_session = max((c[-1]["time"] for c in candles.values() if c), default=str(today))
    session_day = str(today) if clock["is_open"] or str(today) == last_session else last_session
    intraday = api.bars(CHART_SYMBOLS, "5Min", f"{session_day}T13:00:00Z", f"{session_day}T21:00:00Z")
    intra = {s: [{"time": _ny_epoch(b["t"]), "open": b["o"], "high": b["h"], "low": b["l"], "close": b["c"]}
                 for b in intraday.get(s, [])] for s in CHART_SYMBOLS}

    # ---- why the bot is positioned like this
    choice = learned_params(px)
    sma, cap, tv = choice["params"]
    reasons = []
    for lev, base in PAIRS.items():
        s = px[base].dropna()
        avg = s.iloc[-sma:].mean()
        vol = s.pct_change().iloc[-20:].std() * 252 ** 0.5
        lev_vol = px[lev].dropna().pct_change().iloc[-20:].std() * 252 ** 0.5
        on = s.iloc[-1] > avg and vol < cap
        reasons.append({"lev": lev, "base": base, "close": round(float(s.iloc[-1]), 2), "avg": round(float(avg), 2),
                        "above": bool(s.iloc[-1] > avg), "vol": round(float(vol), 3), "cap": cap,
                        "calm": bool(vol < cap), "lev_vol": round(float(lev_vol), 3), "tv": tv,
                        "weight": round(float(min(1, tv / lev_vol) / len(PAIRS)) if on else 0.0, 3),
                        "on": bool(on)})
    targets = SLEEVES[SLEEVE]["fn"](px)

    # ---- learning log: the choice made at the start of each month (last 12 months)
    learn = []
    month_starts = sorted({pd.Timestamp(d.year, d.month, 1) for d in px.index[-260:]})
    for m in month_starts:
        first_day = px.index[px.index >= m]
        if not len(first_day):
            continue
        c = learned_params(px.loc[:first_day[0]])
        prev = learn[-1]["params"] if learn else None
        learn.append({"month": m.strftime("%Y-%m"), "params": list(c["params"]),
                      "changed": prev is not None and prev != list(c["params"]), "note": c["note"],
                      "score": round(c["scores"].get(c["params"], float("nan")), 2) if c["scores"] else None})

    state, dd, lim = kill_status(SLEEVE, eq, value_now)
    positions = [{"symbol": s, "qty": round(p["qty"], 4), "price": round(p["price"], 2), "value": round(p["value"], 2)}
                 for s, p in book["positions"].items()]
    raw_pos = {p["symbol"]: p for p in api.positions()}
    for p in positions:
        rp = raw_pos.get(p["symbol"], {})
        p["unrealized"] = round(float(rp.get("unrealized_pl", 0) or 0), 2)
        p["today"] = round(float(rp.get("unrealized_intraday_pl", 0) or 0), 2)

    days = max((today - dt.date.fromisoformat(START_DATE)).days, 1)
    return {
        "generated": now_ny.strftime("%d.%m.%Y %H:%M") + " New York",
        "market_open": bool(clock["is_open"]),
        "start_date": START_DATE, "start_capital": start_cap,
        "value": round(value_now, 2), "pnl": round(value_now - start_cap, 2),
        "pnl_pct": (value_now / start_cap - 1),
        "per_month": round((value_now - start_cap) / (days / 30.44), 2),
        "today_pnl": round(value_now - prev_close_value, 2),
        "today_pct": value_now / prev_close_value - 1 if prev_close_value else 0,
        "goal": 5000,
        "kill": {"state": state, "dd": dd, "limit": lim},
        "curve": curve, "qqq_curve": qqq_curve, "bt_curve": bt_curve,
        "fills": fills, "today_fills": today_fills, "session_day": session_day,
        "candles": candles, "intraday": intra, "positions": positions,
        "reasons": reasons, "targets": targets,
        "params": {"sma": sma, "cap": cap, "tv": tv, "note": choice["note"]},
        "learn": learn, "grid_size": len(GRID), "cash_symbol": CASH,
    }


def render(data, out_dir="site"):
    os.makedirs(out_dir, exist_ok=True)
    tpl = open(os.path.join(os.path.dirname(__file__), "dashboard_template.html"), encoding="utf-8").read()
    html = tpl.replace("/*__DATA__*/null", json.dumps(data, default=float).replace("</", "<\\/"))
    path = os.path.join(out_dir, "index.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    return path


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "site"
    print("Dashboard written to", render(collect(Alpaca()), out))


if __name__ == "__main__":
    main()
