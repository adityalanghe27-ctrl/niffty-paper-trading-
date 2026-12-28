# Roadmap

From the independent review of 25 December 2026. Items leave this list only when done and tested.

1. Save each month's full trade list (symbol, entry, exit, group) privately on the day it starts, and score that fixed list.
2. Repair the bad-price check: find unadjusted bonuses and splits near simple ratios, and treat false rises and falls alike. Measured 28 December 2026 (`research/badprices.py`): suspect days touch 48 of 39,005 past trades in the entry check, and leaving them out moves no rate by more than 0.1 percentage points. Low priority. Not measured: the other tables.
3. Refuse buys at an upper circuit, delay exits at a lower circuit, and add 1% slippage on exits.
4. Show returns with 0%, 3% and 5% interest on idle cash, and pay tax every year.
5. Average the result over 20 start days, and publish a range for the yearly return.
6. Find price history that includes delisted companies. Until then, never claim that a rule beats the Nifty 50.
7. After 1 to 4, rerun the odds, possibilities and entry tables.
