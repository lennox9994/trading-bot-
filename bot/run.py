"""The two bots' live runs on the Alpaca paper account.

    python bot/run.py orb-open        # ~9:05 New York: waits for 9:35, places the day trade
    python bot/run.py afternoon       # ~15:20 New York: waits until 10 min before the
                                      # close, closes the day trade, runs the swing bot
    add --dry-run to only print what it would do (no waiting, no orders)

GitHub starts both jobs at two UTC times (summer / winter time); the copy that
is outside the time window just exits.
"""
import sys, time, math, datetime as dt, traceback
from zoneinfo import ZoneInfo
import pandas as pd
from alpaca import Alpaca
from config import RETIRED, START_DATE, ENABLED
from history import sleeve_equity, kill_status
from notify import telegram
from sleeves import sleeve_books, open_trades
from strategies import (SLEEVES, ORB_SYMBOL, SWING_SYMBOLS, STOP_ATR, orb_plan,
                        swing_indicators, swing_entry, swing_exit, swing_stop, size)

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


def bot_state(api, name, books, today):
    px = load_prices(api, today)
    eq = sleeve_equity(api, px)[name]
    state, dd, lim = kill_status(name, eq, books[name]["value"])
    log(f"[{name}] ${books[name]['value']:,.0f} | from peak {dd:+.1%} (kill line -{lim:.0%}) {state}", summary=True)
    if state == "WATCH":
        log(f"[{name}] warning: more than half way to its kill line.", summary=True)
    if state == "OUT":
        log(f"[{name}] KILL LINE CROSSED: no new trades. To switch it back on, set "
            f"BOT_RESUME_{name.upper()}=<date>.", summary=True)
    return state


def flatten(api, symbols, why):
    """Cancel open orders and close positions in these symbols."""
    held = {p["symbol"]: p for p in api.positions()}
    for o in api.open_orders(symbols):
        log(f"  cancel open order {o['symbol']} {o['side']} {o.get('type')}")
        if not DRY:
            api.cancel_order(o["id"])
    for s in symbols:
        if s in held:
            log(f"  CLOSE {s} {float(held[s]['qty']):+g} shares ({why})", summary=True)
            if not DRY:
                if api.open_orders([s]):
                    _sleep(2)                   # let the cancels go through
                o = wait_filled(api, api.close_position(s)["id"])
                log(f"     -> {o['status']} {o.get('filled_qty')} @ {o.get('filled_avg_price')}")


# ------------------------------------------------------------------ ORB
def orb_open(api):
    now = _now()
    today = now.date()
    sess = session(api, today)
    if not sess:
        log("Market closed today."); return
    if "orb" not in ENABLED:
        held = {p["symbol"] for p in api.positions()}
        if ORB_SYMBOL in held:
            flatten(api, [ORB_SYMBOL], "day-trading bot paused")
        log("Day-trading bot is paused (config.ENABLED). No trade."); return
    open_t = sess[0]
    if not DRY and not (open_t - dt.timedelta(minutes=45) <= now <= open_t + dt.timedelta(minutes=20)):
        log(f"Outside the ORB window ({now:%H:%M}); the other scheduled copy handles today."); return
    wait_until(open_t + dt.timedelta(minutes=5, seconds=5))
    if not DRY and _now() > open_t + dt.timedelta(minutes=20):
        log("Too late for today's opening-range trade (GitHub started the job late). Skipping.", summary=True)
        return
    if any(a.get("symbol") == ORB_SYMBOL and a.get("activity_type") == "FILL"
           for a in api.activities(after=today.isoformat())
           if (a.get("transaction_time") or "")[:10] == today.isoformat()):
        log("Today's day trade was already placed by another run. Nothing to do."); return
    flatten(api, [ORB_SYMBOL], "left over from an earlier day")
    books = sleeve_books(api)
    if bot_state(api, "orb", books, today) == "OUT":
        return
    # first 5-minute bar (9:30-9:35)
    bar = None
    for _ in range(12):
        start = open_t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        bars = api.bars([ORB_SYMBOL], "5Min", start).get(ORB_SYMBOL, [])
        if DRY and not bars:            # dry run outside market hours: use the last session
            bars = api.bars([ORB_SYMBOL], "5Min", (today - dt.timedelta(days=6)).isoformat()).get(ORB_SYMBOL, [])
            bars = [b for b in bars if b["t"].endswith(("13:30:00Z", "14:30:00Z"))][-1:]
        if bars:
            bar = bars[0]; break
        _sleep(5)
    if not bar:
        log("No 9:30 bar from the data feed. Skipping today.", summary=True); return
    price = api.last_price(ORB_SYMBOL)
    plan = orb_plan(bar, price, books["orb"]["value"])
    first = "up" if bar["c"] > bar["o"] else "down" if bar["c"] < bar["o"] else "flat"
    log(f"[orb] first 5 min {ORB_SYMBOL}: open {bar['o']:.2f} high {bar['h']:.2f} low {bar['l']:.2f} close {bar['c']:.2f} ({first}); now {price}")
    if not plan:
        log("[orb] no trade today (flat first bar, too small a stop, or price already through the stop).", summary=True)
        return
    bp = float(api.account().get("daytrading_buying_power") or api.account()["buying_power"])
    qty = min(plan["qty"], math.floor(bp * 0.9 / price))
    side = "buy" if plan["side"] == 1 else "sell"
    log(f"[orb] {'LONG' if side == 'buy' else 'SHORT'} {qty} {ORB_SYMBOL} (~${qty * price:,.0f}, "
        f"{qty * price / books['orb']['value']:.1f}x) stop {plan['stop']} target {plan['target']} "
        f"(risk {plan['risk']:.2%} of price)", summary=True)
    if DRY or qty < 1:
        return
    o = api.submit(symbol=ORB_SYMBOL, qty=str(qty), side=side, type="market", time_in_force="day",
                   order_class="bracket", take_profit={"limit_price": f"{plan['target']:.2f}"},
                   stop_loss={"stop_price": f"{plan['stop']:.2f}"})
    o = wait_filled(api, o["id"])
    log(f"     -> {o['status']} {o.get('filled_qty')} @ {o.get('filled_avg_price')}", summary=True)


