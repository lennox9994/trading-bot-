# Trading bot: notes for Claude

## Goal
- $5,000/month on $50,000 (10%/month), paper trading, high risk is wanted.
  Always say plainly how far the evidence is from that goal; never promise it.
- Ask decisions as short A/B/C choices.

## What runs
- Alpaca **paper** account (starts with $100k; the bot manages $50k).
  `bot/alpaca.py` is hard-wired to the paper endpoint.
- GitHub Actions (`.github/workflows/trade.yml`): trades 15:15 UTC Mon-Fri,
  refreshes the dashboard 21:30 UTC Mon-Fri, weekly Telegram report on Fridays.
  Secrets: ALPACA_KEY_ID, ALPACA_SECRET_KEY, optional TELEGRAM_*.
- Dashboard: GitHub Pages of this repository.
- Strategy (`bot/strategies.py`): TQQQ/UPRO in calm uptrends of QQQ/SPY, else
  SGOV; volatility targeting; monthly walk-forward learning over 36 parameter
  sets on the last 3 years. Kill line -55% from peak.
- The bot keeps no state files: its money is rebuilt from Alpaca fills
  (`bot/sleeves.py`, `bot/history.py`). Don't trade TQQQ/UPRO/SGOV by hand.

## Evidence so far (2011-2026 backtests, costs included)
- This bot: ~24%/yr, worst drop -42%, ~$1,100/month average on $50k, the
  $5k pace in ~21% of months.
- More leverage is worse: 5x < 3x, 10x lost 99%, 20x went to zero (Nov 2011).
- Tested and rejected: ETF momentum rotation, HAA, GEM, QQQ/gold 200-day rule,
  TQQQ 5%/3% buffer (-66%). Details: `docs/WISSEN.md`.

## How to work here
- Before changing the strategy: backtest it with `backtest.py` / `bot/sim.py`,
  split 2011-2018 vs 2019-2026, include costs, compare with the current bot.
  The `backtest-expert` skill has the checklist.
- Run `python tests/test_bot.py` (offline, simulated account) after any change.
- Check real runs with `gh run list` / `gh run view <id> --log`; don't trust a
  green tick alone.
- Record new findings in `docs/WISSEN.md` (German).
- This repository is public: never commit keys or personal details.
