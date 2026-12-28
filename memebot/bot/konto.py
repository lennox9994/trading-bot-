"""Papierkonten: Kauf und Verkauf nur zu echten Angeboten. Speichert alles sofort und ausfallsicher."""
import json, os, tempfile, time
from config import *
from quellen import KeineRoute, Netzfehler
def schreibe(pfad, obj):
    os.makedirs(os.path.dirname(pfad), exist_ok=True); fd, tmp = tempfile.mkstemp(dir=os.path.dirname(pfad))
    with os.fdopen(fd, 'w') as h: json.dump(obj, h, ensure_ascii=False)
    os.replace(tmp, pfad)
def anhaengen(pfad, obj):
    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    with open(pfad, 'a') as h: h.write(json.dumps(obj, ensure_ascii=False) + '\n')
def zeilen(pfad):
    if not os.path.exists(pfad): return []
    aus = []
    for z in open(pfad):
        try: aus.append(json.loads(z))
        except ValueError: pass            # halb geschriebene letzte Zeile nach Absturz
    return aus
class Konten:
    def __init__(s, jup, ordner=None):
        s.ord = ordner or DATEN; s.jup = jup; s.pz = f'{s.ord}/zustand.json'
        s.z = json.load(open(s.pz)) if os.path.exists(s.pz) else dict(start=time.time(), nr=0, arme={}, sperre={}, zaehler={})
        for a in ARME: s.z['arme'].setdefault(a, dict(bar=START, pos=[]))
    def speichern(s): schreibe(s.pz, s.z)
    def zaehle(s, k, n=1): s.z['zaehler'][k] = s.z['zaehler'].get(k, 0) + n
    def frei(s, arm, mint, jetzt=None):
        a = s.z['arme'][arm]; jetzt = jetzt or time.time()
        return a['bar'] >= TICKET and len(a['pos']) < MAX_POS and jetzt - s.z['sperre'].get(f'{arm}:{mint}', 0) > SPERRE_H * 3600
    def kaufen(s, arm, regel, t, sol, paar=None, warten=LATENZ, info=None):
        """Wartet die Latenz ab und nimmt dann das echte Angebot. Rueckgabe: Position oder None."""
        if not s.frei(arm, t['id']): return None
        time.sleep(warten)
        try: tok = s.jup.angebot(SOL, t['id'], TICKET / sol * 1e9)
        except KeineRoute: s.zaehle('kauf_ohne_route'); return None
        menge = tok / 10 ** t['decimals']; kosten = TICKET + TX_SOL * sol; s.z['nr'] += 1
        p = dict(nr=s.z['nr'], paar=paar or s.z['nr'], arm=arm, regel=regel, mint=t['id'], sym=t.get('symbol', '?')[:20], zeit=time.time(), roh=tok, dez=t['decimals'],
                 ek=TICKET / menge, kosten=kosten, erloes=0.0, liq=t.get('liquidity') or 0, mcap=round(t.get('mcap') or 0), preis=TICKET / menge, fehl=0, info=info or {})
        a = s.z['arme'][arm]; a['bar'] -= kosten; a['pos'].append(p); s.z['sperre'][f'{arm}:{t["id"]}'] = time.time(); s.speichern(); return p
    def verkaufen(s, p, anteil, grund, sol, jetzt=None):
        """Verkauft zum echten Angebot. Netzfehler zaehlen nie als Totalverlust.
        Keine Route, Coin noch auf der Bonding-Kurve: Die Kurve ist leer, weil unser Papierkauf kein SOL hineingelegt hat. Ein echter Kauf haette es getan
        und bekaeme mindestens den aktuellen Kurs minus 1,25 % Gebuehr zurueck. So wird gebucht.
        Keine Route, Coin nicht mehr auf der Kurve: wertlos, aber erst nach 5 Versuchen ueber mindestens 10 Minuten."""
        jetzt = jetzt or time.time(); menge = int(p['roh'] * anteil) if anteil < 1 else p['roh']
        try: lamp = s.jup.angebot(p['mint'], SOL, menge)
        except KeineRoute:
            if p.get('kurve'): lamp = int(menge / 10 ** p['dez'] * p['preis'] * 0.9875 / sol * 1e9); s.zaehle('kurve_leer'); grund += ' (Kurve leer)'
            else:
                p['fehl'] += 1; p.setdefault('fehl_ab', jetzt)
                if p['fehl'] < 5 or jetzt - p['fehl_ab'] < 600: return False
                lamp, menge, grund = 0, p['roh'], 'Unverkaeuflich'
        a = s.z['arme'][p['arm']]; netto = max(lamp / 1e9 - TX_SOL, 0) * sol
        p['fehl'] = 0; p.pop('fehl_ab', None); p['erloes'] += netto; a['bar'] += netto; p['roh'] -= menge; p['stufe'] = p.get('stufe', 0) + 1
        p.setdefault('gruende', []).append(grund)
        if p['roh'] <= 0:
            a['pos'].remove(p)
            anhaengen(f'{s.ord}/trades.jsonl', {k: p.get(k) for k in ('nr', 'paar', 'arm', 'regel', 'mint', 'sym', 'mcap', 'liq', 'kosten', 'erloes', 'info')} |
                      dict(kauf=p['zeit'], verkauf=jetzt, gewinn=round(p['erloes'] - p['kosten'], 4), hoch=round(p.get('hoch', p['ek']) / p['ek'] - 1, 4), grund=' + '.join(p['gruende'])))
        s.speichern(); return True
    def wert(s, arm):
        """Offene Coins vorsichtig bewertet: letzter Preis minus 2 % geschaetzte Verkaufskosten."""
        a = s.z['arme'][arm]; return a['bar'] + sum(p['roh'] / 10 ** p['dez'] * p['preis'] * 0.98 for p in a['pos'])
