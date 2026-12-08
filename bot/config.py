import os

# Money each bot starts with ($50,000 together; the Alpaca paper account has
# $100,000). Each trade risks 2% of the bot's own (growing or shrinking) money
# and may be up to 4x that money in size, using the broker's margin.
START_CAPITAL = {"orb": 25_000, "swing": 25_000}

# Trades before this date are ignored when working out each sleeve's value.
# Set it to the day you start the bot (YYYY-MM-DD).
START_DATE = os.environ.get("BOT_START_DATE") or "2026-12-08"

MONTHLY_GOAL = 5_000          # what you want the whole $50k to make per month

# Bots that may open new trades. The day-trading bot (orb) was paused on
# 2026-12-08 at the owner's request (only ~25% of its trades win). To switch it
# back on, add "orb" here.
ENABLED = {"swing"}

# Symbols of the old 3x trend bot (retired 2026-12-08). Any position in them
# is sold by the afternoon run.
RETIRED = ["SGOV", "TQQQ", "UPRO"]

# Kill line per bot: if a bot falls this far below its own peak, it closes its
# trades and stops opening new ones. Worst drops in the backtests: ORB about
# -40% (at very low costs), swing about -50%.
KILL_DRAWDOWN = {"orb": 0.50, "swing": 0.60}

# To switch a killed bot back on, set e.g. BOT_RESUME_SWING=2027-03-01:
# its peak is then measured from that date only.
def resume_date(sleeve):
    return os.environ.get(f"BOT_RESUME_{sleeve.upper()}") or START_DATE
