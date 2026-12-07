"""Strategy logic shared by the backtest and the live bot.

One sleeve, "aggressive", with all $50,000: 3x leveraged Nasdaq-100 (TQQQ)
and S&P 500 (UPRO) ETFs, held only in calm uptrends, otherwise T-bills (SGOV).

Rules (all parameters are LEARNED, see below):
  * hold TQQQ/UPRO only while QQQ/SPY is above its N-day average and the
    index's 20-day volatility is below a cap;
  * volatility targeting: if the 3x ETF swings harder than the target, hold
    less of it; the rest stays in SGOV.

Learning: on the first trading day of each month the bot replays the last
3 years with each of 36 parameter combinations (average length x volatility
cap x volatility target), scores each by yearly return / worst drop, and
trades the winner for that month. It only ever looks at the past.
Walk-forward test 2011-2026 (learning month by month, no hindsight):
23.4%/yr, worst drop -44%; fixed default parameters: 22.8%/yr, -36%.
"""
import itertools
import numpy as np
import pandas as pd

PAIRS = {"TQQQ": "QQQ", "UPRO": "SPY"}      # traded ETF -> signal index
CASH = "SGOV"
DEFAULT = (200, 0.30, 0.40)                 # (SMA days, index vol cap, target vol)
GRID = list(itertools.product((150, 200, 250), (0.25, 0.30, 0.35), (0.30, 0.40, 0.50, 0.60)))
LOOKBACK_YEARS = 3
COST = 0.001

_choice_cache = {}


def _weights_series(px, sma, cap, tv):
    """Daily target weights over the whole price table (vectorised)."""
    r = px.pct_change()
    W = {}
    for lev, base in PAIRS.items():
        s = px[base]
        on = (s > s.rolling(sma).mean()) & (r[base].rolling(20).std() * 252 ** 0.5 < cap)
        lev_vol = r[lev].rolling(20).std() * 252 ** 0.5
        W[lev] = (np.minimum(1.0, tv / lev_vol) / len(PAIRS)).where(on, 0.0).fillna(0.0)
    W = pd.DataFrame(W)
    W[CASH] = 1 - W.sum(axis=1)
    return W


def _replay(px, params):
    """Daily returns of one parameter set (decide at close, hold next day)."""
    W = _weights_series(px, *params)
    r = px[W.columns].pct_change().fillna(0)
    turnover = W.diff().abs().sum(axis=1).shift(1).fillna(0)
    return (W.shift(1).fillna(0) * r).sum(axis=1) - COST * turnover


def score(rets):
    eq = (1 + rets).cumprod()
    if len(rets) < 200 or eq.iloc[-1] <= 0:
        return -np.inf
    cagr = eq.iloc[-1] ** (252 / len(rets)) - 1
    dd = -(eq / eq.cummax() - 1).min()
    return cagr / max(dd, 0.05)


def learned_params(px):
    """Parameters for the month of the last row, chosen on data before that month."""
    d = px.index[-1]
    key = (d.year, d.month)
    if key in _choice_cache:
        return _choice_cache[key]
    month_start = pd.Timestamp(d.year, d.month, 1)
    hist = px[px.index < month_start]
    window_start = month_start - pd.DateOffset(years=LOOKBACK_YEARS)
    need = hist[hist.index >= window_start - pd.DateOffset(days=400)]   # warm-up for averages
    if len(need[need.index >= window_start]) < 500 or need[list(PAIRS)].iloc[0].isna().any():
        choice = {"params": DEFAULT, "scores": {}, "note": "not enough history, using default"}
    else:
        scores = {p: score(_replay(need, p)[window_start:]) for p in GRID}
        best = max(scores, key=scores.get)
        choice = {"params": best, "scores": scores, "note": f"best of {len(GRID)} on {window_start.date()}..{(month_start - pd.Timedelta(days=1)).date()}"}
    _choice_cache.clear() if len(_choice_cache) > 400 else None
    _choice_cache[key] = choice
    return choice


def aggressive_targets(px: pd.DataFrame) -> dict:
    sma, cap, tv = learned_params(px)["params"]
    W = _weights_series(px.iloc[-max(sma, 21) - 5:], sma, cap, tv).iloc[-1]
    return {s: float(w) for s, w in W.items() if w > 1e-9}


SLEEVES = {
    "aggressive": {
        "fn": aggressive_targets,
        "tradeable": list(PAIRS) + [CASH],          # cash symbol last
        "signal_symbols": list(PAIRS.values()) + list(PAIRS),
        "rebalance": "daily",
    },
}
