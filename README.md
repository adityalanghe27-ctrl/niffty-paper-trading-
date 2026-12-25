# Kasauti

Tests trading ideas for the Indian market with fake money before any real money. A kasauti is the stone used to test gold. There is no broker connection and no code that can place a real order.

- `engine.py` updates four fake accounts from the daily Nifty 50 close.
- `site/` is the website. `site/state.json` is the full record.
- `.github/workflows/paper.yml` runs every weekday after the Indian market closes.

To approve or reject a waiting paper trade: Actions, Paper trading, Run workflow, choose the decision. Only people with write access can do this.

If the price data looks wrong, the run stops and the record stays unchanged. Costs, dividends, cash interest and tax are simplified assumptions listed at the top of `engine.py`. Not investment advice.
