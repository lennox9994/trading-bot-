"""Rebuild each sleeve's daily value from Alpaca fills + daily closes,
then check kill lines and compare paper results with the backtest."""
import pandas as pd
from config import START_CAPITAL, START_DATE, KILL_DRAWDOWN, resume_date
from sim import simulate
from sleeves import owner_of
from strategies import SLEEVES


def _day(a):
    return (a.get("transaction_time") or a.get("date"))[:10]


def sleeve_equity(api, px_raw, acts=None):
    """{sleeve: daily value Series} from START_DATE to the last close in px_raw
    (split-adjusted closes, so they match real fill prices)."""
    acts = api.activities(after=START_DATE) if acts is None else acts
    days = px_raw.index[px_raw.index >= pd.Timestamp(START_DATE)]
    out = {}
    for n in SLEEVES:
        mine = [a for a in acts if owner_of(a.get("symbol")) == n]
        cash, qty, vals, i = float(START_CAPITAL[n]), {}, {}, 0
        mine.sort(key=_day)
        for d in days:
            while i < len(mine) and _day(mine[i]) <= str(d.date()):
                a = mine[i]
                if a["activity_type"] == "FILL":
                    q, p = float(a["qty"]), float(a["price"])
                    sell = a["side"].startswith("sell")
                    cash += q * p if sell else -q * p
                    qty[a["symbol"]] = qty.get(a["symbol"], 0) + (-q if sell else q)
                elif a["activity_type"] == "DIV":
                    cash += float(a["net_amount"])
                i += 1
            vals[d] = cash + sum(q * px_raw.at[d, s] for s, q in qty.items()
                                 if abs(q) > 1e-9 and s in px_raw and pd.notna(px_raw.at[d, s]))
        out[n] = pd.Series(list(vals.values()), index=pd.DatetimeIndex(list(vals)), dtype=float)
    return out


def kill_status(name, equity, today_value):
    """OK / WATCH (past half the kill line) / OUT (kill line crossed)."""
    s = equity[equity.index >= pd.Timestamp(resume_date(name))]
    peak = max([today_value] + list(s.values))
    dd = today_value / peak - 1
    lim = KILL_DRAWDOWN[name]
    state = "OUT" if dd <= -lim else "WATCH" if dd <= -lim / 2 else "OK"
    return state, dd, lim


def paper_vs_backtest(px_adj, equity):
    """Same rules simulated over the same days, vs. what the paper account did."""
    rows = {}
    for n, cfg in SLEEVES.items():
        if equity[n].empty:
            continue
        sim = simulate(cfg, px_adj, START_DATE, START_CAPITAL[n])
        rows[n] = (equity[n].iloc[-1], sim.iloc[-1] if len(sim) else START_CAPITAL[n])
    return rows
