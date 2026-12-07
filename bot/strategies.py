"""Strategy logic shared by the backtest and the live bot.

Each strategy takes a DataFrame of daily adjusted closes (index = dates,
columns = symbols) and returns target weights (symbol -> fraction of that
sleeve's money) using only data up to the last row. No look-ahead.

Both sleeves use the same trend rules, with different leverage:
  * hold a leveraged ETF only while its index is above its 200-day average
    AND the index's 20-day volatility is below 30%/yr (calm uptrend);
  * volatility targeting: if the leveraged ETF itself swings harder than the
    target, hold less of it; the rest sits in T-bills.
These rules were set on 2011-2018 data and checked on 2019-2026.
"""
import pandas as pd

INDEX_MAX_VOL = 0.30          # annualised 20-day vol cap of the index
SMA_DAYS = 200


def trend_targets(px: pd.DataFrame, pairs: dict, cash: str, target_vol: float) -> dict:
    w = {}
    for lev, base in pairs.items():
        s = px[base].dropna()
        up = s.iloc[-1] > s.iloc[-SMA_DAYS:].mean()
        vol = s.pct_change().iloc[-20:].std() * (252 ** 0.5)
        if up and vol < INDEX_MAX_VOL:
            lev_vol = px[lev].dropna().pct_change().iloc[-20:].std() * (252 ** 0.5)
            w[lev] = min(1.0, target_vol / lev_vol) / len(pairs)
    rest = 1 - sum(w.values())
    if rest > 1e-9:
        w[cash] = rest
    return w


# ---------------------------------------------------------------- Sleeve 1
# "medium": 2x leveraged Nasdaq-100 / S&P 500 ETFs, volatility target 30%/yr.
# Backtest 2011-2026: ~17%/yr, worst drop -27%. Out of the market -> BIL.
MEDIUM_PAIRS = {"QLD": "QQQ", "SSO": "SPY"}
MEDIUM_CASH = "BIL"
MEDIUM_TARGET_VOL = 0.30


def medium_targets(px):
    return trend_targets(px, MEDIUM_PAIRS, MEDIUM_CASH, MEDIUM_TARGET_VOL)


# ---------------------------------------------------------------- Sleeve 2
# "aggressive": 3x leveraged ETFs, volatility target 40%/yr.
# Backtest 2011-2026: ~22.6%/yr, worst drop -36%. Out of the market -> SGOV.
AGGR_PAIRS = {"TQQQ": "QQQ", "UPRO": "SPY"}
AGGR_CASH = "SGOV"
AGGR_TARGET_VOL = 0.40


def aggressive_targets(px):
    return trend_targets(px, AGGR_PAIRS, AGGR_CASH, AGGR_TARGET_VOL)


# The two sleeves never trade the same symbol, so each sleeve's money can be
# worked out from the account's fills. The cash symbol must be listed last.
SLEEVES = {
    "medium": {
        "fn": medium_targets,
        "tradeable": list(MEDIUM_PAIRS) + [MEDIUM_CASH],
        "signal_symbols": list(MEDIUM_PAIRS.values()) + list(MEDIUM_PAIRS),
        "rebalance": "daily",
    },
    "aggressive": {
        "fn": aggressive_targets,
        "tradeable": list(AGGR_PAIRS) + [AGGR_CASH],
        "signal_symbols": list(AGGR_PAIRS.values()) + list(AGGR_PAIRS),
        "rebalance": "daily",
    },
}
