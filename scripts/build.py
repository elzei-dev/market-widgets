"""Runs the stock screens once a day and writes two small files that the widgets read.

It reads public data files (see README) as data and runs nothing from them. What it writes are its own results:
how many companies pass each screen, which of the largest ones do, how far each has moved since the base day,
and the day's move of the 11 sectors. Prices, forecasts and other figures of the sources stay out of the files."""
import csv, json, math, os, re
import pandas as pd
H = os.environ.get("SOURCES", "sources") + "/"; FUND = H + "pocket/fund/"
num = lambda v: None if v in (None, "", "nan") or (isinstance(v, float) and math.isnan(v)) else float(v)
def sig(v, n=4):
    if v is None or math.isnan(v) or math.isinf(v): return None
    r = float(f"{v:.{n}g}"); return int(r) if r == int(r) and abs(r) < 1e12 else r
pos = lambda v: v if v is not None and v > 0 else None
def div(a, b): return None if a is None or not b else a / b

px = pd.read_parquet(H + "prices.parquet"); px["date"] = px.date.astype(str)
DAYS = sorted(px.date.unique()); TODAY, PREV = DAYS[-1], DAYS[-2]; hist = {t: g.sort_values("date") for t, g in px.groupby("ticker")}
dv = {}
for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ": dv.update(json.load(open(H + f"dividends/{c}.json", encoding="utf-8")))
nas = {r["symbol"].replace("/", "-"): r for r in csv.DictReader(open(H + "industries.csv", encoding="utf-8"))}
sec = {r["Symbol"].replace(".", "-"): r for r in csv.DictReader(open(H + "sp500.csv", encoding="utf-8"))}
us = [r for r in csv.DictReader(open(H + "latest.csv", encoding="utf-8")) if r["type"] == "Stock" and r["exchange"] == "US"]
def fund(t):
    for x in (t, t.replace("-", "."), t.replace("-", "")):
        if os.path.exists(FUND + x + ".json"): return json.load(open(FUND + x + ".json"))
    return {}

SECTOR = {"Information Technology": "Technology", "Communication Services": "Communication", "Consumer Discretionary": "Consumer", "Consumer Staples": "Staples", "Health Care": "Health"}
TYPES = {  # first match wins: words in the industry label
 "Financials": [("Payments", "payment|data processing|edp"), ("Insurance", "insur|multi-line"), ("Investing", "asset manag|exchange|brokerage|broker|investment|holdings"), ("Lending", "consumer finance|mortgage|finance: consumer|real estate inv"), ("Banks", "bank")],
 "Technology": [("Chips", "semicond"), ("Software", "software|internet services|programming"), ("IT services", "it consult|edp|services"), ("Hardware", "")],
 "Communication": [("Telecom", "telecom"), ("Internet", "interactive media|programming"), ("Media", "")],
 "Health": [("Drugs", "pharma|biotechnology$|biological|resarch"), ("Lab tools", "life sciences|analytical|diagnostic"), ("Medical devices", "equipment|suppl|instrument|apparatus|specialities"), ("Health services", "")],
 "Energy": [("Pipelines", "storage|natural gas"), ("Oil services", "equipment|machinery"), ("Refining", "refining"), ("Oil and gas", "")],
 "Consumer": [("Cars", "automobile manu|automotive parts|auto parts|motor vehicles"), ("Restaurants", "restaurant"), ("Homebuilding", "homebuild"), ("Travel and leisure", "hotel|casino|leisure|amusement|recreation"), ("Clothing", "apparel, acc|footwear|garment|shoe manu|^apparel$"), ("Retail", "")],
 "Staples": [("Tobacco", "tobacco"), ("Grocery", "food retail|merchandise|food chain|food distrib|department"), ("Household", "household|personal|cosmetics"), ("Food and drink", "")],
 "Industrials": [("Aerospace and defence", "aerospace|military"), ("Airlines", "passenger airline"), ("Transport", "rail|freight|ground transp|logistics|trucking|marine|transportation serv"), ("Building", "building|construction & eng|engineering|construction materials|power line"), ("Business services", "service|research|employment|rental|publishing|finance|software|edp|trading"), ("Machinery", "")],
 "Materials": [("Packaging", "packaging|container|glass"), ("Metals and mining", "steel|copper|gold|metal|alumin|mining"), ("Building materials", "construction mat|building mat"), ("Chemicals", "")],
 "Utilities": [("Utilities", "")], "Real Estate": [("Property", "")]}
