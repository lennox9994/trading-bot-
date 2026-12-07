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
