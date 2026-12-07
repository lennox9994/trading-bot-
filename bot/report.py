"""Show how each bot is doing vs. the $5,000/month goal.

    python bot/report.py [--telegram]
"""
import sys, datetime as dt
from alpaca import Alpaca
from config import START_CAPITAL, START_DATE, MONTHLY_GOAL
from sleeves import sleeve_books
from history import sleeve_equity, kill_status
from notify import telegram
from strategies import SLEEVES
import run as runmod


def main():
    api = Alpaca()
    books = sleeve_books(api)
    start = dt.date.fromisoformat(START_DATE)
    months = max((dt.date.today() - start).days / 30.44, 1.0)   # no monthly pace before one month
    total_start = sum(START_CAPITAL.values())
    total = sum(b["value"] for b in books.values())
    today = dt.date.fromisoformat(api.clock()["timestamp"][:10]) + dt.timedelta(days=1)
    eq = sleeve_equity(api, runmod.load_prices(api, today))
    print(f"Paper trading since {START_DATE}\n")
    print(f"{'bot':<20}{'start':>9}{'now':>10}{'profit':>10}{'return':>8}{'/month':>9}{'from peak':>11}{'kill':>7}  state  holdings")
    lines = []
    for n, b in books.items():
        pnl = b["value"] - START_CAPITAL[n]
        state, dd, lim = kill_status(n, eq[n], b["value"])
        hold = ", ".join(f"{s} {p['qty']:+g}" for s, p in b["positions"].items()) or "cash"
        line = (f"{SLEEVES[n]['label']:<20}{START_CAPITAL[n]:>9,.0f}{b['value']:>10,.0f}{pnl:>+10,.0f}"
                f"{pnl / START_CAPITAL[n]:>8.1%}{pnl / months:>+9,.0f}{dd:>11.1%}{-lim:>7.0%}  {state:<5}  {hold}")
        print(line); lines.append(line)
    pnl = total - total_start
    print(f"{'TOTAL':<20}{total_start:>9,.0f}{total:>10,.0f}{pnl:>+10,.0f}{pnl / total_start:>8.1%}{pnl / months:>+9,.0f}")
    print(f"\nGoal: ${MONTHLY_GOAL:,.0f}/month. Running pace: ${pnl / months:,.0f}/month "
          f"({pnl / months / MONTHLY_GOAL:.0%} of goal).")
    if "--telegram" in sys.argv:
        telegram(f"Bot report: total ${total:,.0f} ({pnl:+,.0f}), pace ${pnl / months:,.0f}/month\n" + "\n".join(lines))
    if months < 3:
        print("Note: less than 3 months of data. Short-run results are mostly luck either way.")


if __name__ == "__main__":
    main()