SECNAME = lambda g: SECTOR.get(g, g)
FIX = {"SPCX": "Aerospace and defence", "GOOGL": "Internet", "AXP": "Payments", "CFR": "Banks", "IBOC": "Banks", "MOG-A": "Aerospace and defence", "TXCP": "Banks", "AAL": "Airlines", "ALK": "Airlines", "JBLU": "Airlines"}
def kind(t, s, label):
    if t in FIX: return FIX[t]
    return next((k for k, w in TYPES[s] if re.search(w, label.lower())), TYPES[s][-1][0])
def clean(n):
    n = re.sub(r"\s*\(.*?\)", "", n); n = re.sub(r",? (Inc|Incorporated|Corp|Corporation|Company|Co|Ltd|Limited|plc|PLC|N\.V|S\.A|Holdings?|Group)\.?(?= |$).*$", "", n); n = re.sub(r" (Class [A-C]|Common Stock|Ordinary Shares?|Subordinate).*$", "", n); return n.strip(" ,&") or n

COLS = "id sym name m sector type price when cap pe fpe peg ps pb evs eve fcfy gm om em nm roe roa fcfm rg1 rg3 eg1 eg3 qs qe frg feg de cr nde nd dy pay dg5 stk d1 m1 m3 y1 hi an rev90".split()
rows, det, notes = [], {}, []  # det holds yearly statements: used by the app only
def growth(a, n):
    if not a or len(a) <= n or a[-1][0] - a[-1 - n][0] != n: return None
    x, y = a[-1 - n][1], a[-1][1]
    return None if x is None or x <= 0 or y is None or y <= 0 else ((y / x) ** (1 / n) - 1) * 100
def jump(a, n):
    """True if the share count implied by profit / EPS leaps inside the window: a split or merger that the EPS series may not adjust for"""
    e, p = dict(map(tuple, a.get("eps", []))), dict(map(tuple, a.get("net_income", []))); y = [k for k in sorted(e) if e[k] and p.get(k) and e[k] * p[k] > 0][-1 - n:]
    sh = [p[k] / e[k] for k in y]; return any(not .55 < sh[k] / sh[k - 1] < 1.8 for k in range(1, len(sh)))
def repair(t, f, k, want):
    """Checks yearly revenue against the 10-K table (S&P 500) and analysts' revenue for this year. What fails is replaced by the 10-K figure or left out"""
    a = f.get("annual", {}); rv = a.get("revenue"); s = sec.get(t)
    if rv:
        rv = [list(x) for x in rv]
        for j in range(1, len(rv) - 1):
            lo, hi = sorted((rv[j - 1][1] or 0, rv[j + 1][1] or 0)); v = rv[j][1]
            if v and lo > 0 and (v < .35 * lo or v > 3 * hi): rv[j][1] = None
    if s and num(s["Revenue"]) and f.get("currency", "USD") == "USD":
        y, v = int(s["Fiscal Year End"][:4]), num(s["Revenue"])
        if not rv or y > rv[-1][0] or abs(v / rv[-1][1] - 1) > .05:
            same = rv and rv[-1][0] >= 2024 and abs(v / rv[-1][1] - 1) <= .05; fixed.append(t); n = dict(map(tuple, a.get("net_income", [])))
            y = max([y] + ([max(n)] if n and num(s["Net Income"]) and abs(n[max(n)] / num(s["Net Income"]) - 1) < .02 else [])) if not same else y
            back = [x for x in (rv or []) if x[0] < y] if rv and rv[-1][0] >= 2024 and t not in ("CPT", "FITB", "HBAN", "IBKR", "MTB", "AXP", "ARES", "SYF") else []
            rv = back + [[y, v]]; f["net_margin"] = num(s["Net Income"]) / v * 100; f["chk"] = [c for c in f.get("chk", []) if c != "net_margin"] + ["qtr_sales_growth", "ttm"]
    if rv and want and not s:
        q = rv[-1][1] / want
        if (k in ("Banks", "Lending") and q < .6) or (q < .05 and k != "Drugs"): rv = None; f["net_margin"] = None; dropped.append(t)
    if rv and rv[-1][0] < 2025: rv = None; stale.append(t)
    if rv: a["revenue"] = rv
    else: a.pop("revenue", None)
    for c in ("net_income", "fcf", "eps"):
        if a.get(c) and a[c][-1][0] < 2025: a.pop(c)
    for c in f.get("chk", []):
        if c in f: f[c] = None
    if f.get("net_margin") is not None and f["net_margin"] > 100: f["net_margin"] = None
    if f.get("gross_margin") is not None and not -100 <= f["gross_margin"] <= 99.5: f["gross_margin"] = None
    f["annual"] = a
