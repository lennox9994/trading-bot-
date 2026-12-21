"""The shared backtester. Every hypothesis in strategies/ runs through this file,
so no strategy brings its own backtester (paper, Section III-C).

A strategy file (strategies/H-0001.py) gives target weights, decided on each
day's close, as a share of the bot's money per symbol (0.5 = half the money in
that symbol; the weights of one day may add up to 2 = 2x leverage):

    ID, AUTHOR, FAMILY, HYPOTHESIS, REASON, FAILURE, SYMBOLS, START
    def weights(O, C) -> DataFrame like C

A strategy whose rules depend on its own fills (stops, "sell above the buy
price") may instead give  def run(fill, cost) -> (equity, trades),  as the live
dip bots do through gates.simulate.

fill="close":     trade at the close the decision was made on (live: 15:50 NY)
fill="next_open": trade at the next day's open (gate 1, look-ahead check)
cost:             share of the traded value lost per side (spread + slippage)
Margin interest of 7%/yr is charged on every weight above 1.
"""
import hashlib, importlib.util, os, sys
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from gates import ohlc, CAP, MARGIN, BASE_COST   # noqa: E402  (BASE_COST re-exported)


def frames(symbols):
    """Adjusted opens and closes, only on days where every symbol traded."""
    data = {s: ohlc(s) for s in symbols}
    idx = sorted(set.intersection(*[set(d.index) for d in data.values()]))
    O = pd.DataFrame({s: data[s].o for s in symbols}).reindex(idx)
    C = pd.DataFrame({s: data[s].c for s in symbols}).reindex(idx)
    return O, C


def segments(O, C, tw, fill, cost, start="2011-01-01", overnight_only=False):
    """Equity curve and round-trip trades for target weights tw (decided at each close).
    Day i has an overnight leg (close i-1 -> open i) and a day leg (open i -> close i).
    fill="close": tw[i-1] is held over both legs of day i (bought at the close).
    fill="next_open": tw[i-1] is bought at the open of day i.
    overnight_only: weights are held overnight and sold at every open."""
    syms = list(C.columns)
    r_on = (O / C.shift(1) - 1).fillna(0.0)
    r_id = (C / O - 1).fillna(0.0)
    tw = tw.reindex(index=C.index, columns=syms).fillna(0.0)
    E, curve = CAP, {}
    trades, open_tr = [], {}
    prev_w = pd.Series(0.0, index=syms)
    t0 = pd.Timestamp(start)
    for i in range(1, len(C)):
        d, d0 = C.index[i], C.index[i - 1]
        if d < t0:
            prev_w = tw.iloc[i] if fill == "close" else prev_w
            continue
        new = tw.iloc[i - 1]                                    # decided at yesterday's close
        if fill == "close" or overnight_only:
            w_on, w_id = new, (0 * new if overnight_only else new)
            E -= E * cost * float((new - prev_w).abs().sum())   # traded at yesterday's close
        else:
            w_on, w_id = prev_w, new
        E -= E * MARGIN * max(0.0, float(w_on.abs().sum()) - 1) * (d - d0).days / 365
        E *= 1 + float((w_on * r_on.iloc[i]).sum())
        if fill == "next_open" and not overnight_only:
            E -= E * cost * float((new - prev_w).abs().sum())   # traded at today's open
        if overnight_only:
            E -= E * cost * float(new.abs().sum())              # sold at today's open
        E *= 1 + float((w_id * r_id.iloc[i]).sum())
        curve[d] = E
        # round trips per symbol, for the trade count and the win rate
        for s in syms:
            held_on, held_id = w_on[s] != 0, w_id[s] != 0
            if held_on or held_id:
                w = w_id[s] if held_id else w_on[s]
                t = open_tr.setdefault(s, {"in": d, "g": 1.0, "w": w, "e": E})
                sign = 1 if t["w"] > 0 else -1
                if held_on: t["g"] *= 1 + sign * r_on.at[d, s]
                if held_id: t["g"] *= 1 + sign * r_id.at[d, s]
            ends = overnight_only and held_on
            ends = ends or (s in open_tr and not overnight_only and tw.at[d, s] == 0)
            if s in open_tr and ends:
                t = open_tr.pop(s)
                trades.append({"sym": s, "in": t["in"], "out": d,
                               "pnl": (t["g"] - 1 - 2 * cost) * abs(t["w"]) * t["e"]})
        prev_w = 0 * new if overnight_only else new
    return pd.Series(curve, dtype=float), pd.DataFrame(trades, columns=["sym", "in", "out", "pnl"])


def load_strategy(path):
    """Import a strategy file and check it has what the journal needs."""
    spec = importlib.util.spec_from_file_location(os.path.splitext(os.path.basename(path))[0], path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for k in ("ID", "AUTHOR", "FAMILY", "HYPOTHESIS", "REASON", "FAILURE", "SYMBOLS"):
        if not getattr(mod, k, None):
            raise ValueError(f"{path}: missing {k}")
    if not (hasattr(mod, "weights") or hasattr(mod, "run")):
        raise ValueError(f"{path}: needs weights(O, C) or run(fill, cost)")
    mod.START = getattr(mod, "START", "2011-01-01")
    with open(path, "rb") as f:
        mod.CODE_SHA256 = hashlib.sha256(f.read()).hexdigest()
    return mod


def runner(mod):
    """run(fill, cost) -> (equity, trades) for a loaded strategy."""
    if hasattr(mod, "run"):
        return mod.run
    O, C = frames(mod.SYMBOLS)
    tw = mod.weights(O, C)
    overnight = bool(getattr(mod, "OVERNIGHT_ONLY", False))
    return lambda fill, cost: segments(O, C, tw, fill, cost, start=mod.START, overnight_only=overnight)


def data_hash(symbols):
    """Fingerprint of the price data a verdict was made on (paper, Section VI-E)."""
    O, C = frames(symbols)
    h = hashlib.sha256(pd.util.hash_pandas_object(pd.concat([O, C], axis=1), index=True).values.tobytes())
    return h.hexdigest()[:16], str(C.index[-1].date())
