"""Tiny Alpaca REST client. Hard-wired to the PAPER trading endpoint."""
import os, time, requests

PAPER_URL = "https://paper-api.alpaca.markets"
DATA_URL = "https://data.alpaca.markets"


class Alpaca:
    def __init__(self):
        key, secret = os.environ.get("ALPACA_KEY_ID"), os.environ.get("ALPACA_SECRET_KEY")
        if not key or not secret:
            raise SystemExit("Set ALPACA_KEY_ID and ALPACA_SECRET_KEY (paper keys) first.")
        self.s = requests.Session()
        self.s.headers.update({"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret})
        self.feed = os.environ.get("ALPACA_DATA_FEED", "iex")

    def _req(self, method, base, path, **kw):
        for attempt in range(4):
            r = self.s.request(method, base + path, timeout=30, **kw)
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(2 ** attempt)
                continue
            if r.status_code >= 400:
                raise RuntimeError(f"{method} {path} -> {r.status_code}: {r.text}")
            return r.json() if r.text else None
        r.raise_for_status()

    def get(self, path, **params):
        return self._req("GET", PAPER_URL, path, params=params)

    # --- trading -------------------------------------------------------
    def clock(self):                return self.get("/v2/clock")
    def account(self):              return self.get("/v2/account")
    def positions(self):            return self.get("/v2/positions")
    def asset(self, sym):           return self.get(f"/v2/assets/{sym}")
    def calendar(self, start, end): return self.get("/v2/calendar", start=start, end=end)
    def order(self, oid):           return self.get(f"/v2/orders/{oid}")

    def submit(self, **o):
        return self._req("POST", PAPER_URL, "/v2/orders", json=o)

    def close_position(self, sym):
        return self._req("DELETE", PAPER_URL, f"/v2/positions/{sym}")

    def open_orders(self, symbols=None):
        p = {"status": "open", "limit": 500}
        if symbols:
            p["symbols"] = ",".join(symbols)
        return self.get("/v2/orders", **p)

    def cancel_order(self, oid):
        return self._req("DELETE", PAPER_URL, f"/v2/orders/{oid}")

    def last_price(self, sym):
        d = self._req("GET", DATA_URL, f"/v2/stocks/{sym}/trades/latest", params={"feed": self.feed})
        return float(d["trade"]["p"])

    def activities(self, after):
        """All FILL and DIV activities after a date, oldest first."""
        out, token = [], None
        while True:
            p = {"activity_types": "FILL,DIV", "after": after, "direction": "asc", "page_size": 100}
            if token:
                p["page_token"] = token
            page = self.get("/v2/account/activities", **p)
            out += page
            if len(page) < 100:
                return out
            token = page[-1]["id"]

    # --- market data ---------------------------------------------------
    def bars(self, symbols, timeframe, start, end=None, adjustment="split"):
        """{symbol: [bar dicts with t,o,h,l,c,v]}."""
        out, token = {s: [] for s in symbols}, None
        while True:
            p = {"symbols": ",".join(symbols), "timeframe": timeframe, "start": start,
                 "adjustment": adjustment, "feed": self.feed, "limit": 10000}
            if end:
                p["end"] = end
            if token:
                p["page_token"] = token
            d = self._req("GET", DATA_URL, "/v2/stocks/bars", params=p)
            for s, bars in (d.get("bars") or {}).items():
                out[s] += bars
            token = d.get("next_page_token")
            if not token:
                return out

    def daily_closes(self, symbols, start, adjustment="all"):
        """{symbol: [(date, adjusted close), ...]} of daily bars since start."""
        out, token = {s: [] for s in symbols}, None
        while True:
            p = {"symbols": ",".join(symbols), "timeframe": "1Day", "start": start,
                 "adjustment": adjustment, "feed": self.feed, "limit": 10000}
            if token:
                p["page_token"] = token
            d = self._req("GET", DATA_URL, "/v2/stocks/bars", params=p)
            for s, bars in (d.get("bars") or {}).items():
                out[s] += [(b["t"][:10], b["c"]) for b in bars]
            token = d.get("next_page_token")
            if not token:
                return out