fixed, dropped, stale, clash, special = [], [], [], [], []
def yearly(d, t):
    """Regular dividend for a year; the source keeps specials apart. Nothing paid for over 400 days: unknown"""
    age = lambda x: (pd.Timestamp(TODAY) - pd.Timestamp(x)).days
    if age(d["last"][0]) > 400: special.append((t, "old")); return None
    return d["ann"]
BROKEN = {"HON", "APTV", "CTVA"}  # past filings cover a far larger business than analysts now forecast (sales 1.6 to 2.4 times), so price ratios on past results mislead
def statements(i, f, t):
    a = f.get("annual", {}); ser = {k: dict(map(tuple, a.get(k, []))) for k in ("revenue", "net_income", "fcf", "eps")}; years = sorted(set().union(*[set(v) for v in ser.values()]))[-10:]
    if not years: return
    d = {"y": years, "cur": f.get("currency", "USD")}
    for k, s in (("revenue", "r"), ("net_income", "n"), ("fcf", "f")): d[s] = [sig(div(ser[k].get(y), 1e9)) for y in years]
    d["e"] = [sig(ser["eps"].get(y)) for y in years]
    s = sec.get(t)
    if s: d["bs"] = {k: sig(div(num(s[c]), 1e9)) for k, c in (("assets", "Total Assets"), ("equity", "Stockholders Equity"), ("op", "Operating Income"), ("ocf", "Operating Cash Flow"), ("rev", "Revenue"), ("ni", "Net Income"))} | {"fy": s["Fiscal Year End"]}
    b = f.get("book_per_share"); d["bps"] = sig(b); det[i] = d
def margins(f, a, bank):
    r, fc = a.get("revenue"), a.get("fcf"); last = r[-1][1] if r else None
    f0 = fc[-1][1] if fc and r and fc[-1][0] == r[-1][0] and not bank else None
    return last, f0

