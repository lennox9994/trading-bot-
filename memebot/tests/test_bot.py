import json, os, re, sys, time, types
import pytest
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [R + '/bot', R + '/research']
import config, konto, regeln, gross, bot as botmod
from config import *
from quellen import KeineRoute, Netzfehler, PumpStrom
JETZT = time.time(); ISO = lambda s: time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(s))
def coin(id='A', preis=1e-5, **k):
    t = dict(id=id, symbol=id, decimals=6, launchpad='pump.fun', usdPrice=preis, mcap=5e6, liquidity=1e5, holderCount=500, createdAt=ISO(JETZT - 1800), firstPool=dict(createdAt=ISO(JETZT - 1800)),
             stats5m=dict(buyVolume=6000, sellVolume=2000, numBuys=70, numSells=30), stats1h=dict(buyVolume=12000, sellVolume=8000, numBuys=200, numSells=180),
             audit=dict(mintAuthorityDisabled=True, freezeAuthorityDisabled=True, topHoldersPercentage=18, devBalancePercentage=1, devMints=1)); t.update(k); return t
class Jup:
    """Falscher Markt: Kurs je Coin frei setzbar, 1 % Abschlag je Seite, Ausfaelle schaltbar."""
    def __init__(s, *c): s.c = {x['id']: x for x in c}; s.c[SOL] = dict(id=SOL, usdPrice=100.0); s.tot = set(); s.netz = False
    def coins(s, m): return {x: s.c[x] for x in m if x in s.c}
    def liste(s, art, fenster='5m'): return [x for i, x in s.c.items() if i != SOL]
    def angebot(s, von, nach, menge):
        if s.netz: raise Netzfehler('weg')
        if von in s.tot or nach in s.tot: raise KeineRoute('NO_ROUTES')
        if von == SOL: return int(menge / 1e9 * 100 / s.c[nach]['usdPrice'] * .99 * 1e6)
        return int(menge / 1e6 * s.c[von]['usdPrice'] / 100 * .99 * 1e9)
def pos(regel, preis=1.0, alter_h=0, **k): return dict(regel=regel, ek=preis, zeit=JETZT - alter_h * 3600, liq=1e5, **k)
# ---------- Sicherheit
def test_kein_echtgeld_code():
    q = ''.join(open(f'{R}/bot/{f}').read() for f in os.listdir(R + '/bot') if f.endswith('.py'))
    for wort in ('private_key', 'secret_key', 'Keypair', 'sendTransaction', 'signTransaction', 'swapTransaction', 'mnemonic', '.post(', '/swap/v1/swap', 'solders', 'solana.rpc'): assert wort not in q, wort
    assert set(re.findall(r'https?://([\w.-]+)|wss://([\w.-]+)', q)) <= {(h, '') for h in ('lite-api.jup.ag', 'api.dexscreener.com', 'api.rugcheck.xyz', 'www.okx.com', 'dexscreener.com', 'fonts.googleapis.com', 'www.w3.org')} | {('', 'pumpportal.fun')}
# ---------- Einstieg
def test_welle():
    assert regeln.beschleunigung(coin()) == pytest.approx(4.8); assert regeln.welle_signal(coin())
    assert not regeln.welle_signal(coin(mcap=1.9e6)); assert not regeln.welle_signal(coin(mcap=101e6)); assert not regeln.welle_signal(coin(launchpad=None))
    assert not regeln.welle_signal(coin(stats5m=dict(buyVolume=6000, sellVolume=2000, numBuys=50, numSells=50))); assert not regeln.welle_signal(coin(stats1h=dict(buyVolume=30000, sellVolume=8000)))
    assert not regeln.welle_signal(coin(stats1h={}))
@pytest.mark.parametrize('aend,wort', [({'mintAuthorityDisabled': False}, 'Nachpraegen'), ({'mintAuthorityDisabled': None}, 'Nachpraegen'), ({'freezeAuthorityDisabled': False}, 'Einfrieren'), ({'topHoldersPercentage': 31}, 'Halter'), ({'topHoldersPercentage': None}, 'Halter'), ({'devBalancePercentage': 6}, 'Entwickler'), ({'devMints': 40}, 'Serien')])
def test_frisch_filter_audit(aend, wort):
    t = coin(); t['audit'].update(aend); assert any(wort in m for m in regeln.frisch_maengel(t, [], 25))
