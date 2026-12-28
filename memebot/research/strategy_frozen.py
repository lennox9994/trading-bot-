from engine import *
def donch_long(C, n):
    hi = C.rolling(n).max(); lo = C.rolling(n).min(); mid = (hi + lo) / 2
    s = pd.DataFrame(np.nan, index=C.index, columns=C.columns); s[C >= hi] = 1.0; s[C < mid] = 0.0
    return s.ffill().fillna(0)
def weights(m):
    C, M = m.C, m.memes
    elig = (m.adv > 5e6) & (m.age > 20); elig[REF] = False
    iv = 0.40 / m.vol.clip(lower=0.4); N = elig.sum(axis=1).clip(lower=4)
    sized = lambda sig: (sig.where(elig, 0).fillna(0) * iv).div(np.sqrt(N), axis=0)
    idx = m.lr[M].where(elig[M]).mean(axis=1).fillna(0).cumsum(); up = (idx > idx.rolling(30).mean()).astype(float)
    T = sum(donch_long(C, n) for n in (10, 20, 30)) / 3
    ev = (m.V / m.V.rolling(20).median().shift(1) > 3) & (m.lr > .10) & elig
    K = (ev.rolling(5).max() > 0) * 1.0
    A = sized(T.mul(up, axis=0) * 0.5); B = sized(K.mul(up, axis=0) * 0.75)
    return A + B, A, B, elig, idx, ev
