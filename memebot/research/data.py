"""Laedt die Rohdaten und baut saubere Tages-/Stunden-Panels."""
import glob, os, sys, numpy as np, pandas as pd
DATA = os.environ.get('MEME_DATA', os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'daten', 'perp'))
REF = ['BTC', 'ETH', 'SOL']
def load():
    K, F = {}, {}
    for p in sorted(glob.glob(f'{DATA}/*.pkl')):
        c = os.path.basename(p)[:-4]; k, f = pd.read_pickle(p)
        # Geloeschte Coins: Binance schreibt nach dem Delisting flache Null-Volumen-Kerzen weiter -> abschneiden
        last = k.index[k.qv > 0][-1]; k = k[:last]
        f = f.copy(); f.index = pd.DatetimeIndex(f.index).round('h'); f = f[~f.index.duplicated()]
        K[c], F[c] = k, f
    return K, F
def daily(K, F):
    C, O, H, L, V, FU = {}, {}, {}, {}, {}, {}
    for c, k in K.items():
        d = k.resample('1D').agg({'o': 'first', 'h': 'max', 'l': 'min', 'c': 'last', 'qv': 'sum'})
        C[c], O[c], H[c], L[c], V[c] = d.c, d.o, d.h, d.l, d.qv
        f = F[c].resample('1D').sum() if len(F[c]) else pd.Series(dtype=float)
        FU[c] = f.reindex(d.index)
    P = lambda x: pd.DataFrame(x)
    C = P(C); FU = P(FU).reindex(C.index)
    return C, P(O), P(H), P(L), P(V), FU
if __name__ == '__main__':
    K, F = load()
    rows = []
    for c, k in K.items():
        gap = k.index.to_series().diff().max(); r = k.c.pct_change().abs().max()
        rows.append((c, str(k.index[0])[:10], str(k.index[-1])[:10], len(k), gap, round(r, 2), round(k.c.iloc[-1] / k.c.iloc[0] - 1, 3), round(k.c.iloc[-1]/k.c.max()-1, 3), round(k.qv[-720:].sum() / 30 / 1e6, 1), round(F[c].sum(), 3), str(F[c].index[-1])[:10]))
    d = pd.DataFrame(rows, columns='coin start end bars maxgap max1hmove ret_since_list from_high qv_last30d_M fund_sum fund_end'.split())
    print(d.sort_values('ret_since_list').to_string())
    m = d[~d.coin.isin(REF)]
    print('Memes:', len(m), '| seit Listing im Minus:', (m.ret_since_list < 0).sum(), '| Median seit Listing:', m.ret_since_list.median(), '| geloescht:', (m.end < '2026-12-20').sum())
