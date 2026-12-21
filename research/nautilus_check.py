"""Second opinion on our backtester: the dip_3x bot run in NautilusTrader's engine.

NautilusTrader (github.com/nautechsystems/nautilus_trader) is a professional engine
whose backtest and live modes share one code path (paper, Table V). It has no Alpaca
adapter, so live orders stay with bot/run.py; here it re-runs the 3x dip bot on the
same Yahoo daily data, and the result is compared with research/gates.py:simulate.
If the two disagree by more than a little, one of them has a bug.

    pip install nautilus_trader==1.231.0      # separate environment, Python >= 3.13
    python research/nautilus_check.py

Both runs: decide on the close and fill at that close, like the live bot at 15:50
(NautilusTrader fills a market order sent from on_bar at that bar's close), 0.01%
cost per side, 1x, $50,000 start, Yahoo prices rounded to 4 decimals for NautilusTrader.
"""
import math, os, sys
from decimal import Decimal
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "bot"))
from gates import ohlc, simulate, cagr, CAP, BASE_COST  # noqa: E402
from strategies import DIP_BOTS, rsi2                   # noqa: E402

from nautilus_trader.backtest.engine import BacktestEngine, BacktestEngineConfig
from nautilus_trader.config import LoggingConfig, StrategyConfig
from nautilus_trader.model.currencies import USD
from nautilus_trader.model.data import Bar, BarType
from nautilus_trader.model.enums import AccountType, OmsType, OrderSide, TimeInForce
from nautilus_trader.model.identifiers import InstrumentId, Symbol, Venue
from nautilus_trader.model.instruments import Equity
from nautilus_trader.model.objects import Money, Price, Quantity
from nautilus_trader.trading.strategy import Strategy

VENUE = Venue("SIM")
START = "2011-01-01"


def instrument(sym):
    return Equity(InstrumentId(Symbol(sym), VENUE), Symbol(sym), USD, 4, Price.from_str("0.0001"),
                  Quantity.from_int(1), 0, 0, taker_fee=Decimal(str(BASE_COST)), maker_fee=Decimal(str(BASE_COST)))


def bars(inst, df):
    bt = BarType.from_str(f"{inst.id}-1-DAY-LAST-EXTERNAL")
    out = []
    for d, r in df.iterrows():
        ts = int(pd.Timestamp(d.date()).tz_localize("UTC").value + 21 * 3600 * 10**9)   # 16:00 New York
        o, c = round(float(r.o), 4), round(float(r.c), 4)
        out.append(Bar(bt, Price(o, 4), Price(max(o, c), 4), Price(min(o, c), 4), Price(c, 4),
                       Quantity.from_int(1_000_000_000), ts, ts))
    return bt, out


class DipConfig(StrategyConfig, frozen=True):
    symbols: tuple
    lev: float
    stop: float
    tmax: int
    thresh: float = 20.0


