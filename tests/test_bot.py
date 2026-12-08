"""Offline test: runs the real bot code against a fake in-memory Alpaca account
that uses real daily prices (intraday prices are made up from them).
Checks both bots trade, the day trade is always closed before the close,
bookkeeping per bot matches the account, kill lines work, the old SGOV
position gets sold and the dashboard builds.

    python tests/test_bot.py
"""
import sys, os, datetime as dt, itertools
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "bot"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pandas as pd
import run, sleeves, report, history, config, dashboard
config.ENABLED.update({"orb", "swing"})          # test both bots, even if one is paused live
from backtest import yahoo
from strategies import SLEEVES, ORB_SYMBOL, SWING_SYMBOLS, MAX_LEV

NY = run.NY
UTC = dt.timezone.utc


class FakeAlpaca:
    def __init__(self, px):
        self.px, self.cash = px, 100_000.0
        self.pos, self.acts, self.orders, self.ids = {}, [], {}, itertools.count()
        self.now = None

    # ---- prices: morning = between yesterday's and today's close, afternoon = today's close
    def _closes(self, s): return self.px[s][self.px.index.date <= self.now.date()].dropna()
    def price(self, s):
        c = self._closes(s)
        if self.now.time() < dt.time(12):
            return round(float((c.iloc[-1] + c.iloc[-2]) / 2), 2)
        return round(float(c.iloc[-1]), 2)
    last_price = price

    def clock(self):
        return {"is_open": dt.time(9, 30) <= self.now.time() < dt.time(16), "timestamp": self.now.isoformat()}
    def calendar(self, a, b):
        return [{"date": str(d.date()), "open": "09:30", "close": "16:00"} for d in self.px.index if a <= str(d.date()) <= b]
    def daily_closes(self, syms, start, adjustment="all"):
        return {s: [(str(d.date()), v) for d, v in self.px[s].dropna().items() if str(d.date()) >= start[:10]] for s in syms}
    def bars(self, syms, timeframe, start, end=None, adjustment="split"):
        out = {}
        for s in syms:
            c = self._closes(s)
            if timeframe == "5Min":
                prev, today = float(c.iloc[-2]), float(c.iloc[-1])
                mid = (prev + today) / 2
                out[s] = [{"t": f"{self.now.date()}T14:30:00Z", "o": prev, "c": mid,
                           "h": max(prev, mid) * 1.001, "l": min(prev, mid) * 0.999, "v": 0},
                          {"t": f"{self.now.date()}T14:35:00Z", "o": mid, "c": mid, "h": mid, "l": mid, "v": 0}]
                continue
            c = c[c.index >= pd.Timestamp(start[:10])]
            out[s] = [{"t": f"{d.date()}T05:00:00Z", "o": v, "h": v * 1.01, "l": v * 0.99, "c": v, "v": 0} for d, v in c.items()]
        return out
    def positions(self):
        return [{"symbol": s, "qty": str(q), "market_value": str(q * self.price(s)),
                 "current_price": str(self.price(s)), "unrealized_pl": "0"} for s, q in self.pos.items() if abs(q) > 1e-9]
    def gross(self): return sum(abs(q) * self.price(s) for s, q in self.pos.items())
    def equity(self): return self.cash + sum(q * self.price(s) for s, q in self.pos.items())
    def account(self):
        e = self.equity()
        return {"equity": str(e), "buying_power": str(4 * e - self.gross()), "daytrading_buying_power": str(4 * e - self.gross())}
    def activities(self, after): return [a for a in self.acts if a["transaction_time"][:10] >= after]
    def order(self, oid): return self.orders[oid]
    def open_orders(self, symbols=None):
        return [o for o in self.orders.values() if o["status"] == "new" and (not symbols or o["symbol"] in symbols)]
    def cancel_order(self, oid): self.orders[oid]["status"] = "canceled"

    def _fill(self, sym, side, qty):
        p = self.price(sym)
        held = self.pos.get(sym, 0)
        kind = side if side == "buy" or held > 0 else "sell_short"
        self.pos[sym] = held + (qty if side == "buy" else -qty)
        self.cash += -qty * p if side == "buy" else qty * p
        t = self.now.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.acts.append({"activity_type": "FILL", "symbol": sym, "side": kind, "qty": str(qty),
                          "price": str(p), "transaction_time": t})
        oid = str(next(self.ids))
        self.orders[oid] = {"id": oid, "symbol": sym, "side": side, "status": "filled", "filled_qty": qty, "filled_avg_price": p}
        return self.orders[oid]

    def submit(self, symbol, side, qty=None, notional=None, order_class=None, **kw):
        o = self._fill(symbol, side, float(qty))
        if order_class == "bracket":            # the two exit legs stay open until cancelled
            for leg in ("limit", "stop"):
                oid = str(next(self.ids))
                self.orders[oid] = {"id": oid, "symbol": symbol, "side": "sell" if side == "buy" else "buy",
                                    "type": leg, "status": "new"}
        return o
    def close_position(self, sym):
        assert not self.open_orders([sym]), "closing while exit orders are still open"
        q = self.pos[sym]
        return self._fill(sym, "sell" if q > 0 else "buy", abs(q))


syms = sorted({s for c in SLEEVES.values() for s in c["tradeable"]} | {"SGOV"})
px = pd.concat([yahoo(s) for s in syms], axis=1, sort=True).ffill()
px.index = pd.to_datetime(px.index)
START = "2025-03-03"
days = [d.date() for d in px.index if d >= pd.Timestamp(START)][:60]