for r in us:
    t = r["ticker"]; f = fund(t); a = f.get("annual", {}); s = SECNAME(r["sector"]); label = (sec.get(t, {}).get("Sector") or nas.get(t, {}).get("industry") or ""); k = kind(t, s, label); bank = k in ("Banks", "Insurance", "Lending") or (s == "Financials" and not r["ev_ebitda"])
    r1, rg = num(r["rev_fy1"]), num(r["rev_growth_fy1"]); want = r1 / (1 + (rg or 0)) if r1 else None; repair(t, f, k, want); a = f.get("annual", {}); chk = f.get("chk", [])
    p0 = num(r["close"]); h = hist.get(t); p, when = p0, r["as_of_date"]; d1 = num(r["chg_1d"]) * 100; m1 = m3 = y1 = None
    if h is not None and h.date.iloc[-1] == TODAY:
        c = h.close.tolist(); p, when = c[-1], TODAY; d1 = (c[-1] / c[-2] - 1) * 100
        m1, m3, y1 = [(c[-1] / c[-1 - n] - 1) * 100 if len(c) > n else None for n in (21, 63, 252)]
    elif t in dv and dv[t].get("p") and abs(dv[t]["p"] / p0 - 1) > .0005 and abs(dv[t]["p"] / p0 - 1) < .25: p, when = dv[t]["p"], TODAY; d1 = (p / p0 - 1) * 100
    if y1 is None and num(r["mom_12_1"]) is not None: y1 = None
    q = p / p0; cap0 = num(r["mkt_cap_bn"]); cap = cap0 * q
    e0, e1 = num(r["eps_fy0"]), num(r["eps_fy1"]); tpe = pos(num(r["trailing_pe"])); eps = f.get("eps"); fpe_src = pos(num(r["forward_pe"]))
    ttm = p0 / tpe if tpe else eps
    if tpe and eps and abs(p0 / tpe / eps - 1) > .12: notes.append(("eps", t, round(p0 / tpe, 2), eps))
    if eps is not None and ttm and eps * ttm < 0: clash.append(t); ttm = None  # one source says profit, the other loss: show neither
    pe = p / ttm if ttm and ttm > 0 else None
    fpe = p / e1 if e1 and e1 > 0 else None
    if fpe_src and (fpe is None or abs(fpe / (fpe_src * q) - 1) > .08): fpe = fpe_src * q
    feg = (e1 / e0 - 1) * 100 if e0 and e1 and e0 > 0 else None
    peg = fpe / feg if fpe and feg and 3 < feg < 75 else None  # a rebound from almost nothing makes PEG meaningless
    nm = f.get("net_margin"); fx = f.get("fx", 1) if f.get("currency", "USD") != "USD" else 1; fy, fcf = margins(f, a, bank)
    rev = None
    if eps and nm and eps * nm > 0: rev = cap0 / ((p0 / eps) * (nm / 100))
    fyb = fy / 1e9 / fx if fy else None
    if fyb and ("ttm" in chk or rev is None or not .6 < rev / fyb < 2.2): rev = fyb
    evs0, eve0, nde = num(r["ev_sales"]), num(r["ev_ebitda"]), num(r["net_debt_ebitda"]); evs = eve = em = nd = None; foreign = f.get("currency", "USD") != "USD"
    if evs0 and evs0 > 0 and not bank and not foreign:
        if eve0 and eve0 > 0: em = evs0 / eve0 * 100
        if em and rev and nde is not None: nd = nde * em / 100 * rev
        z = (cap + nd) / (cap0 + nd) if nd is not None and cap0 + nd > 0 else q; evs = evs0 * z; eve = eve0 * z if eve0 and 0 < eve0 * z < 300 else None
        if em and not 1 < em < 100: em = None
    if nde is not None and abs(nde) > 40: nde = None
    if t == "BRK-B": evs = eve = em = nd = nde = None
    bv = pos(f.get("book_per_share")); o = sec.get(t, {}); oi, ro, ta = num(o.get("Operating Income")), num(o.get("Revenue")), num(o.get("Total Assets")); om = oi / ro * 100 if oi is not None and ro and not bank else None
    dd = dv.get(t) if dv.get(t, {}).get("act") else None; ann = yearly(dd, t) if dd else 0; dy = None if ann is None else ann / p * 100 if ann else 0
    i = "US:" + t.replace("-", ".")
    rows.append([i, i[3:], clean(r["name"]), "US", s, k, round(p, 2), when, sig(cap), sig(pe), sig(fpe), sig(peg, 3), sig(div(cap, rev)), sig(div(p, bv)), sig(evs), sig(eve), sig(fcf / 1e9 / fx / cap * 100 if fcf is not None else None, 3),
      sig(f.get("gross_margin") if not bank else None, 3), sig(om, 3), sig(em, 3), sig(nm, 3), sig(f.get("roe"), 3), sig(div(num(o.get("Net Income")), ta) * 100 if ta and num(o.get("Net Income")) is not None else None, 3), sig(fcf / fy * 100 if fcf is not None and fy else None, 3),
      sig(growth(a.get("revenue"), 1), 3), sig(growth(a.get("revenue"), 3), 3), sig(None if jump(a, 1) else growth(a.get("eps"), 1), 3), sig(None if jump(a, 3) else growth(a.get("eps"), 3), 3), sig(f.get("qtr_sales_growth"), 3), sig(f.get("qtr_eps_growth"), 3), sig(num(r["rev_growth_fy1"]) * 100 if num(r["rev_growth_fy1"]) is not None else None, 3), sig(feg, 3),
      sig(f.get("debt_to_equity") if not bank and f.get("debt_to_equity") is not None else None, 3), sig(f.get("current_ratio") if not bank else None, 3), sig(nde if not bank else None, 3), sig(nd, 3),
      sig(dy, 3), sig(ann / ttm * 100 if ann and ttm and ttm > 0 else None, 3), sig(dd["g5"] * 100 if dd and dd.get("g5") is not None else None, 3), dd["stk"] if dd else 0, sig(d1, 3), sig(m1, 3), sig(m3, 3), sig(y1, 3), sig((p / max(num(r["high_52w"]), p) - 1) * 100, 3), int(num(r["n_analysts"]) or 0), sig(num(r["eps_rev_90d_fy1"]) * 100 if num(r["eps_rev_90d_fy1"]) is not None else None, 3)])
    if t in BROKEN:
        for c in ("pe", "ps", "pb", "evs", "eve", "fcfy", "pay", "nde", "nd", "peg"): rows[-1][COLS.index(c)] = None
    statements(i, f, t)
    if t in BROKEN: det[i]["split"] = 1
    if h is not None and len(h) > 60 and h.date.iloc[-1] == TODAY: det.setdefault(i, {})["px"] = [sig(v) for v in h.close.tolist()[-253:][::-5][::-1]]


