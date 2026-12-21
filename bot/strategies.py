"""The live bots' rules (dip buying), shared by the live code (run.py), the
dashboard and the backtests (research/dip_hard.py).

DIP_IDX ($50k, QQQ + SPY, 2x): buy when RSI(2) is below 20 (decided 2026-12-21;
  until then: after 3 down closes in a row, see docs/WISSEN.md).
DIP_3X  ($50k, TQQQ/UPRO/SOXL/TECL, 1x): buy when RSI(2) is below 20.
Both: sell at the first close above the buy price, or when the close is
`stop` below it, or after 20 trading days. Each symbol gets lev/n of the
bot's money. Decisions and orders at 15:50 New York.

Further down: the retired day-trading (ORB) and swing (RSI 2) rules, kept for
the research scripts.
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

DIP_BOTS = {
    "dip_idx": {"label": "Dip Nasdaq/S&P (2x)", "symbols": ["QQQ", "SPY"], "rule": "rsi20",
                "lev": 2.0, "stop": 0.05, "max_days": 20},
    "dip_3x":  {"label": "Dip 3x-ETFs", "symbols": ["TQQQ", "UPRO", "SOXL", "TECL"], "rule": "rsi20",
                "lev": 1.0, "stop": 0.10, "max_days": 20},
}
SLEEVES = {n: {"label": c["label"], "tradeable": c["symbols"]} for n, c in DIP_BOTS.items()}


def dip_signal(closes, rule):
    """closes: daily closes, last value = today's price at decision time."""
    c = closes.dropna()
    if len(c) < 5:
        return False
    if rule == "down3":
        return bool(c.iloc[-1] < c.iloc[-2] < c.iloc[-3] < c.iloc[-4])
    if rule == "rsi20":
        return bool(rsi2(c).iloc[-1] < 20)
    raise ValueError(rule)


def dip_exit(price, entry, days_held, stop, max_days):
    """Reason to sell, or None. days_held counts trading days after the buy day."""
    if price > entry:
        return "Gewinn (über Kaufpreis)"
    if price < entry * (1 - stop):
        return f"Stop (−{stop:.0%})"
    if days_held >= max_days:
        return f"Zeit ({max_days} Tage)"
    return None


def dip_shares(bot_value, cfg, price):
    return math.floor(bot_value * cfg["lev"] / len(cfg["symbols"]) / price)


# ---------------------------------------------------------------- retired bots (research only)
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
