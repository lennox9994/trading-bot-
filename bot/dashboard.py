"""Build the dashboard website (site/index.html) from the Alpaca paper account.

    python bot/dashboard.py [out_dir]

Shows both bots: all-time and today's P&L, every trade on the charts,
today's day trade (first 5-minute bar, stop, target) and the swing signals.
"""
import json, os, sys, datetime as dt
from zoneinfo import ZoneInfo
import pandas as pd
from alpaca import Alpaca
from config import START_CAPITAL, START_DATE, MONTHLY_GOAL
from history import sleeve_equity, kill_status, _day
from sleeves import sleeve_books, owner_of, open_trades
from strategies import (SLEEVES, ORB_SYMBOL, ORB_TARGET_R, SWING_SYMBOLS, RISK, MAX_LEV,
                        orb_plan, swing_indicators, swing_entry, swing_stop, RSI_LOW, RSI_HIGH)
import run as runmod

NY = ZoneInfo("America/New_York")
CHART_SYMBOLS = [ORB_SYMBOL] + SWING_SYMBOLS


def _ny_epoch(iso):
    """Alpaca UTC timestamp -> 'wall clock New York' seconds, so the chart shows NY time."""
    t = dt.datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(NY)
    return int(t.replace(tzinfo=dt.timezone.utc).timestamp())


def _curve(s):
    return [{"time": str(d.date()), "value": round(float(v), 2)} for d, v in s.items()]


