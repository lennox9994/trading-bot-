"""Pre-trade risk checks for the live bots (paper, Section V-C/E, Listings 8-9).

Deterministic code, no language model: every buy must pass pre_trade() before it
is sent. The limits live in risk/limits.toml, which only the operator may change.
"""
import os, tomllib

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
LIMITS_FILE = os.path.join(ROOT, "risk", "limits.toml")
REQUIRED = ("allowed_symbols", "max_order_share", "max_gross_exposure", "daily_loss_halt",
            "max_drawdown", "max_data_age_days", "kill_switch_file")


def load(path=LIMITS_FILE):
    with open(path, "rb") as f:
        lim = tomllib.load(f)
    missing = [k for k in REQUIRED if k not in lim]
    if missing:                      # a broken limits file must stop trading, not loosen it
        raise ValueError(f"risk/limits.toml is missing {missing}")
    return lim


def killed(lim):
    return os.path.exists(os.path.join(ROOT, lim["kill_switch_file"]))


def account_halts(lim, value, peak, equity, last_equity, data_age_days):
    """(flatten, no_buys, reason) for the whole account before any order.
    value/peak: both bots together, now and at their best since the start;
    equity/last_equity: Alpaca's account equity now and at yesterday's close."""
    if peak > 0 and value / peak - 1 <= lim["max_drawdown"]:
        return True, True, f"bots {value / peak - 1:+.1%} below their peak (limit {lim['max_drawdown']:.0%})"
    if last_equity > 0 and equity / last_equity - 1 <= lim["daily_loss_halt"]:
        return False, True, f"account {equity / last_equity - 1:+.1%} today (limit {lim['daily_loss_halt']:.0%})"
    if data_age_days > lim["max_data_age_days"]:
        return False, True, f"newest daily close is {data_age_days} days old (limit {lim['max_data_age_days']})"
    return False, False, ""


def pre_trade(lim, symbol, qty, price, equity, gross):
    """None if the buy may go out, else the reason it is rejected."""
    notional = abs(qty) * price
    if symbol not in lim["allowed_symbols"]:
        return f"{symbol} is not an allowed symbol"
    if equity <= 0:
        return "account equity is not positive"
    if notional > lim["max_order_share"] * equity:
        return f"order ${notional:,.0f} is above {lim['max_order_share']:.0%} of equity ${equity:,.0f}"
    if gross + notional > lim["max_gross_exposure"] * equity:
        return (f"exposure would be ${gross + notional:,.0f}, above {lim['max_gross_exposure']:.1f}x "
                f"equity ${equity:,.0f}")
    return None
