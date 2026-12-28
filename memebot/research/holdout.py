"""Einmaliger Test auf dem versiegelten Zeitraum. Regeln: EINGEFROREN.md"""
from engine import *
from strategy_frozen import weights
m = Mkt(); C = m.C; M = m.memes
W, A, B, elig, idx, ev = weights(m)
H0, H1 = '2025-07-01', '2026-12-27'
def row(name, W, **k):
    r = run(m, W, start=H0, end=H1, **k); s = stats(r); q = (1 + r.net).resample('QE').prod() - 1
    print(f"{name:34s} Rendite {(1+r.net).prod()-1:7.1%} Sharpe {s['sharpe']:5.2f} DD {s['dd']:6.1%} gexp {r.gexp.mean():.2f} Kosten {r.cost.sum():.1%} Fund {r.fund.sum():.1%} | " + ' '.join(f'{x:6.1%}' for x in q)); return r
print('HOLDOUT', H0, H1); r = row('>>> EINGEFROREN: T+K', W)
row('nur T', A); row('nur K', B)
for c in (2, 3): row(f'T+K Kosten x{c}', W, cost_mult=c)
one = lambda c: pd.DataFrame({x: (1.0 if x == c else 0.0) for x in C}, index=C.index)
row('BTC halten', one('BTC'), maxw=1); row('DOGE halten', one('DOGE'), maxw=1)
eq = elig.astype(float).div(elig.sum(axis=1).clip(lower=1), axis=0); row('alle Memes gleichgewichtet', eq, maxw=1)
X = r.attrs['X']; pc = (X * m.R.reindex(X.index)).sum().sort_values(ascending=False); pc = pc[pc != 0]
print('beste', pc.head(6).round(3).to_dict(), '\nschlechteste', pc.tail(6).round(3).to_dict(), '\npositiv', int((pc > 0).sum()), 'von', len(pc))
for h in (1, 3, 5, 10, 20):
    f = m.O.shift(-1 - h) / m.O.shift(-1) - 1; x = f.where(ev)[M][H0:H1].stack().dropna(); b = f.where(elig)[M][H0:H1].stack().dropna()
    print(f'Klimax +{h:2d}d n={len(x)} Mittel {x.mean():6.1%} Median {x.median():6.1%} Treffer {(x>0).mean():.0%} | alle Tage {b.mean():6.1%}')
r.to_csv('holdout_result.csv')
