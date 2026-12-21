"""The quant-developer's check of a strategy file, before the validator sees it.
Format and look-ahead only: it prints no returns, so nobody tunes on them.

    python research/check_strategy.py strategies/H-0001.py

Look-ahead test: the weights are computed on all the data and again on data cut
off at several dates; up to each cut, both must be identical. A rule that peeks at
later prices (shift(-1), centred windows, full-sample statistics) fails.
"""
import os, sys
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from backtest import load_strategy, frames  # noqa: E402

path = sys.argv[1]
mod = load_strategy(path)
print(f"{mod.ID}: {mod.HYPOTHESIS}")
if not mod.ID == os.path.basename(path)[:6]:
    raise SystemExit(f"FAIL: ID {mod.ID} does not match the file name")
if hasattr(mod, "run") and not hasattr(mod, "weights"):
    print("run(fill, cost) strategy: no automatic look-ahead test; the validator reads the code.")
    raise SystemExit(0)
O, C = frames(mod.SYMBOLS)
w = mod.weights(O, C)
if not isinstance(w, pd.DataFrame) or list(w.columns) != list(C.columns) or not w.index.equals(C.index):
    raise SystemExit("FAIL: weights(O, C) must return a DataFrame with C's index and columns")
gross = w.fillna(0).abs().sum(axis=1)
if (gross > 2.0 + 1e-9).any():
    raise SystemExit(f"FAIL: leverage above 2.0 on {int((gross > 2.0 + 1e-9).sum())} days (max {gross.max():.2f})")
live = w.loc[mod.START:].fillna(0)
if (live.abs().sum(axis=1) == 0).all():
    raise SystemExit("FAIL: the strategy never holds anything")
rng = np.random.default_rng(0)
cuts = sorted(rng.choice(np.arange(300, len(C) - 5), size=6, replace=False))
for k in cuts:
    wk = mod.weights(O.iloc[:k + 1], C.iloc[:k + 1])
    a, b = w.iloc[:k + 1].fillna(0).values, wk.fillna(0).values
    if a.shape != b.shape or not np.allclose(a, b, atol=1e-9):
        bad = C.index[np.where(~np.isclose(a, b, atol=1e-9).all(axis=1))[0][0]]
        raise SystemExit(f"FAIL: look-ahead: the weight on {bad.date()} changes when data after "
                         f"{C.index[k].date()} is removed")
print(f"OK: format, leverage <= 2.0 (max {gross.max():.2f}), invested on "
      f"{(live.abs().sum(axis=1) > 0).mean():.0%} of days, no look-ahead at {len(cuts)} cut dates")
