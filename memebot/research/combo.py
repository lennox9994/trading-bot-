"""Kombination Trend + Klimax, Kosten-Stress, ohne beste Coins, Ausstiegs-Varianten. Nur Entwicklungsdaten."""
from engine import *
m = Mkt(); C = m.C; M = m.memes; lr = m.lr
elig = (m.adv > 5e6) & (m.age > 20); elig[REF] = False
iv = (0.40 / m.vol.clip(lower=0.4)); N = elig.sum(axis=1).clip(lower=4)
def sized(sig, k=1.0, el=elig): return (sig.where(el, 0).fillna(0) * iv * k).div(np.sqrt(N), axis=0)
per = [('2021', '2021-01-01', '2021-12-31'), ('2022', '2022-01-01', '2022-12-31'), ('2023', '2023-01-01', '2023-12-31'), ('2024', '2024-01-01', '2024-12-31'), ('25H1', '2025-01-01', DEV_END)]
T = [0]
def row(name, W, **k):
    T[0] += 1
    r = run(m, W, start='2021-01-01', end=DEV_END, **k); s = stats(r)
    print(f"{name:52s} Sh {s['sharpe']:5.2f} CAGR {s['cagr']:6.1%} DD {s['dd']:6.1%} gexp {r.gexp.mean():.2f} | " + ' '.join(f"{p}:{(1+r.net[a:b]).prod()-1:7.1%}" for p, a, b in per)); return r
def donch_long(n):
    hi = C.rolling(n).max(); lo = C.rolling(n).min(); mid = (hi + lo) / 2
    s = pd.DataFrame(np.nan, index=C.index, columns=C.columns); s[C >= hi] = 1.0; s[C < mid] = 0.0
    return s.ffill().fillna(0)
idx = lr[M].where(elig[M]).mean(axis=1).fillna(0).cumsum(); up = (idx > idx.rolling(30).mean()).astype(float)
trend = sum(donch_long(n) for n in (10, 20, 30)) / 3
vs = m.V / m.V.rolling(20).median().shift(1); ev = (vs > 3) & (lr > .10) & elig
cl = (ev.rolling(5).max() > 0) * 1.0
A = sized(trend.mul(up, axis=0)); B = sized(cl, 1.5)
print('--- Bausteine'); ra = row('T Trend 10-30 | Index', A); rb = row('K Klimax 3x/10%/5d', B)
print('Korrelation T/K:', round(ra.net.corr(rb.net), 2))
W = .5 * A + .5 * B; print('--- Kombination'); row('T+K 50/50', W); row('T+K 100/100', A + B); row('T+K 100/100, Zielvola 25%', A + B, target_vol=.25); row('T+K 100/100, Zielvola 40%', A + B, target_vol=.40)
clT = cl.mul(up, axis=0); row('T+K beide mit Indexfilter', A + sized(clT, 1.5)); row('T+K max statt Summe', np.maximum(A, B))
print('--- Kosten-Stress (T+K 100/100)')
for c in (2, 3, 5): row(f'Kosten x{c}', A + B, cost_mult=c)
print('--- ohne beste Coins'); r = run(m, A + B, start='2021-01-01', end=DEV_END); X = r.attrs['X']; pc = (X * m.R.reindex(X.index)).sum().sort_values(ascending=False)
print(pc.head(8).round(3).to_dict(), '| positiv', int((pc > 0).sum()), 'negativ', int((pc < 0).sum()))
for k in (1, 3, 5):
    W2 = (A + B).copy(); W2[pc.index[:k]] = 0; row(f'ohne Top-{k}', W2)
print('--- nur 2024+ Coins'); row('T+K ohne DOGE/SHIB', (A + B).drop(columns=[]).assign(DOGE=0, **{'1000SHIB': 0}))
print('--- Referenz'); 
b = pd.DataFrame(0.0, index=C.index, columns=C.columns); b['BTC'] = 1; row('BTC halten', b, maxw=1) 
b = pd.DataFrame(0.0, index=C.index, columns=C.columns); b['DOGE'] = 1; row('DOGE halten', b, maxw=1)
print('Laeufe', T[0])
