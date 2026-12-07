"""The two bots and their rules. Shared by the live code (run.py) and the
backtests (research/), so both always use the same rules.

ORB  (day trading, QQQ, long + short)  - Zarattini, Barbon & Aziz (2024):
  first 5-minute bar of the day up -> buy at 9:35 New York, down -> sell short.
  Stop at the other end of that first bar, target 10x the risk, otherwise out
  at 15:55. Nothing is held overnight.
SWING (RSI(2) mean reversion, SPY/IWM/DIA, long + short) - Connors:
  above the 200-day line and RSI(2) < 10 -> buy; below it and RSI(2) > 90 ->
  sell short. Out when the price crosses the 5-day line, at the stop
  (3x the average daily move from the entry) or after 20 days.
Both size every trade so that hitting the stop costs RISK (2%) of the bot's
money, with the position capped at MAX_LEV (4x) the bot's money.
"""
import math
import pandas as pd

RISK = 0.02
MAX_LEV = 4.0

ORB_SYMBOL = "QQQ"
ORB_TARGET_R = 10.0

SWING_SYMBOLS = ["SPY", "IWM", "DIA"]
RSI_LOW, RSI_HIGH = 10, 90
STOP_ATR = 3.0            # stop distance in average daily moves
MAX_HOLD_DAYS = 20        # calendar days

SLEEVES = {
    "orb":   {"label": "Day-Trading (ORB)", "tradeable": [ORB_SYMBOL]},
    "swing": {"label": "Swing (RSI 2)",     "tradeable": SWING_SYMBOLS},
}


def size(equity, risk_frac, gross_used=0.0):
    """Dollar size so that a stop risk_frac away costs RISK of equity, max MAX_LEV x equity."""
    if risk_frac <= 0:
        return 0.0
    return max(0.0, min(RISK * equity / risk_frac, MAX_LEV * equity - gross_used))


# ---------------------------------------------------------------- ORB
def orb_plan(first_bar, entry, equity, gross_used=0.0):
    """first_bar: dict o,h,l,c of 9:30-9:35. entry: price we can get now.
    Returns None (no trade) or {side, qty, stop, target, risk}."""
    if first_bar["c"] == first_bar["o"]:
        return None                                    # doji: no direction
    side = 1 if first_bar["c"] > first_bar["o"] else -1
    stop = first_bar["l"] if side == 1 else first_bar["h"]
    risk = side * (entry - stop) / entry
    if risk <= 0.0005:                                 # price already at/through the stop
        return None
    qty = math.floor(size(equity, risk, gross_used) / entry)
    if qty < 1:
        return None
    return {"side": side, "qty": qty, "stop": round(stop, 2),
            "target": round(entry * (1 + side * ORB_TARGET_R * risk), 2), "risk": risk}


# ---------------------------------------------------------------- swing
def rsi2(close):
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / 2, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / 2, adjust=False).mean()
    return 100 - 100 / (1 + up / dn)


def swing_indicators(close):
    """close: daily closes of one symbol (last value may be today's live price)."""
    return pd.DataFrame({"close": close, "rsi": rsi2(close),
                         "sma200": close.rolling(200).mean(), "sma5": close.rolling(5).mean(),
                         "move": close.pct_change().abs().rolling(20).mean()})


def swing_entry(row):
    """+1 buy, -1 short, 0 nothing, for one row of swing_indicators."""
    if pd.isna(row.sma200) or pd.isna(row.rsi):
        return 0
    up = row.close > row.sma200
    if up and row.rsi < RSI_LOW:
        return 1
    if not up and row.rsi > RSI_HIGH:
        return -1
    return 0


def swing_exit(row, side, stop, days_held):
    """Reason to close an open swing trade, or None."""
    if (side == 1 and row.close <= stop) or (side == -1 and row.close >= stop):
        return "Stop"
    if (side == 1 and row.close > row.sma5) or (side == -1 and row.close < row.sma5):
        return "Ziel (5-Tage-Linie)"
    if days_held > MAX_HOLD_DAYS:
        return "Zeit (20 Tage)"
    return None


def swing_stop(entry, side, move):
    return entry * (1 - side * STOP_ATR * move)