def test_frisch_filter_pool():
    assert regeln.frisch_maengel(coin(), [], 25) == []; assert regeln.frisch_maengel(coin(), ['Rugged'], 25); assert regeln.frisch_maengel(coin(liquidity=7900), [], 25); assert regeln.frisch_maengel(coin(), [], 2000)
    assert regeln.frisch_maengel(coin(holderCount=10), [], 25); assert regeln.frisch_maengel(coin(stats5m=dict(numBuys=50, numSells=2)), [], 25); assert regeln.frisch_maengel(coin(audit=None), [], 25)
def test_kurve():
    assert regeln.kurve_topf(coin(mcap=9000)); assert not regeln.kurve_topf(coin(mcap=30000)); assert not regeln.kurve_topf(coin(mcap=9000, graduatedAt='2026-12-28T00:00:00Z')); assert not regeln.kurve_topf(coin(mcap=9000), JETZT + 3 * 3600)
# ---------- Ausstieg
def test_ausstieg_welle():
    a = lambda p, k, j=JETZT: regeln.ausstieg(p, coin(preis=k), j)
    assert a(pos('welle'), .95) is None; assert a(pos('welle'), .88)[1] == 'Stop'; p = pos('welle'); assert a(p, 1.5) is None; assert a(p, 1.2) is None; assert a(p, 1.12)[1] == 'Nachzieh-Stop'; assert a(pos('welle', alter_h=25), 1.0)[1] == 'Zeit'; assert a(pos('welle'), 0) is None
def test_ausstieg_frisch():
    a = lambda p, k, **t: regeln.ausstieg(p, coin(preis=k, **t), JETZT); p = pos('frisch')
    assert a(p, 2.1) == (0.5, 'Gewinn +100%'); p['stufe'] = 1; assert a(p, 3.1) == (0.5, 'Gewinn +200%'); p['stufe'] = 2; assert a(p, 5.0) is None; assert a(p, 3.4) == (1.0, 'Nachzieh-Stop')
    assert a(pos('frisch'), .64)[1] == 'Stop'; assert a(pos('frisch'), 1.1, liquidity=5.9e4)[1] == 'Liquiditaet weg'; assert a(pos('frisch', alter_h=6.1), 1.1)[1] == 'Zeit'; assert a(pos('frisch', alter_h=6.1), 1.3) is None
def test_ausstieg_kurve():
    assert regeln.ausstieg(pos('kurve'), coin(preis=3, graduatedAt='x'), JETZT)[1] == 'Bonding geschafft'; assert regeln.ausstieg(pos('kurve', alter_h=.21), coin(preis=1), JETZT)[1] == 'Zeit'; assert regeln.ausstieg(pos('kurve'), coin(preis=.5), JETZT)[1] == 'Stop'
# ---------- Konto
def test_buchhaltung(tmp_path):
    t = coin(preis=1e-5); J = Jup(t); k = konto.Konten(J, str(tmp_path)); p = k.kaufen('frisch', 'frisch', t, 100.0, warten=0); a = k.z['arme']['frisch']
    assert a['bar'] == pytest.approx(1000 - 25 - .1); assert p['ek'] == pytest.approx(1e-5 / .99, rel=1e-4); assert k.kaufen('frisch', 'frisch', t, 100.0, warten=0) is None      # Sperre
    t['usdPrice'] = 2.1e-5; assert k.verkaufen(p, .5, 'halb', 100.0); assert len(a['pos']) == 1; assert k.verkaufen(p, 1.0, 'Rest', 100.0); assert a['pos'] == []
    z = konto.zeilen(f'{tmp_path}/trades.jsonl'); assert len(z) == 1; brutto = 25 * .99 * 2.1 * .99; assert z[0]['gewinn'] == pytest.approx(brutto - .2 - 25.1, abs=.01); assert a['bar'] == pytest.approx(1000 + z[0]['gewinn'], abs=.001); assert z[0]['grund'] == 'halb + Rest'
