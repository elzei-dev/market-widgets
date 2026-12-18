"""Adds the moves of this moment to data/sectors.json while US stocks trade: the 11 sector funds and the S&P 500 fund as "now",
and the large companies of each sector as "stocks", which the Sector Heat Map widget shows in turn in each sector's block.

The widget reads the newest of "now" and the last close, and keeps the last "stocks" that it saw. The file holds only percent moves, no prices.
The key comes from the repository secret FINNHUB_KEY (a free key of finnhub.io, for personal use). It is never printed or saved."""
import json, os, sys, time, urllib.error, urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
FUNDS = "XLK XLF XLY XLV XLC XLI XLP XLE XLU XLRE XLB".split()
# 3 large companies of each sector, in the order of FUNDS. The widget has the same list
STOCKS = "NVDA AAPL MSFT JPM V MA AMZN TSLA HD LLY JNJ ABBV GOOGL META NFLX GE CAT RTX WMT COST PG XOM CVX COP NEE SO CEG PLD AMT WELL LIN SHW NEM".split()
FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "sectors.json")
URL = os.environ.get("FINNHUB_URL", "https://finnhub.io/api/v1/quote")
OPEN, CLOSE, LAST_RUN = 9 * 60 + 30, 16 * 60, 17 * 60


def stop(why, code=0):
    print("Nothing written: " + why)
    sys.exit(code)


def quote(symbol, key, must=True):
    """The quote of 1 symbol. A fund that fails stops the run; a company that fails is left out."""
    request = urllib.request.Request(f"{URL}?symbol={symbol}", headers={"X-Finnhub-Token": key})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=20) as reply:
                return json.load(reply)
        except urllib.error.HTTPError as error:
            if error.code in (401, 403) and must:
                stop(f"Finnhub refused the key for {symbol} (HTTP {error.code})", 1)
            if attempt == 2 or error.code in (401, 403):
                if must:
                    stop(f"HTTP {error.code} for {symbol}", 1)
                print(f"left out {symbol}: HTTP {error.code}")
                return None
        except OSError as error:
            if attempt == 2:
                if must:
                    stop(f"no answer for {symbol}: {type(error).__name__}", 1)
                print(f"left out {symbol}: {type(error).__name__}")
                return None
        time.sleep(3)


def main(now=None):
    now = now or datetime.now(timezone.utc)
    here = now.astimezone(NY)
    minute = here.hour * 60 + here.minute
    if here.weekday() > 4 or not OPEN + 2 <= minute <= LAST_RUN:
        stop("US stocks do not trade now")
    key = os.environ.get("FINNHUB_KEY", "").strip()
    if not key:
        stop("the secret FINNHUB_KEY is missing")

    quotes = {symbol: quote(symbol, key) for symbol in ["SPY", *FUNDS]}
    start = here.replace(hour=9, minute=30, second=0, microsecond=0).timestamp()
    end = here.replace(hour=16, minute=0, second=0, microsecond=0).timestamp()
    moves, times = {}, []
    for symbol, q in quotes.items():
        price, before, at = q.get("c"), q.get("pc"), q.get("t")
        if not price or not before or not at:
            stop(f"{symbol} has no price", 1)
        if at < start:
            stop(f"{symbol} has not traded today: a holiday, or too early")
        moves[symbol] = round((price / before - 1) * 100, 2)
        if abs(moves[symbol]) >= 20:
            stop(f"{symbol} moved by 20% or more, which is not believable", 1)
        times.append(at)

    # the companies: each with its own price of today. One that has not traded today, or moved by 40% or more, is left out
    stocks, stock_times = {}, []
    for symbol in STOCKS:
        q = quote(symbol, key, must=False) or {}
        price, before, at = q.get("c"), q.get("pc"), q.get("t")
        if not price or not before or not at or at < start:
            continue
        move = round((price / before - 1) * 100, 2)
        if abs(move) < 40:
            stocks[symbol] = move
            stock_times.append(at)

    # the time of the oldest of the prices, so that the map never claims to be newer than it is. After the bell it is the close
    late = minute >= CLOSE + 5
    asof = end if max(times) >= end or late else min(times)
    say = lambda seconds: datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(FILE, encoding="utf-8") as f:
        data = json.load(f)
    new = {"at": say(now.timestamp()), "asof": say(asof), "index": moves["SPY"], "sectors": [{"id": s, "change": moves[s]} for s in FUNDS]}
    fresh = {"now": new}
    if stocks:
        fresh["stocks"] = {"at": new["at"], "asof": say(end if max(stock_times) >= end or late else min(stock_times)), "moves": stocks}
    same = lambda a, b: {**(a or {}), "at": ""} == {**(b or {}), "at": ""}
    if all(same(data.get(k), v) for k, v in fresh.items()):
        stop("no move since the last run")
    data.update(fresh)
    with open(FILE, "w", encoding="utf-8") as f:
        f.write(json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace('{"id"', '\n{"id"') + "\n")
    print("wrote the moves of", new["asof"], "and", len(stocks), "companies")


if __name__ == "__main__":
    main()
