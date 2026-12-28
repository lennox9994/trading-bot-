"""Tagesregeln fuer grosse Memecoins. Wortgleich zu research/strategy_frozen.py (Test: tests/test_gross.py)."""
import numpy as np, pandas as pd
def donch_long(C, n):
    hi = C.rolling(n).max(); lo = C.rolling(n).min(); mid = (hi + lo) / 2
    s = pd.DataFrame(np.nan, index=C.index, columns=C.columns); s[C >= hi] = 1.0; s[C < mid] = 0.0
    return s.ffill().fillna(0)
def gewichte(C, V, adv_min=5e6, alter=20):
    lr = np.log(C).diff(); vol = lr.ewm(halflife=15, min_periods=10).std() * np.sqrt(365); adv = V.rolling(20, min_periods=5).median()
    elig = (adv > adv_min) & (C.notna().cumsum() > alter)
    iv = 0.40 / vol.clip(lower=0.4); N = elig.sum(axis=1).clip(lower=4)
    sized = lambda sig: (sig.where(elig, 0).fillna(0) * iv).div(np.sqrt(N), axis=0)
    idx = lr.where(elig).mean(axis=1).fillna(0).cumsum(); up = (idx > idx.rolling(30).mean()).astype(float)
    T = sum(donch_long(C, n) for n in (10, 20, 30)) / 3
    ev = (V / V.rolling(20).median().shift(1) > 3) & (lr > .10) & elig
    K = (ev.rolling(5).max() > 0) * 1.0
    return sized(T.mul(up, axis=0) * 0.5) + sized(K.mul(up, axis=0) * 0.75), dict(ampel=up, topf=elig, klimax=ev, index=idx)
