"""Strategy logic shared by the backtest and the live bot.

Each strategy takes a DataFrame of daily adjusted closes (index = dates,
columns = symbols) and returns target weights (symbol -> fraction of that
sleeve's money) using only data up to the last row. No look-ahead.
"""
import pandas as pd

# ---------------------------------------------------------------- Sleeve A
# "Steady": dual-momentum rotation across unleveraged ETFs (stocks, bonds,
# gold, commodities, real estate). Holds the 3 strongest assets that are in
# an uptrend; any slot without a qualifying asset goes to T-bills (BIL).
STEADY_UNIVERSE = ["SPY", "QQQ", "IWM", "EFA", "EEM", "TLT", "IEF", "GLD", "VNQ", "DBC"]
STEADY_CASH = "BIL"
STEADY_TOP_N = 3


def steady_targets(px: pd.DataFrame) -> dict:
    px = px[STEADY_UNIVERSE].dropna(axis=1)
    last = px.iloc[-1]
    # Blend of 1, 3 and 6 month momentum (21 / 63 / 126 trading days).
    mom = (px.iloc[-1] / px.iloc[-22] - 1 + px.iloc[-1] / px.iloc[-64] - 1 + px.iloc[-1] / px.iloc[-127] - 1) / 3
    sma200 = px.iloc[-200:].mean()
    eligible = mom[(mom > 0) & (last > sma200)].sort_values(ascending=False)
    picks = list(eligible.index[:STEADY_TOP_N])
    w = {s: 1 / STEADY_TOP_N for s in picks}
    if len(picks) < STEADY_TOP_N:
        w[STEADY_CASH] = (STEADY_TOP_N - len(picks)) / STEADY_TOP_N
    return w


# ---------------------------------------------------------------- Sleeve B
# "Aggressive": 3x leveraged Nasdaq-100 / S&P 500 ETFs, but only while the
# underlying index is in an uptrend AND volatility is calm. Leveraged ETFs
# get destroyed in choppy or falling markets, so the filter is what keeps
# this sleeve alive. Out of the market -> SGOV (T-bills).
AGGR_PAIRS = {"TQQQ": "QQQ", "UPRO": "SPY"}   # traded ETF -> signal index
AGGR_CASH = "SGOV"
AGGR_MAX_VOL = 0.30                           # annualised 20-day vol cap of the index
AGGR_TARGET_VOL = 0.40                        # volatility targeting of each leveraged ETF:
                                              # when it swings harder than 40%/yr, hold less
                                              # of it (rest in SGOV). Chosen on 2011-2018 data
                                              # only; cut the worst drop from -48% to -36%.


def aggressive_targets(px: pd.DataFrame) -> dict:
    w = {}
    for lev, base in AGGR_PAIRS.items():
        s = px[base].dropna()
        up = s.iloc[-1] > s.iloc[-200:].mean()
        vol = s.pct_change().iloc[-20:].std() * (252 ** 0.5)
        if up and vol < AGGR_MAX_VOL:
            lev_vol = px[lev].dropna().pct_change().iloc[-20:].std() * (252 ** 0.5)
            w[lev] = min(1.0, AGGR_TARGET_VOL / lev_vol) / len(AGGR_PAIRS)
    cash = 1 - sum(w.values())
    if cash > 1e-9:
        w[AGGR_CASH] = cash
    return w


SLEEVES = {
    "steady": {
        "fn": steady_targets,
        "tradeable": STEADY_UNIVERSE + [STEADY_CASH],
        "signal_symbols": STEADY_UNIVERSE,
        "rebalance": "weekly",     # trades on the first trading day of the week
    },
    "aggressive": {
        "fn": aggressive_targets,
        "tradeable": list(AGGR_PAIRS) + [AGGR_CASH],
        "signal_symbols": list(AGGR_PAIRS.values()) + list(AGGR_PAIRS),
        "rebalance": "daily",      # checks the exit filter every day
    },
}
