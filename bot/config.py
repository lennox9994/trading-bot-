import os

# Money each sleeve starts with. Together this is the $50,000 cap: the bot
# never puts more than a sleeve's own (growing or shrinking) value to work,
# even though an Alpaca paper account starts with $100,000.
START_CAPITAL = {"medium": 25_000, "aggressive": 25_000}

# Trades before this date are ignored when working out each sleeve's value.
# Set it to the day you start the bot (YYYY-MM-DD).
START_DATE = os.environ.get("BOT_START_DATE") or "2026-12-07"

MONTHLY_GOAL = 5_000          # what you want the whole $50k to make per month
MIN_TRADE_PCT = 0.02          # skip adjustments smaller than 2% of the sleeve
MIN_TRADE_USD = 50

# Kill line per sleeve: if a sleeve falls this far below its own peak, the bot
# sells it to T-bills and keeps it there. About 1.25-1.6x the worst drop it had
# in the 2011-2026 backtest (medium -27%, aggressive -36%), so it only fires
# when the strategy behaves worse than it ever did historically.
KILL_DRAWDOWN = {"medium": 0.35, "aggressive": 0.45}

# To switch a killed sleeve back on, set e.g. BOT_RESUME_AGGRESSIVE=2027-03-01:
# its peak is then measured from that date only.
def resume_date(sleeve):
    return os.environ.get(f"BOT_RESUME_{sleeve.upper()}") or START_DATE
