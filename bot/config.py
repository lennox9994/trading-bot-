import os

# Money each bot starts with ($100,000 together = the whole Alpaca paper
# account). dip_idx uses up to 2x its money (broker margin), dip_3x 1x.
START_CAPITAL = {"dip_idx": 50_000, "dip_3x": 50_000}

# Trades before this date are ignored when working out each sleeve's value.
# Set it to the day you start the bot (YYYY-MM-DD).
START_DATE = os.environ.get("BOT_START_DATE") or "2026-12-09"

MONTHLY_GOAL = 5_000          # what you want the whole $50k to make per month

# Bots that may open new trades (remove one to pause it; its open trades are
# still managed and sold by the normal exit rules).
ENABLED = {"dip_idx", "dip_3x"}

# Symbols of retired bots (3x trend bot, swing bot). Any position in them is
# sold by the afternoon run.
RETIRED = ["SGOV", "IWM", "DIA"]

# Kill line per bot: if a bot falls this far below its own peak, it sells
# everything and opens no new trades. Worst drops in the hard backtest
# 2016-2026: see docs/WISSEN.md.
KILL_DRAWDOWN = {"dip_idx": 0.40, "dip_3x": 0.60}

# To switch a killed bot back on, set e.g. BOT_RESUME_DIP_3X=2027-03-01:
# its peak is then measured from that date only.
def resume_date(sleeve):
    return os.environ.get(f"BOT_RESUME_{sleeve.upper()}") or START_DATE