def test_rug_und_netzfehler(tmp_path):
    t = coin(); J = Jup(t); k = konto.Konten(J, str(tmp_path)); p = k.kaufen('welle', 'welle', t, 100.0, warten=0); J.netz = True
    for i in range(9):
        with pytest.raises(Netzfehler): k.verkaufen(p, 1.0, 'Stop', 100.0, JETZT + i * 60)
    assert len(k.z['arme']['welle']['pos']) == 1; J.netz = False; J.tot = {'A'}                              # Netz weg ist kein Totalverlust
    for i in range(6): k.verkaufen(p, 1.0, 'Stop', 100.0, JETZT + i * 90)
    assert len(k.z['arme']['welle']['pos']) == 1; assert k.verkaufen(p, 1.0, 'Stop', 100.0, JETZT + 610)      # 10 Minuten ohne Route = wertlos
    z = konto.zeilen(f'{tmp_path}/trades.jsonl'); assert z[0]['gewinn'] == pytest.approx(-25.1); assert 'Unverkaeuflich' in z[0]['grund']
def test_leere_kurve_ist_kein_totalverlust(tmp_path):
    t = coin(mcap=9000, stats1h={}); J = Jup(t); b = machen(tmp_path, J); b.positionen(); b.k.kaufen('kurve', 'kurve', t, 100.0, warten=0); t['usdPrice'] = 5e-6; J.tot = {'A'}; b.positionen(); z = konto.zeilen(f'{tmp_path}/trades.jsonl')
    assert z[0]['gewinn'] == pytest.approx(25 * .99 * .5 * .9875 - .1 - 25.1, abs=.01); assert z[0]['grund'] == 'Stop (Kurve leer)'
def test_neustart_und_kaputte_zeile(tmp_path):
    t = coin(); J = Jup(t); k = konto.Konten(J, str(tmp_path)); k.kaufen('welle', 'welle', t, 100.0, warten=0); k2 = konto.Konten(J, str(tmp_path)); assert k2.z['arme'] == k.z['arme']; assert not k2.frei('welle', 'A'); assert k2.frei('welle_z', 'A')
    open(f'{tmp_path}/x.jsonl', 'w').write('{"a":1}\n{"a":'); assert konto.zeilen(f'{tmp_path}/x.jsonl') == [{'a': 1}]
def test_kein_minus(tmp_path):
    J = Jup(*[coin(f'C{i}') for i in range(60)]); k = konto.Konten(J, str(tmp_path)); n = sum(bool(k.kaufen('welle', 'welle', J.c[f'C{i}'], 100.0, warten=0)) for i in range(60)); assert n == MAX_POS; assert k.z['arme']['welle']['bar'] >= 0
# ---------- Gesamtlauf mit falschem Markt
class Strom:
    n = {}; stopp = False
    def __init__(s, g=(), n=()): s.g, s.w = {m: JETZT - 600 for m in g}, {m: JETZT - 600 for m in n}
    def kopie(s, w): return s.g if w == 'grad' else s.w
    def start(s): pass
def machen(tmp_path, J, strom=None, profile=(), rug=lambda m: []):
    P = [set(), set(profile)]; dex = types.SimpleNamespace(bezahlte_profile=lambda: P.pop(0) if len(P) > 1 else P[0]); return botmod.Bot(J, dex, types.SimpleNamespace(gefahren=rug), strom or Strom(), types.SimpleNamespace(), str(tmp_path), warten=0, seed=1)
def test_paare_welle(tmp_path):
    ruhig = dict(stats1h=dict(buyVolume=50000, sellVolume=40000)); J = Jup(coin('SIG'), *[coin(f'R{i}', **ruhig) for i in range(4)]); b = machen(tmp_path, J); b.positionen(); b.welle(); A = b.k.z['arme']
    assert [p['mint'] for p in A['welle']['pos']] == ['SIG']; assert len(A['welle_z']['pos']) == 1; assert A['welle_z']['pos'][0]['mint'].startswith('R'); assert A['welle_z']['pos'][0]['paar'] == A['welle']['pos'][0]['nr']
    b.welle(); assert len(A['welle']['pos']) == 1                                                             # kein Doppelkauf
    J.c['SIG']['usdPrice'] = 8e-6; b.positionen(); assert A['welle']['pos'] == []; assert konto.zeilen(f'{tmp_path}/trades.jsonl')[0]['grund'] == 'Stop'