class Dip(Strategy):
    """The live dip_3x rules: buy at RSI(2) < 20 on the close, sell at the first close
    above the buy price, at the stop, or after tmax days; no rebuy on a selling day."""

    def __init__(self, config):
        super().__init__(config)
        self.closes = {s: [] for s in config.symbols}
        self.today = {}
        self.days = {}
        self.sold_on = {}
        self.trades = []
        self.value = None

    def on_start(self):
        for s in self.config.symbols:
            self.subscribe_bars(BarType.from_str(f"{s}.SIM-1-DAY-LAST-EXTERNAL"))

    def on_position_closed(self, event):
        sym = event.instrument_id.symbol.value
        self.sold_on[sym] = pd.Timestamp(event.ts_closed, unit="ns").date()
        self.days.pop(sym, None)
        self.trades.append(float(event.realized_pnl.as_double()))

    def on_bar(self, bar):
        s = bar.bar_type.instrument_id.symbol.value
        self.today[s] = bar
        if len(self.today) < len(self.config.symbols):
            return                                    # decide once all symbols closed
        day = pd.Timestamp(bar.ts_event, unit="ns").date()
        today, self.today = self.today, {}
        for sym, b in today.items():
            self.closes[sym].append(float(b.close))
        if day < pd.Timestamp(START).date():
            return
        value = self.portfolio.account(VENUE).balance_total(USD).as_double()   # margin account:
        for p in self.cache.positions_open():                                 # cash + realized P&L
            value += float(p.quantity) * (self.closes[p.instrument_id.symbol.value][-1] - p.avg_px_open)
        self.value = value
        for sym in self.config.symbols:
            iid = InstrumentId(Symbol(sym), VENUE)
            c = self.closes[sym][-1]
            qty = float(self.portfolio.net_position(iid))
            if qty > 0:
                p = self.cache.positions_open(instrument_id=iid)[0]
                if pd.Timestamp(p.ts_opened, unit="ns").date() == day:
                    continue                          # bought today: sell at the earliest tomorrow
                self.days[sym] = self.days.get(sym, 0) + 1     # trading days after the buy day
                entry = p.avg_px_open
                if c > entry or c <= entry * (1 - self.config.stop) or self.days[sym] >= self.config.tmax:
                    self.submit_order(self.order_factory.market(iid, OrderSide.SELL, Quantity.from_int(int(qty)),
                                                                time_in_force=TimeInForce.DAY))
                continue
            if self.sold_on.get(sym) == day or len(self.closes[sym]) < 5:
                continue
            r = rsi2(pd.Series(self.closes[sym])).iloc[-1]
            if r < self.config.thresh:
                sh = math.floor(value * self.config.lev / len(self.config.symbols) / c)
                if sh >= 1:
                    self.submit_order(self.order_factory.market(iid, OrderSide.BUY, Quantity.from_int(sh),
                                                                time_in_force=TimeInForce.DAY))


def main():
    cfg = DIP_BOTS["dip_3x"]
    syms = cfg["symbols"]
    data = {s: ohlc(s) for s in syms}
    idx = sorted(set.intersection(*[set(d.index) for d in data.values()]))
    idx = [d for d in idx if d >= pd.Timestamp(START) - pd.Timedelta(days=400)]
    eng = BacktestEngine(config=BacktestEngineConfig(logging=LoggingConfig(log_level="ERROR")))
    eng.add_venue(VENUE, OmsType.NETTING, AccountType.MARGIN, [Money(CAP, USD)], base_currency=USD,
                  default_leverage=Decimal(2))   # the buy may cost a little more than the cash at the open
    for s in syms:
        inst = instrument(s)
        eng.add_instrument(inst)
        _, bl = bars(inst, data[s].reindex(idx))
        eng.add_data(bl)
    strat = Dip(DipConfig(symbols=tuple(syms), lev=cfg["lev"], stop=cfg["stop"], tmax=cfg["max_days"]))
    eng.add_strategy(strat)
    eng.run()
    final_nt = strat.value                       # value at the last close, open positions included
    eq, tr = simulate(syms, "rsi", cfg["lev"], cfg["stop"], cfg["max_days"], fill="close", start=START)
    years = (eq.index[-1] - eq.index[0]).days / 365.25
    nt_cagr = (final_nt / CAP) ** (1 / years) - 1
    nt_trades = pd.Series(strat.trades)
    print(f"dip_3x {START} -> {eq.index[-1].date()}, filled at the decision close, cost {BASE_COST:.2%}/side")
    print(f"  our backtester : ${eq.iloc[-1]:>13,.0f}  {cagr(eq):+.1%}/yr  {len(tr)} trades, win {(tr.pnl > 0).mean():.0%}")
    print(f"  NautilusTrader : ${final_nt:>13,.0f}  {nt_cagr:+.1%}/yr  {len(nt_trades)} trades, win {(nt_trades > 0).mean():.0%}")
    print("  (NautilusTrader charges no interest when a buy costs a little more than the cash; ours charges 7%/yr)")
    eng.dispose()


if __name__ == "__main__":
    main()