# ------------------------------------------------------------------ afternoon
def afternoon(api):
    now = _now()
    today = now.date()
    sess = session(api, today)
    if not sess:
        log("Market closed today."); return
    close_t = sess[1]
    if not DRY and not (close_t - dt.timedelta(minutes=60) <= now <= close_t - dt.timedelta(minutes=3)):
        log(f"Outside the afternoon window ({now:%H:%M}); the other scheduled copy handles today."); return
    wait_until(close_t - dt.timedelta(minutes=10))

    log("[orb] end of day: closing the day trade")
    flatten(api, [ORB_SYMBOL], "end of day")
    held = {p["symbol"] for p in api.positions()}
    if set(RETIRED) & held:
        flatten(api, sorted(set(RETIRED) & held), "old 3x trend bot retired")

    books = sleeve_books(api)
    state = bot_state(api, "swing", books, today)
    book = books["swing"]
    px = load_prices(api, today)
    trades = open_trades(api.activities(after=START_DATE), SWING_SYMBOLS)
    gross = sum(abs(p["value"]) for p in book["positions"].values())
    for s in SWING_SYMBOLS:
        price = api.last_price(s)
        series = pd.concat([px[s].dropna(), pd.Series([price], index=[pd.Timestamp(today)])])
        ind = swing_indicators(series)
        row = ind.iloc[-1]
        pos = book["positions"].get(s)
        info = (f"{s} {price:.2f} | RSI(2) {row.rsi:5.1f} | 200-Tage {row.sma200:.2f} "
                f"({'darüber' if row.close > row.sma200 else 'darunter'}) | 5-Tage {row.sma5:.2f}")
        if pos and s in trades:
            t = trades[s]
            d0 = pd.Timestamp(t["date"])
            move0 = ind["move"][ind.index <= d0].iloc[-1]
            stop = swing_stop(t["price"], t["side"], move0)
            why = "Kill-Linie" if state == "OUT" else swing_exit(row, t["side"], stop, (pd.Timestamp(today) - d0).days)
            log(f"[swing] {info} | {'long' if t['side'] == 1 else 'short'} seit {t['date']} @ {t['price']:.2f}, stop {stop:.2f}"
                + (f" -> EXIT ({why})" if why else " -> halten"))
            if why:
                flatten(api, [s], why)
                gross -= abs(pos["value"])
            continue
        side = swing_entry(row) if state != "OUT" and "swing" in ENABLED else 0
        if not side:
            log(f"[swing] {info} -> kein Signal")
            continue
        usd = size(book["value"], STOP_ATR * row.move, gross)
        qty = math.floor(usd / price)
        log(f"[swing] {info} -> {'BUY' if side == 1 else 'SHORT'} {qty} {s} (~${qty * price:,.0f}, "
            f"stop {swing_stop(price, side, row.move):.2f})", summary=True)
        if DRY or qty < 1:
            continue
        o = api.submit(symbol=s, qty=str(qty), side="buy" if side == 1 else "sell",
                       type="market", time_in_force="day")
        o = wait_filled(api, o["id"])
        log(f"     -> {o['status']} {o.get('filled_qty')} @ {o.get('filled_avg_price')}")
        gross += qty * price


def main():
    global DRY
    DRY = "--dry-run" in sys.argv
    modes = {"orb-open": orb_open, "afternoon": afternoon}
    mode = next((a for a in sys.argv[1:] if a in modes), None)
    if not mode:
        raise SystemExit("usage: run.py orb-open|afternoon [--dry-run]")
    api = Alpaca()
    modes[mode](api)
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
