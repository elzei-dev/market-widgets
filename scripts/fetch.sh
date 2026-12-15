#!/usr/bin/env bash
# Gets the public data files that build.py reads, into ./sources (never committed)
set -euo pipefail
S="${SOURCES:-sources}"; mkdir -p "$S/dividends"
get() { curl -fsSL --retry 4 --retry-delay 5 --max-time 180 "https://raw.githubusercontent.com/$1" -o "$S/$2"; }
get sungholee0221-ops/us-market-data/data/prices.parquet prices.parquet
get patkje/finance/main/data/latest.csv latest.csv
get datasets/s-and-p-500-companies-financials/main/data/constituents-financials.csv sp500.csv
get zyhe16/top-us-stock-tickers/main/data/v2/tickers.csv industries.csv
for c in {A..Z}; do get "HugoCC06/divweb/main/data/stocks/$c.json" "dividends/$c.json"; done
rm -rf "$S/pocket"; git clone -q --depth 1 https://github.com/brswattt/pocket-stocks-data "$S/pocket"
