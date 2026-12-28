"""Reine Kauf- und Verkaufsregeln ohne Netz und ohne Zustand. Deshalb vollstaendig testbar."""
import time
from datetime import datetime
from config import WELLE, FRISCH, KURVE
def f(t, *p, d=0.0):
    for k in p:
        t = (t or {}).get(k)
        if t is None: return d
    return t
def ts(iso): return datetime.fromisoformat(iso.replace('Z', '+00:00')).timestamp() if iso else None
def vol(t, fen): return f(t, 'stats' + fen, 'buyVolume') + f(t, 'stats' + fen, 'sellVolume')
def kaufquote(t, fen='5m'):
    k, v = f(t, 'stats' + fen, 'numBuys'), f(t, 'stats' + fen, 'numSells'); return k / (k + v) if k + v else 0.0
def ist_meme(t): return bool(t.get('launchpad'))          # Startrampe (pump.fun, LaunchLab ...) gesetzt = Memecoin; Aktien-Token, Stablecoins usw. fallen raus
def beschleunigung(t):
    h = vol(t, '1h'); return vol(t, '5m') * 12 / h if h > 0 else 0.0
# ---------- Einstieg
def welle_topf(t):
    p = WELLE; return ist_meme(t) and p['mcap'][0] <= f(t, 'mcap') <= p['mcap'][1] and f(t, 'liquidity') >= p['liq']
def welle_signal(t):
    p = WELLE; return welle_topf(t) and vol(t, '5m') >= p['vol5m'] and beschleunigung(t) > p['beschl'] and kaufquote(t) > p['kaufquote']
def frisch_maengel(t, gefahren, ticket):
    """Leere Liste = kaufbar. Fehlt eine Angabe, gilt der Coin als durchgefallen (nie raten)."""
    p, a, m = FRISCH, t.get('audit') or {}, []
    if a.get('mintAuthorityDisabled') is not True: m.append('Nachpraegen moeglich')
    if a.get('freezeAuthorityDisabled') is not True: m.append('Einfrieren moeglich')
    if a.get('topHoldersPercentage') is None or a['topHoldersPercentage'] > p['top']: m.append('grosse Halter')
    if a.get('devBalancePercentage', 0) > p['dev']: m.append('Entwickler haelt viel')
    if a.get('devMints', 0) > p['dev_muenzen']: m.append('Serien-Entwickler')
    if f(t, 'liquidity') < p['liq'] or ticket > 0.01 * f(t, 'liquidity'): m.append('zu wenig Liquiditaet')
    if f(t, 'holderCount') < p['halter']: m.append('zu wenige Halter')
    if f(t, 'stats5m', 'numSells') < p['verkaeufe']: m.append('kaum Verkaeufe')
    if kaufquote(t) < p['kaufquote']: m.append('Verkaeufer dominieren')
    if gefahren: m.append('RugCheck: ' + gefahren[0])
    return m
def kurve_topf(t, jetzt=None):
    p, jetzt = KURVE, jetzt or time.time(); g = ts(f(t, 'firstPool', 'createdAt', d=None) or t.get('createdAt'))
    return t.get('launchpad') == 'pump.fun' and not t.get('graduatedAt') and p['mcap'][0] <= f(t, 'mcap') <= p['mcap'][1] and g is not None and jetzt - g <= p['alter_max_min'] * 60
# ---------- Ausstieg: (Anteil am Rest, Grund) oder None
def ausstieg(pos, t, jetzt):
    art, ek = pos['regel'], pos['ek']; preis = f(t, 'usdPrice')
    if preis <= 0: return None
    pos['hoch'] = max(pos.get('hoch', ek), preis); r = preis / ek - 1; vom_hoch = preis / pos['hoch'] - 1; h = (jetzt - pos['zeit']) / 3600
    if art == 'welle':
        p = WELLE
        if r <= p['stop']: return 1.0, 'Stop'
        if pos['hoch'] / ek - 1 >= p['trail_ab'] and vom_hoch <= -p['trail']: return 1.0, 'Nachzieh-Stop'
        if h >= p['max_h']: return 1.0, 'Zeit'
    elif art == 'frisch':
        p = FRISCH
        if pos.get('liq') and f(t, 'liquidity') < pos['liq'] * (1 - p['liq_weg']): return 1.0, 'Liquiditaet weg'
        if r <= p['stop'] and not pos.get('stufe'): return 1.0, 'Stop'
        if pos.get('stufe', 0) >= 1 and vom_hoch <= -p['trail']: return 1.0, 'Nachzieh-Stop'
        if pos.get('stufe', 0) == 0 and r >= p['tp1']: return 0.5, 'Gewinn +100%'
        if pos.get('stufe', 0) == 1 and r >= p['tp2']: return 0.5, 'Gewinn +200%'
        if h >= p['zeit_h'] and r < p['zeit_min'] and not pos.get('stufe'): return 1.0, 'Zeit'
    elif art == 'kurve':
        p = KURVE
        if t.get('graduatedAt'): return 1.0, 'Bonding geschafft'
        if r <= p['stop']: return 1.0, 'Stop'
        if h * 60 >= p['max_min']: return 1.0, 'Zeit'
    return None
