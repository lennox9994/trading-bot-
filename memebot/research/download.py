"""Stuendliche Kerzen + echte Funding-Raten fuer Memecoin-Perps von Binance (inkl. geloeschter Coins)."""
import io, re, sys, zipfile, requests, os
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
S3 = 'https://s3-ap-northeast-1.amazonaws.com/data.binance.vision'
DL = 'https://data.binance.vision/'
# Auswahl NUR nach "ist ein Memecoin", nicht nach Kursverlauf. Tote Coins sind bewusst drin.
MEMES = """DOGE 1000SHIB 1000PEPE TRUMP SPX PENGU 1000BONK 1000FLOKI USELESS WIF B FARTCOIN BAN BANANAS31 1000CHEEMS
MELANIA 1MBABYDOGE TURBO BOME TOSHI MEME MUBARAK BRETT MEW MOODENG POPCAT ZEREBRO PEOPLE 1000000MOG GIGGLE NEIRO NEIROETH
DEGEN PNUT DOGS ANIME PIPPIN GOAT TST 4 GRIFFAIN 1000CAT TUT KOMA VINE CHILLGUY ACT SIREN PONKE SLERF BULLA MYRO 1000RATS
1000WHY HIPPO AI16Z BROCCOLI714 BROCCOLIF3B JELLYJELLY 1000000BOB BOB MARSCOIN ORDI 1000SATS NOT HMSTR""".split()
REF = ['BTC', 'ETH', 'SOL']
s = requests.Session()
s.mount('https://', requests.adapters.HTTPAdapter(pool_maxsize=48, max_retries=3))
def keys(prefix):
    out, m = [], ''
    while True:
        r = s.get(S3, params={'prefix': prefix, 'marker': m}, timeout=60).text
        k = re.findall(r'<Key>([^<]+\.zip)</Key>', r); out += k
        if '<IsTruncated>true' in r and k: m = k[-1]
        else: return out
def get(k):
    z = zipfile.ZipFile(io.BytesIO(s.get(DL + k, timeout=60).content))
    raw = z.read(z.namelist()[0]).decode()
    hdr = 0 if not raw[0].isdigit() else None
    return pd.read_csv(io.StringIO(raw), header=hdr)
def one(c):
    p = f'{OUT}/{c}.pkl'
    if os.path.exists(p): return c, 'cached'
    sym = c + 'USDT'
    mk = keys(f'data/futures/um/monthly/klines/{sym}/1h/')
    dk = [k for k in keys(f'data/futures/um/daily/klines/{sym}/1h/{sym}-1h-2026-12') ]
    fk = keys(f'data/futures/um/monthly/fundingRate/{sym}/')
    ks = mk + dk
    if not ks: return c, 'NO DATA'
    with ThreadPoolExecutor(6) as ex: k = list(ex.map(get, ks)); f = list(ex.map(get, fk))
    for d in k: d.columns = range(d.shape[1])
    k = pd.concat(k)[[0, 1, 2, 3, 4, 7]]; k.columns = ['t', 'o', 'h', 'l', 'c', 'qv']
    k['t'] = pd.to_datetime(k.t.astype('int64'), unit='ms'); k = k.drop_duplicates('t').set_index('t').sort_index().astype(float)
    fr = pd.Series(dtype=float)
    if f:
        for d in f: d.columns = range(d.shape[1])
        f = pd.concat(f); fr = pd.Series(f[2].astype(float).values, index=pd.to_datetime(f[0].astype('int64'), unit='ms').dt.round('h').values).sort_index()
        fr = fr[~fr.index.duplicated()]
    pd.to_pickle((k, fr), p)
    return c, f'{len(k)} bars {k.index[0]:%Y-%m-%d}..{k.index[-1]:%Y-%m-%d} funding={len(fr)}'
if __name__ == '__main__':
    with ThreadPoolExecutor(8) as ex:
        for r in ex.map(one, REF + MEMES): print(*r, flush=True)
