"""Run once per trading day (e.g. ~10:15 New York time).

    python bot/run.py            # trade on the paper account
    python bot/run.py --dry-run  # only print what it would do
"""
import sys, time, datetime as dt, traceback
import pandas as pd
from alpaca import Alpaca
from config import MIN_TRADE_PCT, MIN_TRADE_USD
from history import sleeve_equity, kill_status
from notify import telegram
from sleeves import sleeve_books
from strategies import SLEEVES

SUMMARY = []          # lines for the Telegram message


def log(msg, summary=False):
    print(f"[{dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M:%S}Z] {msg}", flush=True)
    if summary:
        SUMMARY.append(msg)


def is_first_trading_day_of_week(api, today):
    days = [d["date"] for d in api.calendar((today - dt.timedelta(days=10)).isoformat(), today.isoformat())]
    prev = [d for d in days if d < today.isoformat()]
    return not prev or dt.date.fromisoformat(prev[-1]).isocalendar()[1] != today.isocalendar()[1]


def load_prices(api, today, adjustment="all"):
    syms = sorted({s for c in SLEEVES.values() for s in c["tradeable"] + c["signal_symbols"]})
    raw = api.daily_closes(syms, (today - dt.timedelta(days=1900)).isoformat(), adjustment)
    px = pd.DataFrame({s: pd.Series(dict(v)) for s, v in raw.items() if v}).sort_index()
    px.index = pd.to_datetime(px.index)
    return px[px.index.date < today].ffill()          # completed days only


def wait_filled(api, oid, timeout=60):
    t0 = time.time()
    while time.time() - t0 < timeout:
        o = api.order(oid)
        if o["status"] in ("filled", "canceled", "rejected", "expired"):
            return o
        time.sleep(2)
    return api.order(oid)


def plan_orders(name, book, targets, prices):
    """Return [(symbol, side, dollars, sell_all)] needed to reach the targets."""
    val = book["value"]
    held = {s: p["value"] for s, p in book["positions"].items()}
    orders = []
    for s in sorted(set(held) | set(targets)):
        delta = targets.get(s, 0) * val - held.get(s, 0)
        if s in held and targets.get(s, 0) == 0:
            orders.append((s, "sell", held[s], True))
        elif abs(delta) >= max(MIN_TRADE_PCT * val, MIN_TRADE_USD):
            orders.append((s, "buy" if delta > 0 else "sell", abs(delta), False))
    return sorted(orders, key=lambda o: o[1] != "sell")   # sells first


def execute(api, orders, prices, cash, dry):
    """Sells first, then buys capped at the sleeve's own cash (never borrows
    from the other sleeve or from the rest of the paper account)."""
    for sym, side, usd, sell_all in orders:
        if side == "buy":
            usd = min(usd, cash * 0.995)          # 0.5% buffer for price moves
            if usd < MIN_TRADE_USD:
                log(f"  skip BUY {sym}: sleeve has only ${cash:,.2f} cash")
                continue
        log(f"  {side.upper():4} {sym:5} ${usd:>10,.2f}{'  (close position)' if sell_all else ''}")
        if dry:
            cash += usd if side == "sell" else -usd
            continue
        if sell_all:
            o = api.close_position(sym)
        else:
            frac = api.asset(sym).get("fractionable", False)
            if frac and side == "buy":
                o = api.submit(symbol=sym, notional=f"{usd:.2f}", side=side, type="market", time_in_force="day")
            else:
                qty = round(usd / prices[sym], 4) if frac else int(usd // prices[sym])
                if qty <= 0:
                    log("     skipped (less than one share)")
                    continue
                o = api.submit(symbol=sym, qty=str(qty), side=side, type="market", time_in_force="day")
        o = wait_filled(api, o["id"])
        log(f"     -> {o['status']} {o.get('filled_qty')} @ {o.get('filled_avg_price')}")
        SUMMARY.append(f"  {side} {sym} ${usd:,.0f} -> {o['status']}")
        if o.get("filled_qty") and o.get("filled_avg_price"):
            amt = float(o["filled_qty"]) * float(o["filled_avg_price"])
            cash += amt if side == "sell" else -amt


def main():
    dry = "--dry-run" in sys.argv
    force = "--force" in sys.argv          # rebalance every sleeve now, regardless of schedule
    api = Alpaca()
    clock = api.clock()
    if not clock["is_open"] and not dry:
        log("Market is closed today/right now. Nothing to do.")
        return
    today = dt.date.fromisoformat(clock["timestamp"][:10])
    px = load_prices(api, today)
    px_raw = load_prices(api, today, "split")
    log(f"Prices loaded up to {px.index[-1].date()} for {px.shape[1]} symbols")
    books = sleeve_books(api)
    equity = sleeve_equity(api, px_raw)
    last = px.iloc[-1].to_dict()
    weekly_day = is_first_trading_day_of_week(api, today)

    for name, cfg in SLEEVES.items():
        book = books[name]
        state, dd, lim = kill_status(name, equity[name], book["value"])
        targets = cfg["fn"](px)
        log(f"[{name}] ${book['value']:,.0f} | from peak {dd:+.1%} (kill line -{lim:.0%}) {state}", summary=True)
        if state == "OUT":
            cash_sym = cfg["tradeable"][-1]
            targets = {cash_sym: 1.0}
            log(f"[{name}] KILL LINE CROSSED: moving the whole sleeve to {cash_sym} and keeping it there. "
                f"To switch it back on, set BOT_RESUME_{name.upper()}=<date>.", summary=True)
        elif state == "WATCH":
            log(f"[{name}] warning: more than half way to its kill line.", summary=True)
        log(f"[{name}] targets: " + ", ".join(f"{s} {w:.0%}" for s, w in targets.items()))
        first_run = not book["positions"]
        if cfg["rebalance"] == "weekly" and not (weekly_day or first_run or force or state == "OUT"):
            log(f"[{name}] weekly sleeve: not rebalance day, holding.")
            continue
        orders = plan_orders(name, book, targets, last)
        if not orders:
            log(f"[{name}] already on target.")
        execute(api, orders, last, book["cash"], dry)

    acct = api.account()
    log(f"Account equity ${float(acct['equity']):,.2f} (paper). Done{' (dry run)' if dry else ''}.")


if __name__ == "__main__":
    try:
        main()
        if SUMMARY:
            telegram("Trading bot " + dt.date.today().isoformat() + "\n" + "\n".join(SUMMARY))
    except Exception:
        telegram("Trading bot FAILED:\n" + traceback.format_exc()[-1500:])
        raise
