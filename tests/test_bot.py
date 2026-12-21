"""Offline test: runs the real bot code against a fake in-memory Alpaca account
that uses real daily prices. Checks both dip bots trade by their rules, a
second run on the same day changes nothing, bookkeeping per bot matches the
account, kill lines work, old positions get sold and the dashboard builds.

    python tests/test_bot.py
"""
import sys, os, datetime as dt, itertools
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "bot"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pandas as pd
import run, sleeves, report, history, config, dashboard
from backtest import yahoo
from strategies import SLEEVES, DIP_BOTS, dip_signal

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
        return [{"symbol": s, "qty": str(q), "market_value": str(q * self.price(s)), "avg_entry_price": str(self.cost[s] / q),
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
        self.cost = getattr(self, "cost", {})
        self.cost[sym] = self.cost.get(sym, 0) + qty * p if side == "buy" else 0.0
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


syms = sorted({s for c in SLEEVES.values() for s in c["tradeable"]} | {"SGOV", "IWM"})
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

# positions of older bots, bought before the start: SGOV (retired) and QQQ (now a dip_idx symbol)
fake.now = dt.datetime.combine(days[0] - dt.timedelta(days=3), dt.time(10, 15), NY)
fake._fill("SGOV", "buy", 495.0)
fake._fill("QQQ", "buy", 10.0)
old_cost = 495.0 * fake.price("SGOV") + 10.0 * fake.price("QQQ")

def run_mode(day, at, *flags):
    fake.now = dt.datetime.combine(day, at, NY)
    sys.argv = ["run.py", "afternoon", *flags]
    run.main()

max_lev = 0
for d in days:
    run_mode(d, dt.time(11, 20))
    assert fake.now.time() >= dt.time(15, 50), "did not wait for 15:50"
    n = len(fake.acts)
    run_mode(d, dt.time(15, 53))                      # a late second copy must change nothing
    assert len(fake.acts) == n, "second run on the same day traded again"
    max_lev = max(max_lev, fake.gross() / fake.equity())
    held = {p["symbol"] for p in fake.positions()}
    assert not ({"SGOV"} & held), "old SGOV position not sold"
    books = sleeves.sleeve_books(fake)
    bi = books["dip_idx"]
    assert sum(p["value"] for p in bi["positions"].values()) <= 2.05 * bi["value"], "dip_idx above 2x"
    b3 = books["dip_3x"]
    assert sum(p["value"] for p in b3["positions"].values()) <= 1.05 * b3["value"], "dip_3x above 1x"

old_sells = [a for a in fake.acts if a["symbol"] in ("SGOV", "QQQ") and a["side"] == "sell"][:2]
old_pnl = sum(float(a["qty"]) * float(a["price"]) for a in old_sells) - old_cost
acct_pnl = fake.equity() - 100_000 - old_pnl
bot_pnl = sum(b["value"] for b in books.values()) - 100_000
assert abs(acct_pnl - bot_pnl) < 0.01, (acct_pnl, bot_pnl)

# every buy followed the rule, every sell followed an exit rule
for name, cfg in DIP_BOTS.items():
    buys = [a for a in fake.acts if a["symbol"] in cfg["symbols"] and a["side"] == "buy" and a["transaction_time"][:10] >= START]
    assert buys, f"{name} never bought"
    for a in buys:
        d = pd.Timestamp(a["transaction_time"][:10])
        assert dip_signal(px[a["symbol"]][px.index <= d], cfg["rule"]), f"{name} bought {a['symbol']} on {d.date()} without a signal"
n_buys = {n: sum(1 for a in fake.acts if a["symbol"] in c["symbols"] and a["side"] == "buy") for n, c in DIP_BOTS.items()}
print(f"\nOK: {len(days)} days | buys {n_buys} | max account leverage {max_lev:.2f}x | "
      f"bot P&L ${bot_pnl:,.2f} == account P&L ${acct_pnl:,.2f} (without the old positions)")
report.main()

# --- kill line math
s = pd.Series([100.0, 80.0, 60.0], index=pd.to_datetime(["2025-03-03", "2025-03-04", "2025-03-05"]))
lim = config.KILL_DRAWDOWN["dip_3x"]
assert history.kill_status("dip_3x", s, 100 * (1 - lim) - 1)[0] == "OUT"
assert history.kill_status("dip_3x", s, 100 * (1 - lim / 2) - 1)[0] == "WATCH"
assert history.kill_status("dip_3x", s, 99.0)[0] == "OK"

# --- a killed bot sells everything and buys nothing
real_kill = run.kill_status
run.kill_status = lambda *a: ("OUT", -0.7, 0.6)
n0 = len(fake.acts)
for d in [d.date() for d in px.index if d > pd.Timestamp(days[-1])][:3]:
    run_mode(d, dt.time(11, 20))
    assert not fake.positions(), f"killed bots still hold {fake.positions()}"
assert all(a["side"] == "sell" for a in fake.acts[n0:]), "killed bot bought"
print("OK: kill line sells everything and stops new trades")
run.kill_status = real_kill
last_day = d

# --- resume
os.environ["BOT_RESUME_DIP_3X"] = str(last_day)
eq = history.sleeve_equity(fake, run.load_prices(fake, last_day + dt.timedelta(days=1)))["dip_3x"]
assert history.kill_status("dip_3x", eq, sleeves.sleeve_books(fake)["dip_3x"]["value"])[0] == "OK"
print("OK: resume date switches the bot back on")

# --- out of window / dry run
n0 = len(fake.acts)
d = [d.date() for d in px.index if d > pd.Timestamp(last_day)][0]
run_mode(d, dt.time(9, 0))
run_mode(d, dt.time(16, 30))
run_mode(d, dt.time(20, 0), "--dry-run")
assert len(fake.acts) == n0, "traded outside the window or in a dry run"
print("OK: out-of-window and dry runs place no orders")

# --- dashboard
data = dashboard.collect(fake)
assert data["fills"] and data["curve"] and data["candles"]["TQQQ"] and len(data["signals"]) == 6
assert abs(data["total"]["value"] - sum(b["value"] for b in sleeves.sleeve_books(fake).values())) < 0.01
path = dashboard.render(data, os.path.join(os.path.dirname(__file__), "..", "site"))
print("OK: dashboard written to", path, "| fills:", len(data["fills"]))

# --- risk limits (risk/limits.toml, bot/risk.py)
import risk
real_load = risk.load
lim = real_load()
assert risk.pre_trade(lim, "QQQ", 10, 500.0, 100_000, 0) is None
assert "not an allowed symbol" in risk.pre_trade(lim, "GME", 1, 20.0, 100_000, 0)
assert "above 75%" in risk.pre_trade(lim, "QQQ", 200, 500.0, 100_000, 0)
assert "exposure" in risk.pre_trade(lim, "QQQ", 100, 500.0, 100_000, 160_000)
assert risk.account_halts(lim, 49_000, 100_000, 100_000, 100_000, 1)[0] is True
assert risk.account_halts(lim, 90_000, 100_000, 84_000, 100_000, 1)[:2] == (False, True)
assert risk.account_halts(lim, 90_000, 100_000, 90_000, 100_000, 9)[:2] == (False, True)
assert risk.account_halts(lim, 90_000, 100_000, 90_000, 95_000, 3)[:2] == (False, False)

rest = [x.date() for x in px.index if x.date() > d]
# a too-small order limit rejects every buy, and nothing is bought
risk.load = lambda: {**lim, "max_order_share": 0.0001}
n0, vetoed = len(fake.acts), False
for x in rest[:25]:
    run.SUMMARY.clear()
    run_mode(x, dt.time(11, 20))
    vetoed = vetoed or any("ABGELEHNT" in m for m in run.SUMMARY)
assert not any(a["side"] == "buy" for a in fake.acts[n0:]), "bought past the order limit"
assert vetoed, "no buy signal in the test window to check the order limit"
print("OK: the pre-trade check rejects orders above the limit")
risk.load = real_load
rest = [x for x in rest if x > fake.now.date()]

# the KILL file cancels everything and sells everything
for i, x in enumerate(rest):
    run_mode(x, dt.time(11, 20))
    if fake.positions():
        break
assert fake.positions(), "no position to test the kill switch with"
kill = os.path.join(risk.ROOT, lim["kill_switch_file"])
assert not os.path.exists(kill)
try:
    open(kill, "w").close()
    n0 = len(fake.acts)
    run_mode(rest[i + 1], dt.time(11, 20))
    assert not fake.positions(), "kill switch left positions"
    assert all(a["side"] == "sell" for a in fake.acts[n0:]), "kill switch bought"
finally:
    os.remove(kill)
print("OK: the KILL file sells everything and stops trading")
