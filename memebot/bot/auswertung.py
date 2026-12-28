"""Ehrliche Auswertung: Mittelwert mit Unsicherheit, Vergleich mit dem Zufalls-Zwilling, vorher festgelegtes Urteil."""
import time
import numpy as np
from config import ARME, URTEIL
def spanne(x, tage=None, n=4000):
    """95-%-Spanne des Mittelwerts. Zieht ganze Tage (falls >= 10 Tage), weil Coins am selben Tag zusammen fallen."""
    x = np.asarray(x, float)
    if len(x) < 5: return None
    r = np.random.default_rng(0)
    if tage is not None and len(set(tage)) >= 10:
        u, k = np.unique(tage, return_inverse=True); s = np.bincount(k, x); c = np.bincount(k); i = r.integers(0, len(u), (n, len(u))); m = s[i].sum(1) / c[i].sum(1)
    else: m = np.array([x[r.integers(0, len(x), len(x))].mean() for _ in range(n)])
    return tuple(float(v) for v in np.percentile(m, [2.5, 97.5]))
def arm(trades, name, start, jetzt=None):
    jetzt = jetzt or time.time(); T = [t for t in trades if t['arm'] == name]; r = [t['gewinn'] / t['kosten'] for t in T]; tag = [int(t['kauf'] // 86400) for t in T]; a = dict(n=len(T), summe=sum(t['gewinn'] for t in T), tage=(jetzt - start) / 86400)
    if T: a.update(treffer=float(np.mean([x > 0 for x in r])), mittel=float(np.mean(r)), median=float(np.median(r)), spanne=spanne(r, tag), ohne3=float(sum(sorted((t['gewinn'] for t in T))[:-3])))
    z = ARME[name].get('zwilling')
    if z:
        Z = {t['paar']: t for t in trades if t['arm'] == z}; P = [(t['gewinn'] / t['kosten'] - Z[t['paar']]['gewinn'] / Z[t['paar']]['kosten'], int(t['kauf'] // 86400)) for t in T if t['paar'] in Z]
        if P: d = [x[0] for x in P]; a.update(paare=len(P), vorsprung=float(np.mean(d)), vorsprung_spanne=spanne(d, [x[1] for x in P]))
        a['urteil'], a['warum'] = urteil(a)
    return a
def urteil(a):
    n, tg = URTEIL['min_trades'], URTEIL['min_tage']; s, v = a.get('spanne'), a.get('vorsprung_spanne')
    if a['n'] >= 50 and s and s[1] < 0: return 'verliert', 'Die ganze 95-%-Spanne liegt im Minus.'
    if a['n'] < n or a['tage'] < tg: return 'zu frueh', f"{a['n']} von {n} Trades, Tag {int(a['tage']) + 1} von {tg}."
    if s[0] > 0 and v and v[0] > 0 and a['ohne3'] > 0: return 'bestanden', 'Gewinn, Vorsprung vor Zufall und auch ohne die 3 besten Trades im Plus.'
    return 'kein Vorteil', 'Gewinn oder Vorsprung vor dem Zufall ist nicht gesichert.'
