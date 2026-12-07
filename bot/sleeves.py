"""Work out what each sleeve currently owns, purely from Alpaca's records."""
from collections import defaultdict
from config import START_CAPITAL, START_DATE
from strategies import SLEEVES


def owner_of(symbol):
    for name, cfg in SLEEVES.items():
        if symbol in cfg["tradeable"]:
            return name
    return None


def sleeve_books(api):
    """Returns {sleeve: {"cash": $, "positions": {sym: {"qty", "value", "price"}}, "value": $}}."""
    books = {n: {"cash": float(START_CAPITAL[n]), "positions": {}, "value": 0.0} for n in SLEEVES}
    for a in api.activities(after=START_DATE):
        n = owner_of(a.get("symbol"))
        if not n:
            continue
        if a["activity_type"] == "FILL":
            amt = float(a["qty"]) * float(a["price"])
            books[n]["cash"] += amt if a["side"].startswith("sell") else -amt
        elif a["activity_type"] == "DIV":
            books[n]["cash"] += float(a["net_amount"])
    for p in api.positions():
        n = owner_of(p["symbol"])
        if n:
            books[n]["positions"][p["symbol"]] = {
                "qty": float(p["qty"]), "value": float(p["market_value"]),
                "price": float(p["current_price"])}
    for b in books.values():
        b["value"] = b["cash"] + sum(p["value"] for p in b["positions"].values())
    return books


def open_trades(acts, symbols):
    """{symbol: {"side": +1/-1, "date": "YYYY-MM-DD", "price": avg entry}} for
    positions that are open according to the fills (oldest first)."""
    state = {}
    for a in sorted((a for a in acts if a.get("activity_type") == "FILL" and a.get("symbol") in symbols),
                    key=lambda a: a.get("transaction_time") or a.get("date")):
        s, q, p = a["symbol"], float(a["qty"]), float(a["price"])
        q = -q if a["side"].startswith("sell") else q
        t = state.get(s, {"qty": 0.0, "cost": 0.0})
        if abs(t["qty"]) < 1e-9:
            t = {"qty": 0.0, "cost": 0.0, "date": (a.get("transaction_time") or a.get("date"))[:10]}
        if t["qty"] == 0 or (t["qty"] > 0) == (q > 0):      # opening / adding
            t["cost"] += q * p
        else:                                              # reducing
            t["cost"] *= (t["qty"] + q) / t["qty"] if t["qty"] else 0
        t["qty"] += q
        state[s] = t
    return {s: {"side": 1 if t["qty"] > 0 else -1, "date": t["date"], "price": t["cost"] / t["qty"]}
            for s, t in state.items() if abs(t["qty"]) > 1e-9}