# ---------------------------------------------------------------- the screens, with the rules of the app
R = [dict(zip(COLS, r)) for r in rows]; N = None; here = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(here)
def rng(**k): return lambda r: all(r[m] is not None and (lo is None or r[m] >= lo) and (hi is None or r[m] <= hi) for m, (lo, hi) in k.items())
SCREENS = [("cheap", rng(fpe=(N, 12), feg=(0, N), nm=(0, N)), "fpe", 1), ("growth", rng(peg=(N, 1), frg=(8, N), nm=(5, N)), "peg", 1), ("quality", rng(roe=(20, N), nm=(15, N), rg3=(8, N), nde=(N, 2)), "nm", -1), ("cash", rng(fcfy=(7, N), fcfm=(10, N)), "fcfy", -1),
 ("dividend", rng(dy=(2, N), pay=(N, 70), dg5=(5, N), stk=(10, N)), "dy", -1), ("rising", rng(rev90=(8, N), an=(5, N)), "rev90", -1), ("fallen", rng(hi=(N, -35), frg=(5, N), nm=(0, N)), "hi", 1)]
def at(a, q): i = (len(a) - 1) * q; j = int(i); return a[j] + (a[min(j + 1, len(a) - 1)] - a[j]) * (i - j)
BINS, TOP = 20, 24; screens, ids = [], set()
for name, fit, k, d in SCREENS:
    hits = [r for r in R if fit(r)]; seen, big = set(), []
    for r in sorted(hits, key=lambda r: -r["cap"]):
        if r["name"] not in seen: seen.add(r["name"]); big.append(r["id"])
    pool = [r for r in R if r[k] is not None and not (k == "dy" and r[k] == 0)]; v = sorted(r[k] for r in pool); lo = 0 if k in ("fpe", "peg", "dy") else at(v, .02); hi = 0 if k == "hi" else at(v, .96)
    step = {"fpe": 5, "peg": 1, "nm": 10, "fcfy": 5, "dy": 1, "rev90": 10, "hi": 10}[k]; lo, hi = step * round(lo / step), step * round(hi / step)
    cell = lambda x: max(0, min(BINS - 1, int((x - lo) / (hi - lo) * BINS))); every, hit = [0] * BINS, [0] * BINS; ok = {r["id"] for r in hits}
    for r in pool: every[cell(r[k])] += 1; hit[cell(r[k])] += r["id"] in ok
    sec_n = {}
    for r in hits: sec_n[r["sector"]] = sec_n.get(r["sector"], 0) + 1
    ids |= set(big[:TOP]); screens.append({"id": name, "fit": len(hits), "from": len(R), "low": lo, "high": hi, "every": every, "hit": hit, "kinds": [{"name": a, "n": n} for a, n in sorted(sec_n.items(), key=lambda a: -a[1])[:3]], "top": " ".join(big[:TOP])})

