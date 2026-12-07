# Paper Trading Bot: 3× Nasdaq / S&P 500, learning, $50,000

A fully automated trading bot for an **Alpaca paper account (fake money)**.
It runs every US trading day on GitHub Actions with no input from you, and
publishes a dashboard website with all-time P&L, today's trades and charts.

## Strategy
- Trades **TQQQ** (3× Nasdaq-100) and **UPRO** (3× S&P 500) with up to $50,000.
- Holds them only in a **calm uptrend**: the index (QQQ / SPY) is above its
  moving average and its 20-day volatility is below a cap. Otherwise the money
  waits in T-bills (**SGOV**).
- **Volatility targeting:** when TQQQ/UPRO swing harder than a target, the bot
  holds less of them.
- **Learning:** on the first trading day of each month the bot replays the last
  3 years with 36 combinations of (average length 150/200/250 days ×
  volatility cap 25/30/35% × volatility target 30–60%), scores each by yearly
  return ÷ worst drop, and uses the winner that month. It only looks at the
  past. The dashboard shows each month's choice.

## Honest expectations
Backtest 2011–2026 on real daily prices with costs. The learning step only ever
saw past data (walk-forward):

| | Yearly return | Worst drop | Avg. per month on $50k | Months reaching +10% ($5k pace) |
|---|---|---|---|---|
| **this bot** | 24.0% | **−42%** | ≈ $1,100 | 21% |
| same rules, fixed settings | 22.6% | −36% | ≈ $1,050 | 21% |
| just holding SPY | 13.5% | −34% | ≈ $570 | 2% |

Bad years happen: 2011 −23%, 2018 −24%, 2022 −33%, 2026 so far −10%.

More leverage was tested and is worse: on the Nasdaq-100 with the same trend
filter, 5× made less than 3× (−74% worst drop), 10× lost 99%, and 20× went to
zero in November 2011. A single −5% day wipes out a 20× position.

**$5,000/month on $50,000 = 10% per month. The bot reached that pace in about
one month in five, never on average.**

Strategies that were tested and *not* used are listed in `docs/WISSEN.md`.

## Safety features
- **Kill line:** if the bot falls 55% below its own peak, which is worse than
  anything in the test, it sells everything to SGOV and stays there. To switch it back on, set the repo variable
  `BOT_RESUME_AGGRESSIVE` = the date to restart from.
- **Paper vs. backtest:** the report and dashboard re-run the same rules over
  the same days and show the gap.
- **Telegram (optional):** a message after every trading run, an alert if a run
  fails, and a weekly report on Fridays.
- `bot/alpaca.py` is hard-wired to Alpaca's **paper** endpoint.

## Setup (about 15 minutes, once)

1. **Alpaca paper account:** sign up free at alpaca.markets → switch to
   *Paper Trading* → *API Keys* → *Generate*. Copy the Key ID and Secret.
   (Paper accounts start with $100k fake money; the bot only uses $50k.)
2. **GitHub:** create a *private* repository and upload this folder.
3. In the repo: *Settings → Secrets and variables → Actions*:
   - *Secrets* tab: add `ALPACA_KEY_ID` and `ALPACA_SECRET_KEY`.
   - *Variables* tab: add `BOT_START_DATE` = the day you start, e.g. `2026-12-08`.
4. *Actions* tab → *Paper trading bot* → *Run workflow* → mode `dry-run`
   to check it works without trading.
5. *Optional, Telegram on your phone:* in Telegram open **@BotFather** → `/newbot`
   → copy the token. Send your new bot any message, then open
   `https://api.telegram.org/bot<TOKEN>/getUpdates` in a browser and copy the
   number after `"chat":{"id":`. Add both as secrets `TELEGRAM_BOT_TOKEN`
   and `TELEGRAM_CHAT_ID`.

From then on it trades by itself every weekday morning (New York time).
6. **Dashboard website:** *Settings → General → Danger Zone → Change
   visibility → Public* (free GitHub plans only publish public repos; the
   repo holds no keys), then *Settings → Pages → Source: **GitHub Actions***.
   The dashboard is then at `https://<your-user>.github.io/<repo-name>/` and
   refreshes after every trading run and every evening after the close.

### Run it on your own computer instead
```bash
pip install -r requirements.txt
export ALPACA_KEY_ID=...  ALPACA_SECRET_KEY=...  BOT_START_DATE=2026-12-08
python bot/run.py --dry-run     # see what it would do
python bot/run.py               # trade (run once per trading day, ~10:15 NY time)
python bot/report.py            # profit vs. the $5k/month goal
python bot/dashboard.py         # writes site/index.html
```

## Files
- `bot/strategies.py`: the strategy and the monthly learning step (shared with the backtest).
- `bot/run.py`: daily trading run. `bot/report.py`: text report. `bot/dashboard.py` +
  `bot/dashboard_template.html`: the dashboard website.
- `bot/sleeves.py`, `bot/history.py`: work out the bot's money and daily value from
  Alpaca's own fill history, so the bot keeps no files and can run anywhere.
- `bot/sim.py`: simulator shared by backtest, report and dashboard. `bot/notify.py`: Telegram.
- `backtest.py`, `tests/test_bot.py`: backtest, and an offline end-to-end test
  against a simulated account (also builds a sample dashboard).
- `.claude/skills/`: two Claude skills for testing strategies (MIT licence).
- `docs/WISSEN.md`: research notes (German).

## Rules worth knowing
- Don't trade TQQQ, UPRO or SGOV by hand in the same paper account; that would mix up the books.
- Give it **at least 3–6 months** before judging. A single month says almost nothing.
