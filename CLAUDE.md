# Trading bot: notes for Claude

## Goal
- $5,000/month on $50,000 (10%/month), paper trading, high risk is wanted.
  Always say plainly how far the evidence is from that goal; never promise it.
- Ask decisions as short A/B/C choices.

## What runs
- Alpaca **paper** account (starts with $100k; the bot manages $50k).
  `bot/alpaca.py` is hard-wired to the paper endpoint.
- GitHub Actions (`.github/workflows/trade.yml`), each job listed at two UTC
  times for summer/winter time: `run.py orb-open` (~9:05 NY, waits for 9:35),
  `run.py afternoon` (~15:20 NY, waits for 15:50: closes the day trade, runs
  the swing bot), report + dashboard 21:30 UTC, Telegram on Fridays.
  Secrets: ALPACA_KEY_ID, ALPACA_SECRET_KEY, optional TELEGRAM_*.
- Dashboard: GitHub Pages of this repository.
- Since 2026-12-08 two bots, $25k each (`bot/strategies.py`): ORB day trading
  on QQQ and RSI(2) swing on SPY/IWM/DIA, long + short, 2% risk per trade,
  max 4x. Kill lines -50% / -60%. The old 3x trend bot (TQQQ/UPRO/SGOV) is
  retired; any leftover position in those is sold by the afternoon run.
- The bots keep no state files: money and open trades are rebuilt from Alpaca
  fills (`bot/sleeves.py`, `bot/history.py`). Don't trade QQQ/SPY/IWM/DIA by hand.

## Evidence so far (backtests, costs included)
- ORB, 2016-2026, 2% risk up to 4x: 24%/yr at zero cost, 13% at 0.005% cost
  per side, 2% at 0.01%, loses at 0.02%. Extremely cost-sensitive; 2026 -20%
  even at zero cost. Measure real costs on paper before trusting it.
- Swing, 2011-2026: ~7%/yr, worst drop -50%, ~$270/month on $25k.
- Old 3x trend bot: ~24%/yr, worst drop -42%. More leverage was worse.
- Tested and rejected: ETF momentum rotation, HAA, GEM, QQQ/gold 200-day rule,
  TQQQ buffer, 20-day breakout. Details: `docs/WISSEN.md`.

## How to work here
- Before changing the strategy: backtest it (`backtest.py` for swing, `research/orb.py` via the
  Research workflow for ORB), split 2011-2018 vs 2019-2026, include costs, compare with the current bot.
  The `backtest-expert` skill has the checklist.
- Run `python tests/test_bot.py` (offline, simulated account) after any change.
- Check real runs with `gh run list` / `gh run view <id> --log`; don't trust a
  green tick alone.
- Record new findings in `docs/WISSEN.md` (German).
- This repository is public: never commit keys or personal details.
