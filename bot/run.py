"""Live run of the dip-buying bots on the Alpaca paper account.

    python bot/run.py afternoon            # waits until 10 min before the close, then trades
    python bot/run.py afternoon --dry-run  # only print what it would do (no waiting, no orders)

GitHub starts the job several times in the early afternoon (it is often late);
the first copy waits until 15:50 New York and trades; later copies find
nothing left to do, because the rules are checked against the live account.
"""
import sys, time, datetime as dt, traceback
from zoneinfo import ZoneInfo
import pandas as pd
from alpaca import Alpaca
import risk
from config import RETIRED, START_DATE, ENABLED
from history import sleeve_equity, kill_status
from notify import telegram
from sleeves import sleeve_books, open_trades
from strategies import SLEEVES, DIP_BOTS, dip_signal, dip_exit, dip_shares

NY = ZoneInfo("America/New_York")
SUMMARY = []          # lines for the Telegram message
DRY = False
_now = lambda: dt.datetime.now(NY)         # replaced in tests
_sleep = time.sleep


def log(msg, summary=False):
    print(f"[{_now():%Y-%m-%d %H:%M:%S} NY] {msg}", flush=True)
    if summary:
        SUMMARY.append(msg)


def wait_until(t):
    while not DRY and _now() < t:
        _sleep(min(30, max(1, (t - _now()).total_seconds())))


def wait_filled(api, oid, timeout=60):
    t0 = time.time()
    while time.time() - t0 < timeout:
        o = api.order(oid)
        if o["status"] in ("filled", "canceled", "rejected", "expired"):
            return o
        _sleep(2)
    return api.order(oid)


def session(api, day):
    """(open, close) datetimes in New York for a trading day, or None."""
    cal = api.calendar(day.isoformat(), day.isoformat())
    if not cal or cal[0]["date"] != day.isoformat():
        return None
    mk = lambda hhmm: dt.datetime.combine(day, dt.time.fromisoformat(hhmm), NY)
    return mk(cal[0]["open"]), mk(cal[0]["close"])


def load_prices(api, today, adjustment="split"):
    """Daily closes of completed days (before `today`) for all traded symbols."""
    syms = sorted({s for c in SLEEVES.values() for s in c["tradeable"]})
    raw = api.daily_closes(syms, (today - dt.timedelta(days=500)).isoformat(), adjustment)
    px = pd.DataFrame({s: pd.Series(dict(v)) for s, v in raw.items() if v}).sort_index()
    px.index = pd.to_datetime(px.index)
    return px[px.index.date < today].ffill()


def close(api, sym, why):
    held = {p["symbol"]: p for p in api.positions()}
    if sym not in held:
        return
    log(f"  SELL all {sym} ({float(held[sym]['qty']):g} shares): {why}", summary=True)
    if DRY:
        return
    for o in api.open_orders([sym]):
        api.cancel_order(o["id"])
    o = wait_filled(api, api.close_position(sym)["id"])
    log(f"     -> {o['status']} {o.get('filled_qty')} @ {o.get('filled_avg_price')}")


def flatten(api, why):
    """Cancel every open order and sell every position (kill switch, account limit)."""
    if not DRY:
        for o in api.open_orders():
            api.cancel_order(o["id"])
    for p in api.positions():
        close(api, p["symbol"], why)


