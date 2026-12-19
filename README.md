# market-widgets

Data files for my iPhone widgets. A script runs after each US market close and writes two small files:

| File | What is in it |
|---|---|
| `data/screener.json` | 7 stock screens: how many companies pass, the largest ones that do, the spread of the measure, and how far each listed company has moved since the base day in `config.json` |
| `data/sectors.json` | The day's move of the S&P 500 and of its 11 sectors, in percent |
| `data/sp500.json` | The day's move of each of the about 500 S&P 500 companies, in percent, grouped by the sector fund, the largest company first (the Market Brief's S&P 500 map) |

These are results that the script works out itself. Prices, forecasts and other figures of the sources are not copied here.
If the sources look wrong or incomplete on a day, the script writes nothing and the last good files stay.

Run it by hand: **Actions → Daily market files → Run workflow**.

## Live moves
While US stocks trade, **Live sector moves** runs every 5 minutes. It adds to `data/sectors.json` the moves of this moment of the 11 sector funds (`now`) and of 3 large companies in each sector (`stocks`), in percent since the last close. The Sector Heat Map widget shows the companies in turn in each sector's block.
It needs a free [Finnhub](https://finnhub.io) key as the repository secret `FINNHUB_KEY` (**Settings → Secrets and variables → Actions**). Without it, the job writes nothing. The key is never printed or saved in a file.

## Sources
Company filings at SEC EDGAR; Wikipedia's [List of S&P 500 companies](https://en.wikipedia.org/wiki/List_of_S%26P_500_companies) (CC BY-SA 4.0); and these public projects:
[brswattt/pocket-stocks-data](https://github.com/brswattt/pocket-stocks-data), [datasets/s-and-p-500-companies-financials](https://github.com/datasets/s-and-p-500-companies-financials),
[patkje/finance](https://github.com/patkje/finance), [sungholee0221-ops/us-market-data](https://github.com/sungholee0221-ops/us-market-data),
[HugoCC06/divweb](https://github.com/HugoCC06/divweb), [zyhe16/top-us-stock-tickers](https://github.com/zyhe16/top-us-stock-tickers).

Nothing here is investment advice.
