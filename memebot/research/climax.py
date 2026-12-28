"""Volumen-Klimax: Parameter-Nachbarn, Teilperioden, Konzentration. Nur Entwicklungsdaten."""
from engine import *
m = Mkt(); C = m.C; M = m.memes; lr = m.lr
elig = (m.adv > 5e6) & (m.age > 20); elig[REF] = False
iv = (0.40 / m.vol.clip(lower=0.4)); N = elig.sum(axis=1).clip(lower=4)
def sized(sig, k=1.0): return (sig.where(elig, 0).fillna(0) * iv * k).div(np.sqrt(N), axis=0)
idx = lr[M].where(elig[M]).mean(axis=1).fillna(0).cumsum()
per = [('2021', '2021-01-01', '2021-12-31'), ('2022', '2022-01-01', '2022-12-31'), ('2023', '2023-01-01', '2023-12-31'), ('2024', '2024-01-01', '2024-12-31'), ('25H1', '2025-01-01', DEV_END)]
def row(name, W, **k):
    r = run(m, W, start='2021-01-01', end=DEV_END, **k); s = stats(r)
    print(f"{name:44s} Sh {s['sharpe']:5.2f} CAGR {s['cagr']:6.1%} DD {s['dd']:6.1%} gexp {r.gexp.mean():.2f} | " + ' '.join(f"{p}:{(1+r.net[a:b]).prod()-1:7.1%}" for p, a, b in per)); return r
vs = m.V / m.V.rolling(20).median().shift(1)
def climax(v, g, h): 
    ev = (vs > v) & (lr > g) & elig; return (ev.rolling(h).max() > 0) * 1.0, ev
for v in (2, 3, 5):
    for g in (.05, .10, .20):
        for h in (3, 5, 10): 
            s, ev = climax(v, g, h); row(f'Klimax vol>{v}x, +{g:.0%}, {h}d (n={int(ev["2021-01-01":DEV_END].sum().sum())})', sized(s, 1.5))
up = (idx > idx.rolling(30).mean()).astype(float); btc = (C.BTC > C.BTC.rolling(50).mean()).astype(float)
s, ev = climax(3, .10, 5)
row('Klimax 3x/10%/5d | Meme-Index>30d', sized(s.mul(up, axis=0), 1.5)); row('Klimax 3x/10%/5d | BTC>50d', sized(s.mul(btc, axis=0), 1.5))
r = row('Klimax 3x/10%/5d', sized(s, 1.5)); X = r.attrs['X']; pc = (X * m.R.reindex(X.index)).sum().sort_values()
print('Beitrag je Coin (Summe):', pc[pc != 0].round(3).to_dict())
# Ereignisstudie: Rendite nach Klimax, Einstieg naechstes Open
f = {}
for h in (1, 2, 3, 5, 7, 10, 20):
    x = (m.O.shift(-1 - h) / m.O.shift(-1) - 1).where(ev)[M]['2021-01-01':DEV_END].stack().dropna(); base = (m.O.shift(-1 - h) / m.O.shift(-1) - 1).where(elig)[M]['2021-01-01':DEV_END].stack().dropna()
    f[h] = dict(n=len(x), mean=x.mean(), median=x.median(), win=(x > 0).mean(), base_mean=base.mean(), base_median=base.median(), t=x.mean() / x.std() * np.sqrt(len(x)))
print(pd.DataFrame(f).T.round(3).to_string())
