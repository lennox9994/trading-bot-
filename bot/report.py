"""Show how each sleeve is doing vs. the $5,000/month goal.

    python bot/report.py
"""
import sys, datetime as dt
from alpaca import Alpaca
from config import START_CAPITAL, START_DATE, MONTHLY_GOAL
from sleeves import sleeve_books
from history import sleeve_equity, kill_status, paper_vs_backtest
from notify import telegram
import run as runmod


def main():
    api = Alpaca()
    books = sleeve_books(api)
    start = dt.date.fromisoformat(START_DATE)
    months = max((dt.date.today() - start).days / 30.44, 1.0)   # no monthly pace before one month
    total_start = sum(START_CAPITAL.values())
    total = sum(b["value"] for b in books.values())
    print(f"Paper trading since {START_DATE} ({months:.1f} months)\n")
    print(f"{'sleeve':<12}{'start':>11}{'now':>12}{'profit':>11}{'return':>9}{'per month':>11}  holdings")
    for n, b in books.items():
        pnl = b["value"] - START_CAPITAL[n]
        hold = ", ".join(f"{s} ${p['value']:,.0f}" for s, p in b["positions"].items()) or "cash"
        print(f"{n:<12}{START_CAPITAL[n]:>11,.0f}{b['value']:>12,.0f}{pnl:>+11,.0f}"
              f"{pnl / START_CAPITAL[n]:>9.1%}{pnl / months:>+11,.0f}  {hold}")
    pnl = total - total_start
    print(f"{'TOTAL':<12}{total_start:>11,.0f}{total:>12,.0f}{pnl:>+11,.0f}{pnl / total_start:>9.1%}{pnl / months:>+11,.0f}")
    print(f"\nGoal: ${MONTHLY_GOAL:,.0f}/month. Running pace: ${pnl / months:,.0f}/month "
          f"({pnl / months / MONTHLY_GOAL:.0%} of goal).")
    # kill lines + paper vs. backtest
    today = dt.date.fromisoformat(api.clock()["timestamp"][:10]) + dt.timedelta(days=1)
    px, px_raw = runmod.load_prices(api, today), runmod.load_prices(api, today, "split")
    eq = sleeve_equity(api, px_raw)
    print(f"\n{'sleeve':<12}{'from peak':>10}{'kill line':>11}  state   paper vs. same rules in backtest")
    lines = []
    cmp = paper_vs_backtest(px, eq)
    for n, b in books.items():
        state, dd, lim = kill_status(n, eq[n], b["value"])
        paper, bt = cmp.get(n, (b["value"], b["value"]))
        line = f"{n:<12}{dd:>10.1%}{-lim:>11.0%}  {state:<6}  paper ${paper:,.0f} vs backtest ${bt:,.0f} ({paper - bt:+,.0f})"
        print(line); lines.append(line)
    print("(A big gap between paper and backtest means fills, data or timing differ from the test.)")
    if "--telegram" in sys.argv:
        telegram(f"Bot report: total ${total:,.0f} ({pnl:+,.0f}), pace ${pnl / months:,.0f}/month\n" + "\n".join(lines))
    if months < 3:
        print("Note: less than 3 months of data. Short-run results are mostly luck either way.")


if __name__ == "__main__":
    main()
