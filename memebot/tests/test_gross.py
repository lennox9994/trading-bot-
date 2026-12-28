import os, sys, time, types
import numpy as np, pandas as pd, pytest
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [R + '/bot', R + '/research']
import gross; from config import START; from signal_gross import gewichte
def markt(seed, n=260, k=12):
    r = np.random.default_rng(seed); i = pd.date_range('2025-01-01', periods=n); c = [f'M{j}' for j in range(k)]; C = pd.DataFrame(np.exp(np.cumsum(r.standard_t(3, (n, k)) * .05, axis=0)), i, c); V = pd.DataFrame(np.exp(r.normal(17, 1, (n, k))), i, c); C.iloc[:60, 0] = np.nan; V.iloc[:60, 0] = np.nan; return C, V
def einzeln(C, V):
    """Dieselben Regeln, stur Tag fuer Tag und Coin fuer Coin nachgerechnet (ohne pandas-Tricks)."""
    n, k = C.shape; c, v = C.values, V.values; lr = np.full((n, k), np.nan); lr[1:] = np.log(c[1:] / c[:-1]); idx = np.zeros(n); elig = np.zeros((n, k), bool); ziel = np.zeros((n, k)); zust = {(j, w): 0.0 for j in range(k) for w in (10, 20, 30)}; kl = np.zeros((n, k), bool)
    for t in range(n):
        for j in range(k):
            f = v[max(0, t - 19):t + 1, j]; f = f[~np.isnan(f)]; elig[t, j] = len(f) >= 5 and np.median(f) > 5e6 and np.sum(~np.isnan(c[:t + 1, j])) > 20
        x = lr[t][elig[t] & ~np.isnan(lr[t])]; idx[t] = (idx[t - 1] if t else 0) + (x.mean() if len(x) else 0); up = t >= 29 and idx[t] > idx[t - 29:t + 1].mean(); N = max(elig[t].sum(), 4)
        for j in range(k):
            T = 0
            for w in (10, 20, 30):
                f = c[max(0, t - w + 1):t + 1, j]
                if len(f) == w and not np.isnan(f).any():
                    if c[t, j] >= f.max(): zust[j, w] = 1.0
                    if c[t, j] < (f.max() + f.min()) / 2: zust[j, w] = 0.0
                T += zust[j, w] / 3
            f = v[t - 20:t, j] if t >= 20 else np.array([np.nan]); kl[t, j] = elig[t, j] and not np.isnan(f).any() and v[t, j] / np.median(f) > 3 and lr[t, j] > .10; K = float(kl[max(0, t - 4):t + 1, j].any())
            ziel[t, j] = (T * .5 + K * .75) * up if elig[t, j] else 0
        ziel[t] /= np.sqrt(N)
    vol = (pd.DataFrame(lr).ewm(halflife=15, min_periods=10).std() * np.sqrt(365)).values; return ziel * .4 / np.maximum(vol, .4)
@pytest.mark.parametrize('seed', [1, 2, 3])
def test_regeln_unabhaengig_nachgerechnet(seed):
    C, V = markt(seed); W, _ = gewichte(C, V); e = np.nan_to_num(einzeln(C, V)); assert (W.values[40:] > 0).any(); np.testing.assert_allclose(np.nan_to_num(W.values)[40:], e[40:], atol=1e-10)
def test_gleich_wie_eingefroren():
    from strategy_frozen import weights
    C, V = markt(7); C[['BTC', 'ETH', 'SOL']] = 1.0; V[['BTC', 'ETH', 'SOL']] = 1e9; lr = np.log(C).diff()
    m = types.SimpleNamespace(C=C, V=V, memes=[c for c in C if c[0] == 'M'], lr=lr, vol=lr.ewm(halflife=15, min_periods=10).std() * np.sqrt(365), adv=V.rolling(20, min_periods=5).median(), age=C.notna().cumsum())
    pd.testing.assert_frame_equal(weights(m)[0][m.memes], gewichte(C[m.memes], V[m.memes])[0])
def test_kein_blick_in_die_zukunft():
    C, V = markt(5); W = gewichte(C, V)[0]; W2 = gewichte(C[:200], V[:200])[0]; pd.testing.assert_frame_equal(W[:200], W2)
def test_handel_und_kosten(tmp_path):
    z = {}; g = gross.zustand(z); tk = {'AAA': dict(last='10', askPx='10.1', bidPx='9.9'), 'BTC': dict(last='50000')}; gross.handeln(g, {'AAA': .1}, tk, str(tmp_path), 0); stk = 100 / 10.1; assert g['pos']['AAA']['stk'] == pytest.approx(stk); assert g['bar'] == pytest.approx(1000 - 100 - .05)
    tk['AAA'] = dict(last='20', askPx='20.1', bidPx='19.9'); assert gross.bewerten(g, tk) == pytest.approx(899.95 + stk * 20); gross.handeln(g, {}, tk, str(tmp_path), 0); assert g['pos'] == {}; assert g['bar'] == pytest.approx(899.95 + stk * 19.9 * (1 - .0005))
class Okx:
    def __init__(s, jetzt, fehlt=0):
        C, V = markt(3, 200, 3); t = (int(jetzt // 86400) - 200 - fehlt + np.arange(200)) * 86400000; s.k = {c: [(int(t[i]), 1, 1, 1, float(C.iloc[i, j + 1]) if j + 1 < 3 else 1.0, float(V.iloc[i, j])) for i in range(200)] for j, c in enumerate(('DOGE', 'PEPE', 'WIF'))}
    def coins(s): return set(s.k)
    def kerzen(s, c, n=200): return s.k[c]
    def ticker(s): return {**{c: dict(last=str(k[-1][4]), askPx=str(k[-1][4] * 1.001), bidPx=str(k[-1][4] * .999)) for c, k in s.k.items()}, 'BTC': dict(last='50000')}
    def funding(s, c, seit): return .001
def test_tageslauf(tmp_path):
    j = 1798466400 + 600; j = j // 86400 * 86400 + 600; z = {}; g = gross.lauf(Okx(j), z, str(tmp_path), j); assert g['tag'] == gross.tag(j); assert not gross.faellig(g, j + 60); assert not gross.faellig(g, j + 86400 - 400); assert gross.faellig(g, j + 86400); assert 0 < g['wert'] <= START
    with pytest.raises(RuntimeError): gross.lauf(Okx(j, fehlt=1), {}, str(tmp_path), j)
def test_funding_wird_abgezogen(tmp_path):
    j = 1798466400 // 86400 * 86400 + 600; o = Okx(j); z = dict(gross=dict(bar=900.0, pos={'DOGE': dict(stk=100 / float(o.ticker()['DOGE']['last']), kurs=float(o.ticker()['DOGE']['last']), seit=j - 86400)}, tag='', wert=1000.0, btc0=None)); w = gross.lauf(o, z, str(tmp_path), j)['wert']; assert w < 1000 - .1 + 1e-6