def afternoon(api):
    now = _now()
    today = now.date()
    sess = session(api, today)
    if not sess:
        log("Market closed today."); return
    close_t = sess[1]
    if not DRY and not (close_t - dt.timedelta(hours=5) <= now <= close_t - dt.timedelta(minutes=3)):
        log(f"Outside the trading window ({now:%H:%M}); nothing to do."); return
    wait_until(close_t - dt.timedelta(minutes=10))

    limits = risk.load()
    if risk.killed(limits):
        log(f"KILL SWITCH: the file {limits['kill_switch_file']} exists. Cancelling all orders and selling "
            f"everything; no new trades until the operator deletes it.", summary=True)
        flatten(api, "kill switch")
        return

    held = {p["symbol"] for p in api.positions()}
    for s in sorted(set(RETIRED) & held):
        close(api, s, "retired bot")

    px = load_prices(api, today)
    acts = api.activities(after=START_DATE)
    books = sleeve_books(api)
    equity = sleeve_equity(api, px, acts)
    value_now = sum(b["value"] for b in books.values())
    both = pd.concat(list(equity.values()), axis=1).sum(axis=1) if equity else pd.Series(dtype=float)
    acct = api.account()
    halt_all, no_buys, halt_why = risk.account_halts(
        limits, value_now, max([value_now] + list(both.values)), float(acct.get("equity") or 0),
        float(acct.get("last_equity") or 0), (today - px.index[-1].date()).days)
    if halt_all:
        log(f"RISK LIMIT: {halt_why}. Selling everything, no new trades.", summary=True)
        flatten(api, "risk limit")
        return
    if no_buys:
        log(f"RISK LIMIT: {halt_why}. No new buys today; exits still run.", summary=True)
    for name, cfg in DIP_BOTS.items():
        book = books[name]
        state, dd, lim = kill_status(name, equity[name], book["value"])
        log(f"[{name}] ${book['value']:,.0f} | from peak {dd:+.1%} (kill line -{lim:.0%}) {state}", summary=True)
        if state == "OUT":
            log(f"[{name}] KILL LINE CROSSED: selling everything, no new trades. To switch it back on, "
                f"set BOT_RESUME_{name.upper()}=<date>.", summary=True)
        trades = open_trades(acts, cfg["symbols"])
        traded_today = {a["symbol"] for a in acts if a.get("activity_type") == "FILL"
                        and (a.get("transaction_time") or "")[:10] == today.isoformat()}
        positions = api.positions()
        avg_entry = {p["symbol"]: float(p.get("avg_entry_price") or 0) for p in positions}
        in_account = {p["symbol"] for p in positions if abs(float(p["qty"])) > 1e-9}
        value = book["value"]
        for s in cfg["symbols"]:
            price = api.last_price(s)
            closes = pd.concat([px[s].dropna(), pd.Series([price], index=[pd.Timestamp(today)])])
            if s in in_account:                             # what Alpaca actually holds
                t = trades.get(s)
                if not t:                                   # bought before START_DATE by an older bot
                    close(api, s, "position from before this bot started")
                    continue
                if t["date"] == today.isoformat():
                    log(f"[{name}] {s} heute gekauft -> halten (frühestens morgen verkaufen)")
                    continue
                entry = avg_entry.get(s) or t["price"]          # Alpaca's figure follows splits
                days_held = int(((px.index > pd.Timestamp(t["date"])) & (px.index < pd.Timestamp(today))).sum()) + 1
                why = "Kill-Linie" if state == "OUT" else dip_exit(price, entry, days_held, cfg["stop"], cfg["max_days"])
                log(f"[{name}] {s} {price:.2f} | gekauft {t['date']} @ {entry:.2f}, Tag {days_held}"
                    + (f" -> VERKAUFEN ({why})" if why else " -> halten"))
                if why:
                    close(api, s, why)
                continue
            if s in traded_today:
                log(f"[{name}] {s} heute schon verkauft -> heute kein neuer Kauf")
                continue
            sig = dip_signal(closes, cfg["rule"])
            if sig and no_buys:
                log(f"[{name}] {s} {price:.2f} -> Signal, aber Käufe gestoppt ({halt_why})", summary=True)
                continue
            if not sig or state == "OUT" or name not in ENABLED:
                log(f"[{name}] {s} {price:.2f} -> {'Signal, aber Bot pausiert' if sig else 'kein Signal'}")
                continue
            qty = dip_shares(value, cfg, price)
            bp = float(api.account().get("buying_power", 0))
            qty = min(qty, int(bp * 0.98 // price))
            gross = sum(abs(float(p.get("market_value") or 0)) for p in api.positions())
            veto = risk.pre_trade(limits, s, qty, price, float(api.account().get("equity") or 0), gross)
            if veto and qty >= 1:
                log(f"[{name}] {s} {price:.2f} -> KAUF ABGELEHNT (Risiko-Grenze): {veto}", summary=True)
                continue
            log(f"[{name}] {s} {price:.2f} -> KAUFEN {qty} (~${qty * price:,.0f})", summary=True)
            if DRY or qty < 1:
                continue
            o = wait_filled(api, api.submit(symbol=s, qty=str(qty), side="buy", type="market", time_in_force="day")["id"])
            log(f"     -> {o['status']} {o.get('filled_qty')} @ {o.get('filled_avg_price')}")


def main():
    global DRY
    DRY = "--dry-run" in sys.argv
    if "afternoon" not in sys.argv:
        raise SystemExit("usage: run.py afternoon [--dry-run]")
    api = Alpaca()
    afternoon(api)
    acct = api.account()
    log(f"Account equity ${float(acct['equity']):,.2f} (paper). Done{' (dry run)' if DRY else ''}.")


if __name__ == "__main__":
    try:
        main()
        if SUMMARY:
            telegram("Trading bot " + _now().date().isoformat() + "\n" + "\n".join(SUMMARY))
    except Exception:
        telegram("Trading bot FAILED:\n" + traceback.format_exc()[-1500:])
        raise
