"""Portfolio-Backtest auf Tagesbasis. Signal am Tagesschluss t -> Ausfuehrung zum Open von t+1 -> kein Blick in die Zukunft."""
import numpy as np, pandas as pd
from data import load, daily, REF
DEV_END = '2025-06-30'
class Mkt:
    def __init__(s):
        K, F = load(); s.K, s.F = K, F
        s.C, s.O, s.H, s.L, s.V, s.FU = daily(K, F)
        s.memes = [c for c in s.C if c not in REF]
        # Rendite Open->Open (Ausfuehrung am naechsten Open)
        s.R = s.O.shift(-1) / s.O - 1
        last = s.C.index[-1]
        for c in s.C:                       # letzter Handelstag geloeschter Coins: Ausstieg zum Schlusskurs
            e = s.C[c].last_valid_index()
            if e < last: s.R.loc[e, c] = s.C[c][e] / s.O[c][e] - 1
        # fehlendes Funding (Dez 2026 noch nicht veroeffentlicht): neutraler Standard 0.03%/Tag
        s.FU = s.FU.where(s.FU.notna(), np.where(s.C.notna(), 0.0003, np.nan))
        s.lr = np.log(s.C).diff()
        s.vol = s.lr.ewm(halflife=15, min_periods=10).std() * np.sqrt(365)
        s.adv = s.V.rolling(20, min_periods=5).median()
        s.age = s.C.notna().cumsum()
def costs(m, mult=1.0, fee=0.00045):
    slip = pd.DataFrame(np.select([m.adv > 100e6, m.adv > 20e6, m.adv > 5e6], [0.0003, 0.0007, 0.0015], 0.0030), m.adv.index, m.adv.columns)
    return (fee + slip) * mult
def run(m, W, cost_mult=1.0, target_vol=None, gross_cap=2.0, maxw=0.15, start=None, end=None):
    """W: Zielgewichte am Schluss t (Anteil am Kapital, +long/-short)."""
    W = W.reindex(columns=m.C.columns).where(m.C.notna()).fillna(0).clip(-maxw, maxw)
    g = W.abs().sum(axis=1); W = W.mul((gross_cap / g).clip(upper=1).fillna(1), axis=0)
    X = W.shift(1).fillna(0)                 # gehalten ab Open t (Signal Schluss t-1)
    R = m.R.fillna(0); FU = m.FU.fillna(0)
    if target_vol:
        raw = (X * R).sum(axis=1)
        sc = (target_vol / (raw.ewm(halflife=30, min_periods=20).std() * np.sqrt(365))).shift(2).clip(upper=2.5).fillna(0.5)
        X = X.mul(sc, axis=0); g = X.abs().sum(axis=1); X = X.mul((gross_cap / g).clip(upper=1).fillna(1), axis=0)
    gross = (X * R).sum(axis=1)
    drift = X.shift(1).fillna(0) * (1 + R.shift(1).fillna(0))
    drift = drift.div(1 + gross.shift(1).fillna(0), axis=0)
    turn = (X - drift).abs()
    c = (turn * costs(m, cost_mult).shift(1).fillna(0.003)).sum(axis=1)
    f = (X * FU).sum(axis=1)
    net = gross - c - f
    df = pd.DataFrame({'net': net, 'gross': gross, 'cost': c, 'fund': f, 'turn': turn.sum(axis=1), 'gexp': X.abs().sum(axis=1), 'nexp': X.sum(axis=1)})
    df = df[start:end]; df.attrs['X'] = X[start:end]
    return df
def stats(r):
    n = r.net if isinstance(r, pd.DataFrame) else r
    eq = (1 + n).cumprod(); y = len(n) / 365
    return dict(cagr=eq.iloc[-1] ** (1 / y) - 1 if eq.iloc[-1] > 0 else -1, sharpe=n.mean() / n.std() * np.sqrt(365) if n.std() else 0,
                dd=(eq / eq.cummax().clip(lower=1) - 1).min(), vol=n.std() * np.sqrt(365), worst=n.min(), pos_m=((1 + n).resample('ME').prod() > 1).mean())
def line(name, r):
    s = stats(r); e = ''
    if isinstance(r, pd.DataFrame): e = f" cost/J {r.cost.mean()*365:6.1%} fund/J {r.fund.mean()*365:6.1%} brutto {r.gexp.mean():4.2f} netto {r.nexp.mean():5.2f}"
    print(f"{name:38s} CAGR {s['cagr']:7.1%} Sharpe {s['sharpe']:5.2f} DD {s['dd']:6.1%} vol {s['vol']:5.1%} worst {s['worst']:6.1%} +Mon {s['pos_m']:4.0%}{e}")