def test_paare_frisch_und_rugcheck(tmp_path):
    schlecht = coin('X1', holderCount=5); J = Jup(coin('GUT'), coin('RUG'), schlecht); b = machen(tmp_path, J, Strom(g=['GUT', 'RUG', 'X1']), rug=lambda m: ['Rugged'] if m == 'RUG' else []); b.positionen(); b.frisch(); A = b.k.z['arme']
    assert [p['mint'] for p in A['frisch']['pos']] == ['GUT']; assert A['frisch_z']['pos'][0]['mint'] in ('RUG', 'X1')
def test_graduierung_aus_zweiter_quelle(tmp_path):
    J = Jup(coin('NEU', graduatedAt=ISO(JETZT - 900)), coin('ALT', graduatedAt=ISO(JETZT - 9000)), coin('RAY', launchpad='x', graduatedAt=ISO(JETZT - 900))); b = machen(tmp_path, J); b.positionen(); b.merken(J.liste('x')); assert list(b.grad) == ['NEU']; b.frisch(); assert [p['mint'] for p in b.k.z['arme']['frisch']['pos']] == ['NEU']
def test_paare_kurve(tmp_path):
    J = Jup(coin('PRO', mcap=9000), coin('ALT', mcap=9000), *[coin(f'N{i}', mcap=8000) for i in range(3)]); b = machen(tmp_path, J, Strom(n=['N0', 'N1', 'N2']), profile=['PRO']); b.positionen(); b.kurve(); assert b.k.z['arme']['kurve']['pos'] == []; b.kurve(); A = b.k.z['arme']
    assert [p['mint'] for p in A['kurve']['pos']] == ['PRO']; assert A['kurve_z']['pos'][0]['mint'] in ('N0', 'N1', 'N2')
def test_fehler_stoppt_nicht(tmp_path):
    J = Jup(coin()); b = machen(tmp_path, J); b.welle = lambda: 1 / 0; b.grosse = lambda: None; b.runde(); assert b.k.z['zaehler']['programmfehler'] == 1; assert os.path.exists(f'{tmp_path}/zustand.json'); J.netz = True; b.runde()
def test_strom_nachrichten():
    s = PumpStrom(); [s.nimm(x) for x in ({'message': 'ok'}, {'mint': 'a', 'txType': 'create'}, {'mint': 'b', 'txType': 'migrate'}, {'mint': 'c', 'txType': 'buy'})]; assert list(s.kopie('neu')) == ['a'] and list(s.kopie('grad')) == ['b']
# ---------- Auswertung und Dashboard
import auswertung, dashboard
def handel(arm, r, i, start, paar=None): return dict(nr=i, paar=paar or i, arm=arm, regel='welle', mint='So11111111111111111111111111111111111111112', sym='<script>alert(1)</script>', mcap=1, liq=1, kosten=25.0, erloes=25 * (1 + r), gewinn=25 * r, info={}, kauf=start + i * 3 * 3600, verkauf=start + i * 3 * 3600 + 60, hoch=0, grund='Stop')
def serie(mittel_s, mittel_z, n, tage):
    import random; r = random.Random(4); start = JETZT - tage * 86400; return start, [handel(a, r.gauss(m, .2), i, start, paar=i) for i in range(n) for a, m in (('welle', mittel_s), ('welle_z', mittel_z))]
@pytest.mark.parametrize('s,z,n,tage,soll', [(.10, 0, 300, 40, 'bestanden'), (.10, .10, 300, 40, 'kein Vorteil'), (0, -.1, 300, 40, 'kein Vorteil'), (-.10, 0, 300, 40, 'verliert'), (.10, 0, 100, 40, 'zu frueh'), (.10, 0, 300, 20, 'zu frueh'), (-.10, 0, 60, 5, 'verliert')])
def test_urteil(s, z, n, tage, soll): start, T = serie(s, z, n, tage); a = auswertung.arm(T, 'welle', start, JETZT); assert a['urteil'] == soll; assert a['paare'] == n
def test_drei_gluecksgriffe_reichen_nicht():
    start, T = serie(.0, -.3, 300, 40); T = [t | (dict(gewinn=25 * 60.0) if t['arm'] == 'welle' and t['nr'] in (5, 100, 200) else dict(gewinn=t['gewinn'] - 1) if t['arm'] == 'welle' else {}) for t in T]; assert auswertung.arm(T, 'welle', start, JETZT)['urteil'] != 'bestanden'
