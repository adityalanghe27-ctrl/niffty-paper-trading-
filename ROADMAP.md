# Roadmap

From the independent review of 25 December 2026. Items leave this list only when done and tested.

1. Save each month's full trade list (symbol, entry, exit, group) privately on the day it starts, and score that fixed list.
2. Repair the bad-price check: find unadjusted bonuses and splits near simple ratios, and treat false rises and falls alike. Measured 28 December 2026 (`research/badprices.py`): suspect days touch 48 of 39,005 past trades in the entry check, and leaving them out moves no rate by more than 0.1 percentage points. Low priority. Not measured: the other tables.
3. Refuse buys at an upper circuit, delay exits at a lower circuit, and add 1% slippage on exits. Tested 28 December 2026 for the two-signs method (`research/selling.py`), which FAILS its fixed rules: average per trade since 2019 falls from 2.03% to 1.26% (90% range -0.24% to 2.72%), and in 2012-2018 from 1.15% to 0.32%, below cash and the Nifty 50. Nearly all of the loss comes from the 1% worse price, not from circuits. Still open: put this into the other tables, and measure the real selling gap.
4. Show returns with 0%, 3% and 5% interest on idle cash, and pay tax every year.
5. Average the result over 20 start days, and publish a range for the yearly return.
6. Find price history that includes delisted companies. Until then, never claim that a rule beats the Nifty 50.
7. After 1 to 4, rerun the odds, possibilities and entry tables.

## Leaders practice account (fake money), decided 28 December 2026

Chosen method: GOOD 3 in `research/methods.py`. These rules are fixed before the first trade.

- List: `research/leaders_open.sh DAY FILE` on the last trading day of each month, after the close.
- Buy the top 20 at the next trading day's close, equal money in each.
- Monthly look: sell a share that has left the top 40. At its third look, sell it unless it is in the top 20, which starts a new trade.
- Costs: 0.3% a side, plus 0.5% worse buying and 1% worse selling prices. Compare with the Nifty 50 over the same days.
- Tested since 2012 at these costs: 21.0% a year before tax, deepest fall 48%. Not proven: the range of its lead over the Nifty includes zero, and delisted companies are missing.
- Tested 31 December 2026 (`research/crash.py`): skipping shares that are crashing. NOT adopted: both rules earned less in 2012-2018 (-0.50 and -0.40 points a year) and more since 2019 (+1.05 and +0.49). The rules stay as they are.
- The same test gives slightly different past results when prices are downloaded again (GOOD 3 in 2012-2018: 20.2% on 28 December, 19.7% on 31 December). Differences of about half a point mean nothing.
