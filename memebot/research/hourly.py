"""Stunden-Ereignisse auf Entwicklungsdaten (bis 2025-06-30). Kein Holdout. Ueberrendite = Coin minus Meme-Index."""
import numpy as np, pandas as pd
from data import load, REF
END = '2025-06-30 23:00'
K, F = load(); M = [c for c in K if c not in REF]
P = lambda f: pd.DataFrame({c: K[c][f] for c in M})[:END].astype('float32')
C, O, QV, H, L = P('c'), P('o'), P('qv'), P('h'), P('l')
dv = QV.rolling(24).sum(); adv = dv.rolling(480, min_periods=120).median().shift(1)
elig = (adv > 5e6) & (C.notna().cumsum() > 480)
slip = np.where(adv > 100e6, .0003, np.where(adv > 20e6, .0007, .0015)); RT = pd.DataFrame(2 * (.00045 + slip), C.index, C.columns)
r1 = C.pct_change(fill_method=None); idx1 = r1.where(elig).mean(axis=1)
r4 = C.pct_change(4, fill_method=None); r24 = C.pct_change(24, fill_method=None)
vr = QV / QV.rolling(168).median().shift(1)
dd24 = C / H.rolling(24).max() - 1
FU = pd.DataFrame({c: F[c] for c in M}).reindex(C.index)[:END]; fl = FU.ffill(limit=8)
ENT = O.shift(-1)
def fwd(h): return O.shift(-1 - h) / ENT - 1
HZ = (1, 4, 12, 24, 72); FW = {h: fwd(h) for h in HZ}; IX = {h: FW[h].where(elig).mean(axis=1) for h in HZ}
half = pd.Timestamp('2024-07-01')
def ev(name, cond, side=1):
    cond = cond & elig; out = [f'{name:46s}']
    for h in HZ:
        # nur erstes Ereignis je Coin innerhalb der Haltedauer (keine Doppelzaehlung)
        first = cond & ~(cond.shift(1).rolling(h, min_periods=1).max() > 0)
        raw = (side * FW[h] - RT).where(first); ex = (side * FW[h].sub(IX[h], axis=0) - RT * 1.5).where(first)
        a = raw.stack().dropna(); b = ex.stack().dropna()
        # t-Wert auf Tagesmitteln (Ereignisse haeufen sich)
        d = b.groupby(b.index.get_level_values(0).floor('D')).mean(); t = d.mean() / d.std() * np.sqrt(len(d)) if len(d) > 5 else 0
        x1 = b[b.index.get_level_values(0) < half].mean(); x2 = b[b.index.get_level_values(0) >= half].mean()
        out.append(f'{h:2d}h n{len(a):5d} {a.mean():6.2%}|{b.mean():6.2%} t{t:5.1f} ({x1:5.1%}/{x2:5.1%})')
    print(' '.join(out))
print('je Haltedauer: n, netto|Ueberrendite netto, t, (vor/ab 2024-07)')
for th in (.05, .10, .20): ev(f'Crash 1h < -{th:.0%} -> long', r1 < -th)
ev('Crash 1h<-10% & Umsatz>10x -> long', (r1 < -.10) & (vr > 10)); ev('Crash 4h<-20% -> long', r4 < -.20); ev('Crash 24h<-30% -> long', r24 < -.30)
ev('Crash Index 1h<-5% -> long alle', pd.DataFrame(np.repeat((idx1 < -.05).values[:, None], len(M), 1), C.index, C.columns))
for th in (.05, .10, .20): ev(f'Pump 1h > +{th:.0%} -> long', r1 > th)
ev('Pump 1h>5% & Umsatz>10x -> long', (r1 > .05) & (vr > 10)); ev('Pump 1h>10% & Umsatz>20x -> long', (r1 > .10) & (vr > 20))
ev('Pump 24h>50% -> long', r24 > .5); ev('Pump 24h>50% -> short', r24 > .5, -1); ev('Pump 1h>20% -> short', r1 > .20, -1)
ev('Pump 24h>30% und dann -10% vom Hoch -> short', (r24 > .3) & (dd24 < -.10) & (dd24.shift(1) >= -.10), -1)
ev('neues 7-Tage-Hoch -> long', (C >= C.rolling(168).max()) & (C.shift(1) < C.shift(1).rolling(168).max())); ev('neues 7-Tage-Hoch & Umsatz>5x -> long', (C >= C.rolling(168).max()) & (vr > 5))
ev('neues 7-Tage-Tief -> short', C <= C.rolling(168).min(), -1)
ev('Funding < -0.1%/8h -> long', fl < -.001); ev('Funding > +0.1%/8h -> short', fl > .001, -1)
# Uhrzeit/Wochentag: Index-Rendite je Stunde
h = idx1[idx1.index >= '2023-06-01']; g = h.groupby(h.index.hour).agg(['mean', 'std', 'count']); g['t'] = g['mean'] / g['std'] * np.sqrt(g['count'])
print('Stunde UTC mit |t|>2:', {int(i): (round(x['mean'] * 1e4, 1), round(x.t, 1)) for i, x in g.iterrows() if abs(x.t) > 2}, '(bp, t)')
w = h.groupby(h.index.dayofweek).agg(['mean', 'std', 'count']); print('Wochentag t:', (w['mean'] / w['std'] * np.sqrt(w['count'])).round(1).to_dict())
