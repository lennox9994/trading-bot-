#!/usr/bin/env python3
"""Memecoin-Paper-Bot. Start: python3 bot/bot.py            (laeuft, bis Strg+C)
                              python3 bot/bot.py --minuten 60   (laeuft 60 Minuten)
Kein Echtgeld: Es gibt keine Stelle im Programm, die eine Order oder Transaktion sendet."""
import argparse, json, os, random, signal, subprocess, sys, threading, time, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import *
from quellen import Jupiter, Dex, RugCheck, PumpStrom, Okx, Netzfehler, KeineRoute
from konto import Konten, anhaengen, schreibe
import regeln, gross
class Bot:
    def __init__(s, jup=None, dex=None, rug=None, strom=None, okx=None, ordner=None, warten=LATENZ, seed=None):
        s.jup, s.dex, s.rug, s.strom, s.okx = jup or Jupiter(), dex or Dex(), rug or RugCheck(), strom or PumpStrom(), okx or Okx()
        s.k = Konten(s.jup, ordner); s.warten = warten; s.zufall = random.Random(seed); s.sol = None; s.naechste = {}; s.profile = None; s.geprueft = {}; s.kurven_topf = {}; s.grad = {}; s.stopp = False; s.prof_zeit = {}; s.spiegel = None; s.upload = None
    def log(s, *a):
        """Coin-Namen stammen von Fremden: keine Steuerzeichen und keine GitHub-Befehle (::befehl::, ##[befehl]) ins Protokoll lassen."""
        t = ''.join(c if c.isprintable() else '?' for c in ' '.join(map(str, a))).replace('::', ': :').replace('##[', '# #['); print(time.strftime('%H:%M:%S', time.gmtime()), t, flush=True)
    def faellig(s, was, sek):
        if time.time() < s.naechste.get(was, 0): return False
        s.naechste[was] = time.time() + sek; return True
    def sicher(s, was, fn):
        """Ein Fehler in einem Teil haelt den Rest nicht an. Netzfehler werden gezaehlt, Programmfehler protokolliert."""
        try: return fn()
        except (Netzfehler, KeineRoute) as e: s.k.zaehle('netzfehler'); s.log('Netz', was, e)
        except Exception as e:
            s.k.zaehle('programmfehler'); s.log('FEHLER', was, type(e).__name__, e)
            anhaengen(f'{s.k.ord}/fehler.jsonl', dict(zeit=time.time(), was=was, spur=traceback.format_exc()[-2000:]))
    def merken(s, coins):
        """Zweite Quelle fuer Graduierungen neben PumpPortal: jeder irgendwo gesehene Coin mit frischem graduatedAt."""
        jetzt = time.time(); bis = FRISCH['alter_min'][1] * 60
        for t in coins:
            g = regeln.ts(t.get('graduatedAt')) if t.get('launchpad') == 'pump.fun' else None
            if g and jetzt - g <= bis: s.grad[t['id']] = g
        for m in [m for m, g in s.grad.items() if jetzt - g > bis]: del s.grad[m]
    # ---- offene Positionen
    def positionen(s):
        alle = [p for a in s.k.z['arme'].values() for p in a['pos']]; T = s.jup.coins([SOL] + [p['mint'] for p in alle])
        if SOL in T: s.sol = T[SOL]['usdPrice']
        if not s.sol: return
        jetzt = time.time()
        for p in alle:
            t = T.get(p['mint'])
            if not t or not t.get('usdPrice'): continue
            p['preis'] = t['usdPrice']; p['kurve'] = t.get('launchpad') == 'pump.fun' and not t.get('graduatedAt'); x = regeln.ausstieg(p, t, jetzt)
            if x and s.sicher('Verkauf', lambda: s.k.verkaufen(p, x[0], x[1], s.sol)):
                if p['roh'] <= 0: s.log(f"VERKAUF {p['arm']:9s} {p['sym'][:12]:12s} {p['erloes']-p['kosten']:+7.2f}$ {'+'.join(p['gruende'])}")
    def paar_kaufen(s, arm, t, topf, info):
        """Kauft den Signal-Coin und zur selben Zeit einen Zufalls-Coin aus demselben Topf."""
        p = s.k.kaufen(arm, arm, t, s.sol, warten=s.warten, info=info)
        if not p: return None
        s.log(f"KAUF    {arm:9s} {p['sym'][:12]:12s} Mcap {p['mcap']:>11,}$ {info}")
        z = arm + '_z'; rest = [x for x in topf if x['id'] != t['id'] and s.k.frei(z, x['id'])]; s.zufall.shuffle(rest)
        for x in rest[:5]:
            q = s.k.kaufen(z, arm, x, s.sol, paar=p['nr'], warten=s.warten, info=dict(topf=len(rest)))
            if q: s.log(f"KAUF    {z:9s} {q['sym'][:12]:12s} Mcap {q['mcap']:>11,}$ (Zufall aus {len(rest)})"); break
        else: s.k.zaehle('ohne_zwilling_' + arm)
        return p
    # ---- Suche
    def welle(s):
        L = {t['id']: t for a in ('toptrending', 'toptraded') for t in s.jup.liste(a)}; s.merken(L.values()); topf = [t for t in L.values() if regeln.welle_topf(t)]; s.k.z['zaehler']['welle_topf'] = len(topf)
        for t in topf:
            if regeln.welle_signal(t) and s.k.frei('welle', t['id']):
                s.paar_kaufen('welle', t, topf, dict(beschl=round(regeln.beschleunigung(t), 1), kaufquote=round(regeln.kaufquote(t), 2)))
    def frisch(s):
        von, bis = FRISCH['alter_min']; jetzt = time.time()
        jung = [m for m, z in (s.strom.kopie('grad') | s.grad).items() if von * 60 <= jetzt - z <= bis * 60]
        if not jung: return
        T = s.jup.coins(jung[-200:]); topf = [t for t in T.values() if t.get('usdPrice') and regeln.f(t, 'liquidity') >= FRISCH['liq']]; s.k.z['zaehler']['frisch_topf'] = len(topf)
        for t in topf:
            if not s.k.frei('frisch', t['id']) or regeln.frisch_maengel(t, [], TICKET): continue
            letzte, gef = s.geprueft.get(t['id'], (0, None))
            if jetzt - letzte > 600: gef = s.rug.gefahren(t['id']); s.geprueft[t['id']] = (jetzt, gef)
            if gef: continue
            s.paar_kaufen('frisch', t, topf, dict(halter=t.get('holderCount'), top=round(t['audit']['topHoldersPercentage'], 1), kaufquote=round(regeln.kaufquote(t), 2)))
    def kurve(s):
        P = s.dex.bezahlte_profile(); neu = P - s.profile if s.profile is not None else set(); s.profile = (s.profile or set()) | P
        jetzt = time.time(); s.prof_zeit.update(dict.fromkeys(P, jetzt)); frische = [m for m, z in s.strom.kopie('neu').items() if jetzt - z <= KURVE['alter_max_min'] * 60]
        probe = set(s.zufall.sample(frische, min(100 - min(len(neu), 60), len(frische)))) | {m for m in s.kurven_topf}
        T = s.jup.coins(list(neu)[:60] + list(probe)[:140]); s.merken(T.values()); s.kurven_topf = {i: t for i, t in T.items() if regeln.kurve_topf(t)}; topf = [t for t in s.kurven_topf.values() if t['id'] not in s.profile]; s.k.z['zaehler']['kurve_topf'] = len(topf)
        for m in neu:
            if m in s.kurven_topf: s.paar_kaufen('kurve', s.kurven_topf[m], topf, dict(profil=True))
    def grosse(s):
        g = gross.zustand(s.k.z)
        if gross.faellig(g, time.time()):
            g = gross.lauf(s.okx, s.k.z, s.k.ord); s.log('GROSS   Ampel', 'gruen' if g['ampel'] else 'rot', 'Topf', g['topf'], 'Ziel', g['ziel'])
        else: gross.bewerten(g, s.okx.ticker())
    def verlauf(s):
        anhaengen(f'{s.k.ord}/verlauf.jsonl', dict(zeit=round(time.time()), **{a: round(s.k.wert(a), 2) for a in ARME}, gross=round(s.k.z.get('gross', {}).get('wert', START), 2), btc=round(s.k.z.get('gross', {}).get('btc', START), 2)))
        s.k.speichern(); s.vorrat_sichern(); import dashboard; dashboard.bauen(s.k.ord)
    # ---- Neustart und Sicherung
    def vorrat_sichern(s):
        """Junge Coins, Graduierungen und bekannte Profile ueberstehen so einen Neustart. Sonst fehlten nach jedem Wechsel bis zu 2 Stunden Kandidaten."""
        j = time.time(); jung = lambda d, sek: {m: round(z) for m, z in d.items() if j - z <= sek}
        schreibe(f'{s.k.ord}/vorrat.json', dict(zeit=j, neu=jung(s.strom.kopie('neu'), KURVE['alter_max_min'] * 60), grad=jung(s.strom.kopie('grad') | s.grad, FRISCH['alter_min'][1] * 60), profile=jung(s.prof_zeit, 86400)))
    def vorrat_laden(s):
        j = time.time()
        if s.k.z.get('zuletzt'): s.k.z['pause'] = s.k.z.get('pause', 0) + j - s.k.z['zuletzt']
        try: v = json.load(open(f'{s.k.ord}/vorrat.json'))
        except (OSError, ValueError): return
        with s.strom.lock: s.strom.neu.update(v['neu']); s.strom.grad.update(v['grad'])
        if j - v['zeit'] <= 600: s.prof_zeit = v['profile']; s.profile = set(v['profile'])        # nach laengerer Pause neu anfangen, sonst gaelten alte Profile als neu
    def sichern(s):
        """Kopiert den Stand zwischen zwei Durchlaeufen und laedt ihn nebenher hoch."""
        if s.upload and s.upload.is_alive(): return
        import spiegel; s.k.speichern(); spiegel.kopieren(s.k.ord, s.spiegel)
        def hoch():
            try: spiegel.hochladen(s.spiegel)
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e: s.k.zaehle('upload_fehler'); s.log('Upload fehlgeschlagen', (getattr(e, 'stderr', '') or str(e))[-300:])
        s.upload = threading.Thread(target=hoch, daemon=True); s.upload.start()
    def runde(s):
        s.sicher('Positionen', s.positionen)
        if s.sol:
            if s.faellig('welle', 45): s.sicher('Welle', s.welle)
            if s.faellig('frisch', 45): s.sicher('Frisch', s.frisch)
            if s.faellig('kurve', 45): s.sicher('Kurve', s.kurve)
        if s.faellig('gross', 300): s.sicher('Gross', s.grosse)
        if s.faellig('verlauf', 120): s.sicher('Verlauf', s.verlauf)
        s.k.z['zuletzt'] = time.time(); s.k.z['strom'] = dict(s.strom.n) | dict(jung=len(s.grad)); s.k.speichern()
        if s.spiegel and s.faellig('spiegel', SPIEGEL_MIN * 60): s.sicher('Sichern', s.sichern)
    def laufen(s, minuten=None):
        ende = time.time() + minuten * 60 if minuten else None; s.vorrat_laden(); s.strom.start(); s.log('Papierhandel gestartet. Kein Echtgeld. Daten:', s.k.ord)
        while not s.stopp and (not ende or time.time() < ende):
            t = time.time(); s.runde(); time.sleep(max(0.5, TAKT - (time.time() - t)))
        s.strom.stopp = True; s.sicher('Verlauf', s.verlauf); s.k.speichern()
        if s.upload: s.upload.join(300)
        s.log('Beendet, alles gespeichert.')
if __name__ == '__main__':
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument('--minuten', type=float); a.add_argument('--spiegel', help='Git-Ordner, in den der Stand regelmaessig hochgeladen wird'); x = a.parse_args()
    b = Bot(); b.spiegel = x.spiegel; halt = lambda *_: setattr(b, 'stopp', True); signal.signal(signal.SIGINT, halt); signal.signal(signal.SIGTERM, halt); b.laufen(x.minuten)
