"""Valuation family from SEC XBRL company facts: TTM diluted EPS + P/E at the anchor close.

Method (fixed in advance):
- EPS source: us-gaap EarningsPerShareDiluted, quarterly (fp Q1-Q4) 10-Q/10-K frames,
  last four distinct periods summed (TTM). If the tag is missing, fall back to
  EarningsPerShareBasicAndDiluted.
- Anchor close = the XM-1 frozen snapshot's last real bar for that symbol.
- P/E = anchor_close / TTM EPS.
- Predicted prices at h=21 and h=126 use a FIXED fair P/E of 25 (a round number chosen a
  priori, not fitted), i.e. predicted = 25 * TTM EPS. h=5 has no EPS-based horizon
  (a week is noise for a valuation family) and is recorded as not-applicable.
Paper only; a valuation re-rating is not claimed to be an edge.
"""
import json

BASE = "C:/Users/zerou/AppData/Local/hermes/cache/scratch/tcf_picks"
DATA = "C:/Users/zerou/coms_scratch/mergecheck/data/season-XM-1"
FAIR_PE = 25.0


def ttm_eps(facts):
    gaap = facts["facts"].get("us-gaap", {})
    annual_fallback = None
    for tag in ("EarningsPerShareDiluted", "EarningsPerShareBasicAndDiluted"):
        if tag not in gaap:
            continue
        units = gaap[tag]["units"].get("USD/shares", [])
        from datetime import date
        def d(s):
            y, m, dd = map(int, s.split("-"))
            return date(y, m, dd)
        q = {}
        annual = {}
        for row in units:
            if "start" not in row:
                continue
            days = (d(row["end"]) - d(row["start"])).days
            if 80 <= days <= 100:
                q[row["end"]] = row["val"]
            elif 350 <= days <= 380:
                annual[row["end"]] = row["val"]
        # consecutive quarters: walk back from the latest end requiring ~90-day steps
        if q:
            ends = sorted(q)
            cur = ends[-1]
            chain = [cur]
            for e in reversed(ends[:-1]):
                step = (d(cur) - d(e)).days
                if 80 <= step <= 100:
                    chain.append(e)
                    cur = e
                elif step > 100:
                    break
            if len(chain) >= 4:
                sel = chain[:4]
                return tag + "/4q-consecutive", round(sum(q[e] for e in sel), 4), sorted(sel)
        if annual and annual_fallback is None:
            e = sorted(annual)[-1]
            annual_fallback = (tag + "/FY", round(annual[e], 4), [e])
    # last resort: TTM net income / current shares outstanding (the #325 reconciliation)
    from datetime import date
    def d(s):
        y, m, dd = map(int, s.split("-"))
        return date(y, m, dd)
    ni = gaap.get("NetIncomeLoss", {}).get("units", {}).get("USD", [])
    q = {}
    for row in ni:
        if "start" in row and 80 <= (d(row["end"]) - d(row["start"])).days <= 100:
            q[row["end"]] = row["val"]
    shares = facts["facts"].get("dei", {}).get("EntityCommonStockSharesOutstanding", {}).get("units", {}).get("shares", [])
    if q and shares:
        ends = sorted(q)
        cur = ends[-1]
        chain = [cur]
        for e in reversed(ends[:-1]):
            step = (d(cur) - d(e)).days
            if 80 <= step <= 100:
                chain.append(e)
                cur = e
            elif step > 100:
                break
        if len(chain) >= 4:
            sel = chain[:4]
            sh = sorted(shares, key=lambda r: r["end"])[-1]["val"]
            eps = sum(q[e] for e in sel) / sh
            return "NetIncomeLoss-TTM/shares", round(eps, 4), sorted(sel)
    if annual_fallback:
        return annual_fallback
    return None, None, None


def anchor_close(sym):
    bars = json.load(open(f"{DATA}/{sym}.json"))
    i = len(bars) - 1
    while i > 0 and bars[i].get("padded"):
        i -= 1
    return bars[i]["ts"][:10], bars[i]["close"]


def main():
    out = []
    for sym in ("NVDA", "AAPL", "MSFT"):
        facts = json.load(open(f"{BASE}/sec_{sym}.json"))
        tag, eps, ends = ttm_eps(facts)
        adate, close = anchor_close(sym)
        pe = round(close / eps, 2) if eps else None
        row = {"symbol": sym, "asset_class": "EQUITY", "method": "VALUATION-EPS",
               "eps_tag": tag, "ttm_eps": eps, "ttm_periods": ends,
               "anchor_date": adate, "anchor_close": close, "pe_at_anchor": pe,
               "fair_pe_assumed": FAIR_PE,
               "predicted": {
                   "h5": {"status": "not-applicable", "why": "valuation has no 5-bar signal"},
                   "h21": {"price": round(FAIR_PE * eps, 2) if eps else None, "p_up": (1.0 if eps and close < FAIR_PE * eps else 0.0) if eps else None},
                   "h126": {"price": round(FAIR_PE * eps, 2) if eps else None, "p_up": (1.0 if eps and close < FAIR_PE * eps else 0.0) if eps else None},
               }}
        out.append(row)
        print(sym, tag, "TTM EPS", eps, "periods", ends, "| close", close, "P/E", pe,
              "-> fair25", round(FAIR_PE * eps, 2) if eps else None)
    json.dump(out, open(f"{BASE}/valuation.json", "w"), indent=1)


if __name__ == "__main__":
    main()
