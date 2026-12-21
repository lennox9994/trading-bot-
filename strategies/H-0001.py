"""Short-term reversal across the nine original US sector ETFs."""
ID = "H-0001"
AUTHOR = "alpha-researcher"
FAMILY = "mean-reversion"
HYPOTHESIS = ("Each day at the close, hold the 2 of the 9 SPDR sector ETFs with the worst "
              "5-day return, 1x the bot's money split equally, until the next day's ranking.")
REASON = ("Short-term reversal: last week's losers beat last week's winners over the next "
          "week (Lehmann 1990, QJE; Lo & MacKinlay 1990). Sector ETFs are liquid and cheap to trade.")
FAILURE = ("The effect is small and may be eaten by daily turnover costs; in crashes the "
           "losers keep losing (2008, 2020, 2022).")
SYMBOLS = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]
START = "2011-01-01"


def weights(O, C):
    ret5 = C / C.shift(5) - 1
    rank = ret5.rank(axis=1, method="first")          # 1 = worst 5-day return
    w = (rank <= 2).astype(float) * 0.5
    return w.mul(ret5.notna().all(axis=1), axis=0)     # nothing until all 9 have 5 days of history
