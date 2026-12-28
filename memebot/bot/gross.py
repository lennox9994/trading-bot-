"""Einmal pro Tag (nach 00:05 UTC): grosse Memecoins auf OKX-Perps, echte Geld-/Briefkurse, echtes Funding."""
import time, pandas as pd
from config import GROSS, GROSS_COINS, START
from konto import anhaengen
from signal_gross import gewichte
def tag(jetzt): return time.strftime('%Y-%m-%d', time.gmtime(jetzt))
def zustand(z):
    return z.setdefault('gross', dict(bar=START, pos={}, tag='', wert=START, btc0=None, ampel=None, topf=[], ziel={}))
def faellig(g, jetzt): return g['tag'] != tag(jetzt) and jetzt % 86400 >= 300
def bewerten(g, tk):
    """tk: OKX-Ticker. Kontowert = Bargeld + Stueckzahl x letzter Kurs."""
    for c, p in g['pos'].items():
        if c in tk: p['kurs'] = float(tk[c]['last'])
    g['wert'] = g['bar'] + sum(p['stk'] * p['kurs'] for p in g['pos'].values())
    if 'BTC' in tk:
        b = float(tk['BTC']['last']); g['btc0'] = g['btc0'] or b; g['btc'] = START * b / g['btc0']
    return g['wert']
def handeln(g, ziel, tk, ordner, jetzt):
    """Bringt den Bestand auf die Zielgewichte. Kauf zum Briefkurs, Verkauf zum Geldkurs, plus Gebuehr."""
    for c in sorted(set(g['pos']) | set(ziel)):
        if c not in tk: continue
        p = g['pos'].get(c, dict(stk=0.0, kurs=float(tk[c]['last']), seit=jetzt)); soll = ziel.get(c, 0) * g['wert']; ist = p['stk'] * p['kurs']; d = soll - ist
        if soll > 0 and abs(d) < max(5.0, 0.1 * soll): continue        # Kleinkram nicht handeln
        if soll == 0 and p['stk'] == 0: continue
        kurs = float(tk[c]['askPx'] if d > 0 else tk[c]['bidPx']); stk = -p['stk'] if soll == 0 else d / kurs; geb = abs(stk) * kurs * GROSS['gebuehr']
        g['bar'] -= stk * kurs + geb; p['stk'] += stk; p['kurs'] = float(tk[c]['last'])
        anhaengen(f'{ordner}/gross_trades.jsonl', dict(zeit=jetzt, coin=c, stk=stk, kurs=kurs, gebuehr=geb, ziel=ziel.get(c, 0)))
        if p['stk'] <= 1e-15: g['pos'].pop(c, None)
        else: g['pos'][c] = p
def lauf(okx, z, ordner, jetzt=None):
    jetzt = jetzt or time.time(); g = zustand(z); live = okx.coins(); K = {}
    for c in GROSS_COINS:
        if c in live: K[c] = pd.DataFrame(okx.kerzen(c), columns=['t', 'o', 'h', 'l', 'c', 'v']).set_index('t')
    C = pd.DataFrame({c: k.c for c, k in K.items()}).sort_index(); V = pd.DataFrame({c: k.v for c, k in K.items()}).reindex(C.index)
    erwartet = int(jetzt // 86400 - 1) * 86400000
    if C.index[-1] != erwartet: raise RuntimeError(f'letzte Tageskerze fehlt noch ({C.index[-1]} statt {erwartet})')
    W, i = gewichte(C, V, GROSS['adv'], GROSS['alter']); w = W.iloc[-1].clip(upper=GROSS['max_w']); w = w[w > 0]
    if w.sum() > GROSS['max_brutto']: w *= GROSS['max_brutto'] / w.sum()
    tk = okx.ticker()
    for c, p in g['pos'].items():                                       # Funding seit der letzten Abrechnung (positiv = Long zahlt)
        satz = okx.funding(c, p.get('fund_ms', p['seit'] * 1000)); g['bar'] -= satz * p['stk'] * p['kurs']; p['fund_ms'] = jetzt * 1000
    bewerten(g, tk); handeln(g, w.to_dict(), tk, ordner, jetzt); bewerten(g, tk)
    ampel = bool(i['ampel'].iloc[-1]); topf = [c for c in C if i['topf'][c].iloc[-1]]
    g.update(tag=tag(jetzt), ampel=ampel, topf=topf, ziel={c: round(float(x), 4) for c, x in w.items()}, abstand=float(i['index'].iloc[-1] - i['index'].iloc[-30:].mean()), coins=len(C.columns))
    return g
