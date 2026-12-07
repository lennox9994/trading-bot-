"""Offline test: runs the real bot code against a fake in-memory Alpaca account
that uses real historical prices. Checks the bot trades both sleeves, keeps the
$50k cap, books each sleeve correctly, and doesn't churn on the next day.

    python tests/test_bot.py
"""
import sys, os, datetime as dt, itertools
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "bot"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pandas as pd
import run, sleeves, report, history, config
from backtest import yahoo
from strategies import SLEEVES


class FakeAlpaca:
    def __init__(self, px, day):
        self.px, self.day, self.cash = px, day, 100_000.0
        self.pos, self.acts, self.ids = {}, [], itertools.count()

    def price(self, s): return float(self.px[s][self.px.index.date <= self.day].iloc[-1])
    def clock(self): return {"is_open": True, "timestamp": f"{self.day}T15:15:00-05:00"}
    def calendar(self, a, b):
        return [{"date": str(d.date())} for d in self.px.index if a <= str(d.date()) <= b]
    def daily_closes(self, syms, start, adjustment="all"):
        return {s: [(str(d.date()), v) for d, v in self.px[s].dropna().items() if str(d.date()) >= start] for s in syms}
    def positions(self):
        return [{"symbol": s, "qty": str(q), "market_value": str(q * self.price(s)),
                 "current_price": str(self.price(s))} for s, q in self.pos.items() if abs(q) > 1e-9]
    def activities(self, after): return [a for a in self.acts if a["transaction_time"][:10] >= after]
    def asset(self, s): return {"fractionable": s != "DBC"}
    def bars(self, syms, timeframe, start, end=None, adjustment="split"):
        if timeframe != "1Day":
            return {s: [] for s in syms}
        out = {}
        for s in syms:
            ser = self.px[s].dropna()
            ser = ser[(ser.index >= pd.Timestamp(start[:10])) & (ser.index.date <= self.day)]
            out[s] = [{"t": f"{d.date()}T05:00:00Z", "o": v, "h": v * 1.01, "l": v * 0.99, "c": v, "v": 0} for d, v in ser.items()]
        return out
    def account(self): return {"equity": str(self.cash + sum(q * self.price(s) for s, q in self.pos.items()))}
    def order(self, oid): return self.last
    def _fill(self, sym, side, qty):
        p = self.price(sym)
        self.pos[sym] = self.pos.get(sym, 0) + (qty if side == "buy" else -qty)
        self.cash += -qty * p if side == "buy" else qty * p
        assert self.cash > -1e-6, "spent money the account doesn't have"
        self.acts.append({"activity_type": "FILL", "symbol": sym, "side": side, "qty": str(qty),
                          "price": str(p), "transaction_time": f"{self.day}T15:16:00Z"})
        self.last = {"id": str(next(self.ids)), "status": "filled", "filled_qty": qty, "filled_avg_price": p}
        return self.last
    def submit(self, symbol, side, notional=None, qty=None, **kw):
        q = float(notional) / self.price(symbol) if notional else float(qty)
        return self._fill(symbol, side, q)
    def close_position(self, sym): return self._fill(sym, "sell", self.pos[sym])


syms = sorted({s for c in SLEEVES.values() for s in c["tradeable"] + c["signal_symbols"]})
px = pd.concat([yahoo(s) for s in syms], axis=1, sort=True).ffill()
px.index = pd.to_datetime(px.index)
days = [d.date() for d in px.index if d >= pd.Timestamp("2025-03-03")][:60]

sleeves.START_DATE = history.START_DATE = config.START_DATE = "2025-03-03"
fake = FakeAlpaca(px, days[0])
run.Alpaca = sleeves_api = lambda: fake
n_trades = []
for d in days:
    fake.day = d
    before = len(fake.acts)
    run.main()
    n_trades.append(len(fake.acts) - before)
    books = sleeves.sleeve_books(fake)
    invested = sum(p["value"] for b in books.values() for p in b["positions"].values())
    total = sum(b["value"] for b in books.values())
    assert invested <= total * 1.001, "invested more than the $50k budget (+profits)"
    for b in books.values():
        assert b["cash"] > -1, f"sleeve overspent: {b['cash']}"

acct_pnl = float(fake.account()["equity"]) - 100_000
sleeve_pnl = sum(b["value"] for b in books.values()) - 50_000
assert abs(acct_pnl - sleeve_pnl) < 0.01, (acct_pnl, sleeve_pnl)
assert n_trades[0] > 0 and sum(1 for t in n_trades if t > 0) < len(days) / 2, n_trades
print(f"\nOK: {len(days)} days, {sum(n_trades)} fills, sleeve P&L ${sleeve_pnl:,.2f} == account P&L ${acct_pnl:,.2f}")
print("trading days with fills:", [str(d) for d, t in zip(days, n_trades) if t])
report.Alpaca = lambda: fake
report.START_DATE = "2025-03-03"
report.main()

# --- kill line: a tight limit must move the aggressive sleeve fully to SGOV and keep it there
# kill_status math on a synthetic curve (kill line -55%): peak 100 -> 40 is -60%
s = pd.Series([100.0, 80.0, 60.0], index=pd.to_datetime(["2025-03-03", "2025-03-04", "2025-03-05"]))
assert history.kill_status("aggressive", s, 40.0)[0] == "OUT"
assert history.kill_status("aggressive", s, 70.0)[0] == "WATCH"
assert history.kill_status("aggressive", s, 95.0)[0] == "OK"
# run.py must liquidate to SGOV and stay there while the sleeve is OUT
real_kill = run.kill_status
run.kill_status = lambda *a: ("OUT", -0.6, 0.55)
for d in [d.date() for d in px.index if d >= pd.Timestamp("2025-05-27")][:5]:
    fake.day = d
    run.main()
    held = {p["symbol"] for p in fake.positions()}
    assert not ({"TQQQ", "UPRO"} & held), f"killed sleeve still holds leveraged ETFs on {d}: {held}"
    assert "SGOV" in held
print("OK: kill line moved the aggressive sleeve to SGOV and kept it there")
run.kill_status = real_kill

# --- resume: setting BOT_RESUME_AGGRESSIVE re-enables trading
os.environ["BOT_RESUME_AGGRESSIVE"] = str(fake.day)
history.KILL_DRAWDOWN.update({"aggressive": 0.45})
state, dd, lim = history.kill_status("aggressive", history.sleeve_equity(fake, px)["aggressive"], sleeves.sleeve_books(fake)["aggressive"]["value"])
assert state == "OK", state
print("OK: resume date switches the sleeve back on")

# --- dashboard builds from the fake account
import dashboard
dashboard.Alpaca = lambda: fake
dashboard.START_DATE = "2025-03-03"
data = dashboard.collect(fake)
assert data["fills"] and data["curve"] and data["candles"]["TQQQ"], "dashboard data incomplete"
assert abs(data["value"] - sleeves.sleeve_books(fake)["aggressive"]["value"]) < 0.01
path = dashboard.render(data, os.path.join(os.path.dirname(__file__), "..", "site"))
print("OK: dashboard written to", path, "| fills:", len(data["fills"]), "| learn months:", len(data["learn"]))