# ---------------------------------------------------------------- moves since the base day, in percent
BASE = json.load(open(ROOT + "/config.json"))["base"]; moves, off = {}, {}
for i in sorted(ids | set(json.load(open(ROOT + "/config.json"))["also"])):
    h = hist.get(i[3:].replace(".", "-"))
    if h is None or h.date.iloc[-1] != TODAY: continue
    c = dict(zip(h.date, h.close))
    if BASE in c: moves[i] = round((c[TODAY] / c[BASE] - 1) * 100, 2)
    off[i] = round((h.close.iloc[-1] / h.close.tail(252).max() - 1) * 100, 1)
FUNDS = "XLK XLF XLY XLV XLC XLI XLP XLE XLU XLRE XLB".split(); day = lambda t: round((hist[t].close.iloc[-1] / hist[t].close.iloc[-2] - 1) * 100, 2)
stamp = pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%dT%H:%M:%SZ"); close = pd.Timestamp(TODAY + " 16:00", tz="America/New_York").tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")

# ---------------------------------------------------------------- checks: a bad day writes nothing, and the widgets keep the last good files
def need(ok, why):
    if not ok: raise SystemExit("Nothing written: " + why)
need(len(R) >= 850, f"only {len(R)} companies"); need(sum(r["fpe"] is not None for r in R) > .9 * len(R), "too few with a forward P/E"); need(sum(r["fcfy"] is not None for r in R) > .75 * len(R), "too few with cash flow")
need(all(hist[t].date.iloc[-1] == TODAY for t in FUNDS + ["^GSPC"]), "a sector has no price for the last day"); need(all(abs(day(t)) < 20 for t in FUNDS), "a sector moved by 20% or more"); need(len(moves) > .8 * len(ids), "too few moves")
old = ROOT + "/data/screener.json"
if os.path.exists(old):
    was = json.load(open(old)); need(TODAY >= was["day"], "the sources are older than the last files")
    for a in screens:
        b = next((x for x in was["screens"] if x["id"] == a["id"]), None); need(not b or b["fit"] < 10 or .4 < a["fit"] / b["fit"] < 2.5, f"{a['id']} went from {b and b['fit']} to {a['fit']}")
def write(name, o):
    p = ROOT + "/data/" + name
    if os.path.exists(p) and {k: v for k, v in json.load(open(p)).items() if k != "at"} == {k: v for k, v in o.items() if k != "at"}: print(name, "has not changed"); return
    open(p, "w", encoding="utf-8").write(json.dumps(o, ensure_ascii=False, separators=(",", ":")).replace('{"id"', '\n{"id"') + "\n"); print("wrote", name, os.path.getsize(p), "bytes")
os.makedirs(ROOT + "/data", exist_ok=True)
write("screener.json", {"at": stamp, "day": TODAY, "base": BASE, "screens": screens, "moves": moves, "off": off})
write("sectors.json", {"at": stamp, "asof": close, "index": day("^GSPC"), "sectors": [{"id": t, "change": day(t)} for t in FUNDS]})

# ---------------------------------------------------------------- the S&P 500 map: each member's move of the day, by sector fund, the largest company first
# Only moves of the last day count. With fewer than 480 members it writes nothing, and the widget keeps the last file
FUND_OF = {"Technology": "XLK", "Financials": "XLF", "Consumer": "XLY", "Health": "XLV", "Communication": "XLC", "Industrials": "XLI", "Staples": "XLP", "Energy": "XLE", "Utilities": "XLU", "Real Estate": "XLRE", "Materials": "XLB"}
members = [r for r in R if r["sym"].replace(".", "-") in sec and r["when"] == TODAY and r["d1"] is not None and abs(r["d1"]) < 40 and r["sector"] in FUND_OF]
if len(members) >= 480:
    by = {f: [] for f in FUNDS}
    for r in sorted(members, key=lambda r: -(r["cap"] or 0)): by[FUND_OF[r["sector"]]].append([r["sym"], round(r["d1"], 2)])
    write("sp500.json", {"at": stamp, "asof": close, "day": TODAY, "index": day("^GSPC"), "sectors": [{"id": f, "stocks": by[f]} for f in FUNDS]})
else: print("sp500.json not written: only", len(members), "members have a move of", TODAY)
print(TODAY, len(R), "companies;", {a["id"]: a["fit"] for a in screens})