def collect(api):
    clock = api.clock()
    now_ny = dt.datetime.fromisoformat(clock["timestamp"]).astimezone(NY)
    today = now_ny.date()
    px = runmod.load_prices(api, today)                      # completed days, real prices
    acts = api.activities(after=START_DATE)
    books = sleeve_books(api)
    eqs = sleeve_equity(api, px, acts)
    days = max((today - dt.date.fromisoformat(START_DATE)).days, 1)
    raw_pos = {p["symbol"]: p for p in api.positions()}

    # ---- fills
    fills = []
    for a in acts:
        bot = owner_of(a.get("symbol"))
        if a.get("activity_type") != "FILL" or not bot:
            continue
        q_, p_ = float(a["qty"]), float(a["price"])
        fills.append({"date": _day(a), "time": a.get("transaction_time", _day(a)), "symbol": a["symbol"],
                      "bot": bot, "side": "buy" if a["side"].startswith("buy") else "sell",
                      "short": a["side"] == "sell_short",
                      "qty": round(q_, 4), "price": round(p_, 4), "amount": round(q_ * p_, 2)})
    fills.sort(key=lambda f: f["time"])
    today_fills = [f for f in fills if f["date"] == str(today)]

    # ---- per bot
    bots, total_curve = [], None
    for n, cfg in SLEEVES.items():
        b, eq, cap = books[n], eqs[n], START_CAPITAL[n]
        s = eq.copy()
        if s.empty or s.index[-1].date() < today:
            s.loc[pd.Timestamp(today)] = b["value"]
        else:
            s.iloc[-1] = b["value"]
        prev = float(s.iloc[-2]) if len(s) >= 2 else cap
        state, dd, lim = kill_status(n, eq, b["value"])
        positions = []
        for sym, p in b["positions"].items():
            rp = raw_pos.get(sym, {})
            positions.append({"symbol": sym, "qty": round(p["qty"], 4), "price": round(p["price"], 2),
                              "value": round(p["value"], 2),
                              "unrealized": round(float(rp.get("unrealized_pl", 0) or 0), 2),
                              "today": round(float(rp.get("unrealized_intraday_pl", 0) or 0), 2)})
        bots.append({"key": n, "label": cfg["label"], "start": cap, "value": round(b["value"], 2),
                     "pnl": round(b["value"] - cap, 2), "pnl_pct": b["value"] / cap - 1,
                     "per_month": round((b["value"] - cap) / max(days / 30.44, 1.0), 2),
                     "today_pnl": round(b["value"] - prev, 2),
                     "trades": sum(1 for f in fills if f["bot"] == n),
                     "kill": {"state": state, "dd": dd, "limit": lim},
                     "positions": positions, "curve": _curve(s)})
        total_curve = s if total_curve is None else total_curve.add(s, fill_value=0)

    total_start = sum(START_CAPITAL.values())
    total_value = sum(b["value"] for b in bots)
    total_prev = total_value - sum(b["today_pnl"] for b in bots)

    # ---- charts: daily candles (400 days, also used for the swing signals) + intraday
    daily = api.bars(CHART_SYMBOLS, "1Day", (today - dt.timedelta(days=420)).isoformat())
    candles = {s: [{"time": b["t"][:10], "open": b["o"], "high": b["h"], "low": b["l"], "close": b["c"]}
                   for b in daily.get(s, [])] for s in CHART_SYMBOLS}
    last_session = max((c[-1]["time"] for c in candles.values() if c), default=str(today))
    session_day = str(today) if clock["is_open"] or str(today) == last_session else last_session
    intraday = api.bars(CHART_SYMBOLS, "5Min", f"{session_day}T13:00:00Z", f"{session_day}T21:00:00Z")
    intra = {s: [{"time": _ny_epoch(b["t"]), "open": b["o"], "high": b["h"], "low": b["l"], "close": b["c"]}
                 for b in intraday.get(s, []) if "09:30" <= dt.datetime.fromisoformat(b["t"].replace("Z", "+00:00")).astimezone(NY).strftime("%H:%M") < "16:00"]
             for s in CHART_SYMBOLS}
    q = pd.Series({pd.Timestamp(c["time"]): c["close"] for c in candles.get(ORB_SYMBOL, [])})
    q = q[q.index >= pd.Timestamp(START_DATE)]
    qqq_curve = [{"time": str(d.date()), "value": round(total_start * v / q.iloc[0], 2)} for d, v in q.items()] if len(q) else []

    # ---- ORB: the session's first 5-minute bar and what the rules say
    orb = {"session_day": session_day, "bar": None, "plan": None}
    qb = intra.get(ORB_SYMBOL, [])
    if len(qb) >= 2:
        first, second = qb[0], qb[1]
        orb["bar"] = {k: first[k] for k in ("open", "high", "low", "close")}
        plan = orb_plan({"o": first["open"], "h": first["high"], "l": first["low"], "c": first["close"]},
                        second["open"], books["orb"]["value"])
        if plan:
            orb["plan"] = {"side": plan["side"], "entry": second["open"], "stop": plan["stop"],
                           "target": plan["target"], "risk": plan["risk"], "qty": plan["qty"],
                           "lev": plan["qty"] * second["open"] / books["orb"]["value"]}

    # ---- swing: indicators on the latest closes, open trades with their stops
    trades = open_trades(acts, SWING_SYMBOLS)
    signals = []
    for s in SWING_SYMBOLS:
        closes = pd.Series({pd.Timestamp(c["time"]): c["close"] for c in candles.get(s, [])})
        if len(closes) < 200:
            continue
        ind = swing_indicators(closes)
        row = ind.iloc[-1]
        sig = {"symbol": s, "date": str(ind.index[-1].date()), "close": round(row.close, 2),
               "rsi": round(row.rsi, 1), "sma200": round(row.sma200, 2), "sma5": round(row.sma5, 2),
               "above": bool(row.close > row.sma200), "entry": swing_entry(row), "trade": None,
               "rsi_series": [{"time": str(d.date()), "value": round(v, 1)} for d, v in ind.rsi.iloc[-120:].items()]}
        if s in trades:
            t = trades[s]
            move0 = ind["move"][ind.index <= pd.Timestamp(t["date"])].iloc[-1]
            sig["trade"] = {"side": t["side"], "date": t["date"], "price": round(t["price"], 2),
                            "stop": round(swing_stop(t["price"], t["side"], move0), 2)}
        signals.append(sig)

    return {
        "generated": now_ny.strftime("%d.%m.%Y %H:%M") + " New York",
        "market_open": bool(clock["is_open"]),
        "start_date": START_DATE, "goal": MONTHLY_GOAL,
        "rules": {"risk": RISK, "max_lev": MAX_LEV, "target_r": ORB_TARGET_R, "rsi_low": RSI_LOW, "rsi_high": RSI_HIGH},
        "total": {"start": total_start, "value": round(total_value, 2), "pnl": round(total_value - total_start, 2),
                  "pnl_pct": total_value / total_start - 1,
                  "per_month": round((total_value - total_start) / max(days / 30.44, 1.0), 2),
                  "today_pnl": round(total_value - total_prev, 2),
                  "today_pct": total_value / total_prev - 1 if total_prev else 0},
        "bots": bots, "curve": _curve(total_curve), "qqq_curve": qqq_curve,
        "fills": fills, "today_fills": today_fills, "session_day": session_day,
        "candles": candles, "intraday": intra, "orb": orb, "signals": signals,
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
