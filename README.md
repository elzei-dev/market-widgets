# market-widgets

Data files for my iPhone widgets. A script runs after each US market close and writes two small files:

| File | What is in it |
|---|---|
| `data/screener.json` | 7 stock screens: how many companies pass, the largest ones that do, the spread of the measure, and how far each listed company has moved since the base day in `config.json` |
| `data/sectors.json` | The day's move of the S&P 500 and of its 11 sectors, in percent |

These are results that the script works out itself. Prices, forecasts and other figures of the sources are not copied here.
If the sources look wrong or incomplete on a day, the script writes nothing and the last good files stay.

Run it by hand: **Actions → Daily market files → Run workflow**.

## Sources
Company filings at SEC EDGAR; Wikipedia's [List of S&P 500 companies](https://en.wikipedia.org/wiki/List_of_S%26P_500_companies) (CC BY-SA 4.0); and these public projects:
[brswattt/pocket-stocks-data](https://github.com/brswattt/pocket-stocks-data), [datasets/s-and-p-500-companies-financials](https://github.com/datasets/s-and-p-500-companies-financials),
[patkje/finance](https://github.com/patkje/finance), [sungholee0221-ops/us-market-data](https://github.com/sungholee0221-ops/us-market-data),
[HugoCC06/divweb](https://github.com/HugoCC06/divweb), [zyhe16/top-us-stock-tickers](https://github.com/zyhe16/top-us-stock-tickers).

Nothing here is investment advice.
