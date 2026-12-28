"""Live-Daten: Jupiter (Coins + ausfuehrbare Angebote), PumpPortal (Graduierungen, neue Coins), DexScreener (bezahlte Profile), RugCheck, OKX."""
import json, threading, time, collections, requests
from config import SOL
class Netzfehler(Exception): pass
class KeineRoute(Exception): pass          # Coin nicht (mehr) handelbar
class Http:
    def __init__(s, abstand):
        s.s = requests.Session(); s.s.headers['User-Agent'] = 'paper-bot'; s.abstand = abstand; s.zuletzt = 0; s.anfragen = s.fehler = 0
    def get(s, url, versuche=3, **k):
        letzter = None
        for v in range(versuche):
            w = s.zuletzt + s.abstand - time.time()
            if w > 0: time.sleep(w)
            s.zuletzt = time.time(); s.anfragen += 1
            try: r = s.s.get(url, timeout=12, **k)
            except requests.RequestException as e: letzter = type(e).__name__; s.fehler += 1; time.sleep(1 + v); continue
            if r.status_code == 429:
                s.fehler += 1; letzter = '429'
                try: w = float(r.headers.get('x-ratelimit-reset', 0)) - time.time()
                except ValueError: w = 0
                time.sleep(min(max(w, 2), 15)); continue
            if r.status_code >= 500: s.fehler += 1; letzter = str(r.status_code); time.sleep(1 + v); continue
            return r
        raise Netzfehler(f'{url.split("?")[0]}: {letzter}')
class Jupiter:
    URL = 'https://lite-api.jup.ag/'
    def __init__(s): s.h = Http(1.6)
    def _j(s, p):
        r = s.h.get(s.URL + p)
        if r.status_code != 200: raise Netzfehler(f'{p.split("?")[0]}: {r.status_code}')
        return r.json()
    def coins(s, mints):
        mints = list(dict.fromkeys(mints)); aus = {}
        for i in range(0, len(mints), 100):
            for t in s._j('tokens/v2/search?query=' + ','.join(mints[i:i + 100])): aus[t['id']] = t
        return aus
    def liste(s, art, fenster='5m'): return s._j(f'tokens/v2/{art}/{fenster}?limit=100')
    def angebot(s, von, nach, menge):
        """Echtes, sofort ausfuehrbares Angebot inkl. Pool-Gebuehren und eigenem Preiseinfluss. Rueckgabe: Menge in kleinster Einheit."""
        r = s.h.get(f'{s.URL}swap/v1/quote?inputMint={von}&outputMint={nach}&amount={int(menge)}&slippageBps=1000')
        try: j = r.json()
        except ValueError: raise Netzfehler('Angebot: keine JSON-Antwort')
        if r.status_code == 200 and int(j.get('outAmount', 0)) > 0: return int(j['outAmount'])
        code = str(j.get('errorCode') or j.get('error') or '')
        if any(x in code.upper() for x in ('ROUTE', 'NOT_TRADABLE', 'NOT TRADABLE', 'CANNOT_COMPUTE', 'NO_ROUTES')) or r.status_code == 200: raise KeineRoute(code or 'leer')
        raise Netzfehler(f'Angebot {r.status_code}: {code[:80]}')
class Dex:
    def __init__(s): s.h = Http(1.1)
    def bezahlte_profile(s):
        aus = set()
        for p in ('token-profiles/latest/v1', 'token-boosts/latest/v1'):
            r = s.h.get('https://api.dexscreener.com/' + p)
            if r.status_code == 200: aus |= {x['tokenAddress'] for x in r.json() if x.get('chainId') == 'solana'}
        return aus
class RugCheck:
    def __init__(s): s.h = Http(1.0)
    def gefahren(s, mint):
        r = s.h.get(f'https://api.rugcheck.xyz/v1/tokens/{mint}/report/summary', versuche=2)
        if r.status_code != 200: raise Netzfehler(f'RugCheck {r.status_code}')
        return [x.get('name', '?') for x in (r.json().get('risks') or []) if x.get('level') == 'danger']
class PumpStrom(threading.Thread):
    """Hintergrund-Verbindung: meldet Graduierungen und neue Coins. Verbindet sich nach Abbruch selbst neu."""
    def __init__(s):
        super().__init__(daemon=True); s.grad = collections.OrderedDict(); s.neu = collections.OrderedDict(); s.lock = threading.Lock(); s.n = collections.Counter(); s.stopp = False; s.verbunden = False
    def nimm(s, j):
        m = j.get('mint'); art = j.get('txType')
        if not m: return
        with s.lock:
            z = s.neu if art == 'create' else s.grad if art in ('migrate', 'migration') else None
            if z is None: return
            z[m] = time.time(); s.n[art] += 1
            while len(z) > 3000: z.popitem(last=False)
    def run(s):
        from websockets.sync.client import connect
        while not s.stopp:
            try:
                with connect('wss://pumpportal.fun/api/data', open_timeout=15) as w:
                    for m in ('subscribeNewToken', 'subscribeMigration'): w.send(json.dumps({'method': m}))
                    s.verbunden = True
                    while not s.stopp:
                        try: s.nimm(json.loads(w.recv(timeout=90)))
                        except ValueError: continue
            except Exception as e: s.n['abbruch'] += 1; s.letzter = f'{type(e).__name__}'; s.verbunden = False; time.sleep(5)
    def kopie(s, welche):
        with s.lock: return dict(getattr(s, welche))
class Okx:
    def __init__(s): s.h = Http(0.12)
    def _d(s, p):
        r = s.h.get('https://www.okx.com' + p); j = r.json()
        if j.get('code') != '0': raise Netzfehler(f'OKX {p.split("?")[0]}: {j.get("msg", j.get("code"))}')
        return j['data']
    def coins(s): return {i['instId'].split('-')[0] for i in s._d('/api/v5/public/instruments?instType=SWAP') if i['settleCcy'] == 'USDT' and i['state'] == 'live'}
    def ticker(s): return {t['instId'].split('-')[0]: t for t in s._d('/api/v5/market/tickers?instType=SWAP') if t['instId'].endswith('-USDT-SWAP')}
    def kerzen(s, c, n=200):
        """Nur abgeschlossene UTC-Tageskerzen, alt -> neu: (ms, open, high, low, close, umsatz$)"""
        d = s._d(f'/api/v5/market/candles?instId={c}-USDT-SWAP&bar=1Dutc&limit={n}')
        return [(int(x[0]), *map(float, x[1:5]), float(x[7])) for x in d if x[8] == '1'][::-1]
    def funding(s, c, seit_ms): return sum(float(x['realizedRate']) for x in s._d(f'/api/v5/public/funding-rate-history?instId={c}-USDT-SWAP&limit=100') if int(x['fundingTime']) > seit_ms)
