"""Robustheit der Trendfamilie auf Entwicklungsdaten: Teilperioden, Parameter-Nachbarn, Kosten x2/x3."""
from engine import *
m = Mkt(); C = m.C; M = m.memes; lr = m.lr
elig = (m.adv > 5e6) & (m.age > 20); elig[REF] = False
iv = (0.40 / m.vol.clip(lower=0.4)); N = elig.sum(axis=1).clip(lower=4)
def sized(sig, k=1.0): return (sig.where(elig, 0).fillna(0) * iv * k).div(np.sqrt(N), axis=0)
def donch(n):
    hi = C.rolling(n).max(); lo = C.rolling(n).min(); mid = (hi + lo) / 2
    L = ((C >= hi) * 1.0).where((C >= hi) | (C < mid)).ffill().fillna(0); S = ((C <= lo) * -1.0).where((C <= lo) | (C > mid)).ffill().fillna(0)
    return L, S
idx = lr[M].where(elig[M]).mean(axis=1).fillna(0).cumsum()
sets = {'schnell 5-20': (5, 10, 20), 'mittel 10-30': (10, 20, 30), 'langsam 20-60': (20, 30, 60), 'alle 5-60': (5, 10, 20, 30, 60)}
per = [('2021', '2021-01-01', '2021-12-31'), ('2022', '2022-01-01', '2022-12-31'), ('2023', '2023-01-01', '2023-12-31'), ('2024', '2024-01-01', '2024-12-31'), ('25H1', '2025-01-01', DEV_END)]
def row(name, W, **k):
    r = run(m, W, start='2021-01-01', end=DEV_END, **k); s = stats(r)
    sub = ' '.join(f"{p}:{(1+r.net[a:b]).prod()-1:7.1%}" for p, a, b in per)
    print(f"{name:40s} Sh {s['sharpe']:5.2f} CAGR {s['cagr']:6.1%} DD {s['dd']:6.1%} | {sub}")
for nm, ns in sets.items():
    x = [donch(n) for n in ns]; Lg = sum(a for a, _ in x) / len(ns); Sh = sum(b for _, b in x) / len(ns)
    row(f'{nm} long', sized(Lg)); row(f'{nm} short', sized(Sh))
    for q in (20, 30, 50, 100):
        up = (idx > idx.rolling(q).mean()).astype(float); btc = (C.BTC > C.BTC.rolling(q).mean()).astype(float)
        row(f'{nm} long | Meme-Index>{q}d', sized(Lg.mul(up, axis=0)))
        row(f'{nm} long | BTC>{q}d', sized(Lg.mul(btc, axis=0)))
        row(f'{nm} short| BTC<{q}d & Idx<{q}d', sized(Sh.mul((1 - up) * (1 - btc), axis=0)))