def test_dashboard_maskiert_fremde_namen(tmp_path):
    J = Jup(coin(symbol='</script><img src=x onerror=alert(1)>')); b = machen(tmp_path, J); b.positionen(); b.welle(); konto.anhaengen(f'{tmp_path}/trades.jsonl', handel('welle', .1, 1, JETZT)); b.verlauf(); h = open(f'{tmp_path}/dashboard.html').read()
    assert '<img' not in h and '<script>alert' not in h; assert '&lt;img' in h; assert '{{' not in h
# ---------- GitHub-Betrieb
def test_vorrat_uebersteht_neustart(tmp_path):
    b = machen(tmp_path, Jup(coin()), PumpStrom()); b.strom.neu.update(jung=JETZT - 60, alt=JETZT - 9000); b.grad['G'] = JETZT - 300; b.profile = {'P'}; b.prof_zeit = {'P': JETZT}; b.k.z['zuletzt'] = JETZT - 90; b.k.speichern(); b.vorrat_sichern()
    c = machen(tmp_path, Jup(coin()), PumpStrom()); c.vorrat_laden(); assert set(c.strom.neu) == {'jung'}; assert set(c.strom.grad) == {'G'}; assert c.profile == {'P'}; assert c.k.z['pause'] == pytest.approx(90, abs=5)
    v = json.load(open(f'{tmp_path}/vorrat.json')); v['zeit'] -= 3600; json.dump(v, open(f'{tmp_path}/vorrat.json', 'w')); d = machen(tmp_path, Jup(coin()), PumpStrom()); d.vorrat_laden(); assert d.profile is None and 'jung' in d.strom.neu
def test_protokoll_ohne_github_befehle(tmp_path, capsys):
    machen(tmp_path, Jup(coin())).log('KAUF', 'X\n::add-mask::a ##[error]b\r'); z = capsys.readouterr().out; assert z.count('\n') == 1 and '::' not in z and '##[' not in z
def test_spiegel_und_statusseite(tmp_path):
    import subprocess, spiegel
    g = lambda *a: subprocess.run(['git', *map(str, a)], check=True, capture_output=True, text=True).stdout.strip(); fern, d, w1, w2 = (tmp_path / n for n in ('fern', 'daten', 'w1', 'w2')); g('init', '-q', '--bare', '-b', 'z', fern); g('clone', '-q', fern, w1)
    g('-C', w1, '-c', 'user.name=a', '-c', 'user.email=a@b', 'commit', '-q', '--allow-empty', '-m', 'Anfang'); g('-C', w1, 'push', '-q', 'origin', 'HEAD:z'); g('clone', '-q', fern, w2)
    with pytest.raises(FileNotFoundError): spiegel.kopieren(str(d), str(w1))
    t = coin('B' * 40, symbol='<img src=x>|[a](http://b)@c'); b = machen(d, Jup(t)); b.positionen(); b.k.kaufen('welle', 'welle', t, 100.0, warten=0); b.verlauf(); b.verlauf()
    for lauf, n in ((1, 2), (1, 2), (2, 3)): spiegel.kopieren(str(d), str(w1)); spiegel.hochladen(str(w1), lauf); assert g('-C', fern, 'rev-list', '--count', 'z') == str(n)
    r = g('-C', fern, 'show', 'z:README.md'); assert '<img src=x>' not in r and '](http://b)' not in r and 'Volumen-Welle' in r; assert '<svg' in g('-C', fern, 'show', 'z:bilder/welle-hell.svg')
    spiegel.kopieren(str(d), str(w2))
    with pytest.raises(subprocess.CalledProcessError): spiegel.hochladen(str(w2), 3)      # zweiter Bot darf fremden Stand nicht ueberschreiben
