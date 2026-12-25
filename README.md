# Stillwater

Stock research for the Indian market. This public part shows market news and the newest headlines. The owner's stock research is private and is not in this repository. There is no broker connection and no code that can place an order.

- `site/` is the website. It is published when a file in it changes.
- `research/headlines.py` collects publishers' own RSS headlines, about every 15 minutes, into the `news` branch.
- `research/analysts.py` and `research/entry.py` research companies and measure how often past trades reached a target before an exit price.
- `engine.py` and `research/success.py` are older tests with fake money. They no longer run on a schedule.

Figures can be wrong. Not investment advice.
