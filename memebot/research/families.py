"""Stufe 1: 9 Strategiefamilien aus der Recherche, NUR auf Entwicklungsdaten (bis 30.06.2025)."""
import sys, numpy as np, pandas as pd
from engine import *
m = Mkt(); A, Z = '2021-01-01', DEV_END
M = m.memes; C = m.C; lr = m.lr
elig = (m.adv > 5e6) & (m.age > 20); elig[REF] = False
iv = (0.40 / m.vol.clip(lower=0.4))          # inverse Volatilitaet
N = elig.sum(axis=1).clip(lower=4)
def sized(sig, k=1.0): return (sig.where(elig, 0).fillna(0) * iv * k).div(np.sqrt(N), axis=0)
def donch(n):
    hi = C.rolling(n).max(); lo = C.rolling(n).min(); mid = (hi + lo) / 2
    s = pd.DataFrame(np.nan, C.index, C.columns); s[C >= hi] = 1.0; s[C <= lo] = -1.0
    L = ((C >= hi) * 1.0).where((C >= hi) | (C < mid)).ffill().fillna(0); S = ((C <= lo) * -1.0).where((C <= lo) | (C > mid)).ffill().fillna(0)
    return L, S
out = {}
LS = [donch(n) for n in (5, 10, 20, 30, 60)]
Lg = sum(x[0] for x in LS) / 5; Sh = sum(x[1] for x in LS) / 5
kw = dict(start=A, end=Z)
print('Entwicklungszeitraum', A, Z, '| Coins handelbar (Mittel):', round(elig[A:Z].sum(axis=1).mean(), 1), 'max', elig[A:Z].sum(axis=1).max())
line('A1 Trend long-only', run(m, sized(Lg), **kw)); line('A2 Trend short-only', run(m, sized(Sh), **kw)); line('A3 Trend long+short', run(m, sized(Lg + Sh), **kw))
one = elig * 1.0
b = run(m, sized(-one, .6), **kw); line('B1 Immer short alle', b)
W = sized(-one, .6); W2 = W.copy(); W2['BTC'] = -W.sum(axis=1) * 0.7; line('B2 short Memes / long BTC', run(m, W2, maxw=1.0, **kw))
line('B3 Immer long alle (Halten)', run(m, sized(one, .6), **kw))
btcup = (C.BTC > C.BTC.rolling(50).mean())
idx = lr[M].where(elig[M]).mean(axis=1).fillna(0).cumsum(); mup = idx > idx.rolling(30).mean()
def reg(s, cond): return s.mul(cond.astype(float), axis=0)
line('C1 Trend long nur wenn Meme-Index>30d', run(m, sized(reg(Lg, mup)), **kw))
line('C2 Trend short nur wenn Index<30d', run(m, sized(reg(Sh, ~mup)), **kw))
line('C3 C1+C2 (Regime)', run(m, sized(reg(Lg, mup) + reg(Sh, ~mup)), **kw))
for d in (3, 7, 14, 30):
    r = (C / C.shift(d) - 1).where(elig); rk = r.rank(axis=1, pct=True); ok = elig.sum(axis=1) >= 6
    X = ((rk > .7) * 1.0 - (rk <= .3) * 1.0).mul(ok.astype(float), axis=0); X = X[::7].reindex(X.index).ffill()
    line(f'D Momentum quer {d}d (woechentl.)', run(m, sized(X), **kw))
r1 = lr.where(elig); z = r1.sub(r1.mean(axis=1), axis=0); X = -(z.rank(axis=1, pct=True) - .5) * 2
line('E Umkehr 1 Tag quer', run(m, sized(X), **kw))
dd = C / C.rolling(90, min_periods=20).max() - 1; up = C > C.rolling(10).mean()
line('F -80% + Boden (Axel)', run(m, sized(((dd < -.8) & up) * 1.0, 1.5), **kw)); line('F2 -50..-80% + Boden', run(m, sized(((dd < -.5) & up) * 1.0, 1.5), **kw))
vs = m.V / m.V.rolling(20).median()
ev = ((vs > 3) & (lr > .10)); hold = ev.rolling(5).max() > 0; line('G Volumen-Klimax long 5d', run(m, sized(hold * 1.0, 1.5), **kw)); line('G2 Volumen-Klimax SHORT 5d', run(m, sized(hold * -1.0, 1.5), **kw))
line('G3 Volumen-Klimax SHORT 10d', run(m, sized((ev.rolling(10).max() > 0) * -1.0, 1.5), **kw))
el2 = (m.adv > 5e6) & (m.age > 3) & (m.age < 60); el2[REF] = False
line('H Neues Listing short Tag 4-60', run(m, (el2 * -1.0) * iv / 2, **kw))
f7 = m.FU.rolling(7).mean(); line('I Funding extrem -> dagegen', run(m, sized(((f7 > .001) * -1.0 + (f7 < -.001) * 1.0), 1), **kw))