for m in (sleeves, history, config, dashboard, run, report):
    if hasattr(m, "START_DATE"):
        m.START_DATE = START
fake = FakeAlpaca(px)
run.Alpaca = report.Alpaca = dashboard.Alpaca = lambda: fake
run._now = lambda: fake.now
def _sleep(s): fake.now += dt.timedelta(seconds=s)
run._sleep = _sleep

# the old bot's SGOV, bought the day before the start
fake.now = dt.datetime.combine(days[0] - dt.timedelta(days=3), dt.time(10, 15), NY)
fake._fill("SGOV", "buy", 495.0)
sgov_cost = 495.0 * fake.price("SGOV")

def run_mode(mode, day, at, *flags):
    fake.now = dt.datetime.combine(day, at, NY)
    sys.argv = ["run.py", mode, *flags]
    run.main()

max_lev = 0
for d in days:
    run_mode("orb-open", d, dt.time(9, 10))
    max_lev = max(max_lev, fake.gross() / fake.equity())
    run_mode("afternoon", d, dt.time(15, 25))
    assert fake.now.time() >= dt.time(15, 50), "afternoon run did not wait for 15:50"
    assert abs(fake.pos.get(ORB_SYMBOL, 0)) < 1e-9, f"day trade still open after the close on {d}"
    assert "SGOV" not in {p["symbol"] for p in fake.positions()}, "old SGOV position not sold"
    books = sleeves.sleeve_books(fake)
    sw = books["swing"]
    assert sum(abs(p["value"]) for p in sw["positions"].values()) <= MAX_LEV * sw["value"] * 1.02, "swing above 4x"

sgov_sell = next(a for a in fake.acts if a["symbol"] == "SGOV" and a["side"] == "sell")
sgov_pnl = float(sgov_sell["qty"]) * float(sgov_sell["price"]) - sgov_cost
acct_pnl = fake.equity() - 100_000 - sgov_pnl
bot_pnl = sum(b["value"] for b in books.values()) - 50_000
assert abs(acct_pnl - bot_pnl) < 0.01, (acct_pnl, bot_pnl)
orb_days = {a["transaction_time"][:10] for a in fake.acts if a["symbol"] == ORB_SYMBOL}
swing_fills = [a for a in fake.acts if a["symbol"] in SWING_SYMBOLS]
shorts = [a for a in fake.acts if a["side"] == "sell_short"]
assert len(orb_days) > len(days) / 2, "ORB traded on too few days"
assert swing_fills, "swing bot never traded"
print(f"\nOK: {len(days)} days | ORB traded on {len(orb_days)} days | swing fills {len(swing_fills)} | "
      f"short sales {len(shorts)} | max leverage of the account {max_lev:.1f}x | "
      f"bot P&L ${bot_pnl:,.2f} == account P&L ${acct_pnl:,.2f} (without the old SGOV)")
report.main()

# --- kill line math (synthetic curve)
s = pd.Series([100.0, 80.0, 60.0], index=pd.to_datetime(["2025-03-03", "2025-03-04", "2025-03-05"]))
lim = config.KILL_DRAWDOWN["swing"]
assert history.kill_status("swing", s, 100 * (1 - lim) - 1)[0] == "OUT"
assert history.kill_status("swing", s, 100 * (1 - lim / 2) - 1)[0] == "WATCH"
assert history.kill_status("swing", s, 99.0)[0] == "OK"

# --- a killed bot closes its trades and opens no new ones
real_kill = run.kill_status
run.kill_status = lambda *a: ("OUT", -0.7, 0.6)
n0 = len(fake.acts)
for d in [d.date() for d in px.index if d > pd.Timestamp(days[-1])][:5]:
    run_mode("orb-open", d, dt.time(9, 10))
    run_mode("afternoon", d, dt.time(15, 25))
    assert not fake.positions(), f"killed bots still hold {fake.positions()}"
assert all(a["side"] in ("sell", "buy") and a["symbol"] in SWING_SYMBOLS for a in fake.acts[n0:]), "killed bot opened trades"
print("OK: kill line closes the trades and stops new ones")
run.kill_status = real_kill
last_day = d

# --- resume
os.environ["BOT_RESUME_SWING"] = str(last_day)
eq = history.sleeve_equity(fake, run.load_prices(fake, last_day + dt.timedelta(days=1)))["swing"]
assert history.kill_status("swing", eq, sleeves.sleeve_books(fake)["swing"]["value"])[0] == "OK"
print("OK: resume date switches the bot back on")

# --- late start: no day trade if GitHub starts the job after 9:50
n0 = len(fake.acts)
d = [d.date() for d in px.index if d > pd.Timestamp(last_day)][0]
run_mode("orb-open", d, dt.time(9, 55))
run_mode("orb-open", d, dt.time(8, 10))           # the winter/summer twin outside the window
assert len(fake.acts) == n0, "traded although too late / outside the window"
print("OK: late or out-of-window runs do nothing")

# --- dry run places no orders
run_mode("afternoon", d, dt.time(20, 0), "--dry-run")
run_mode("orb-open", d, dt.time(20, 0), "--dry-run")
assert len(fake.acts) == n0
print("OK: dry run places no orders")

# --- dashboard
data = dashboard.collect(fake)
assert data["fills"] and data["curve"] and data["candles"]["QQQ"] and len(data["signals"]) == 3
assert abs(data["total"]["value"] - sum(b["value"] for b in sleeves.sleeve_books(fake).values())) < 0.01
path = dashboard.render(data, os.path.join(os.path.dirname(__file__), "..", "site"))
print("OK: dashboard written to", path, "| fills:", len(data["fills"]))
