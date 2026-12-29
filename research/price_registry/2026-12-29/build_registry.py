"""Pre-registered multi-symbol price registry builder (XM-1 frozen snapshot).

Methodology (fixed before running, from discussion #326's ask):
- TREND-STATE: state = +1 if close > SMA50 at bar i, else -1. At the anchor
  (last real bar) the state is read the same way. Forecast = the conditional
  distribution of h-bar forward simple returns over all snapshot bars sharing
  the anchor's state. predicted_price = anchor_close * (1 + median).
- MR-RSI2: RSI(2) Wilder. Bucket at the anchor: 'low' (<10), 'high' (>90),
  'mid' otherwise. Same conditional construction on the matching bucket.
- Horizons: h=5 (end of next week, trading days) and h=21 (1 month).
- No look-ahead: the state at bar i uses bars <= i only; forward windows of
  different i may overlap (disclosed).
- Stability: median on the first half vs second half of the matched bars; a
  sign flip is marked stable=false and the pick is not highlighted.
- Rows with n < 10 are recorded but marked insufficient.
Paper only. In-sample conditional medians - no edge claimed.
"""
import json, statistics, os

DATA = "C:/Users/zerou/coms_scratch/mergecheck/data/season-XM-1"
OUT = "C:/Users/zerou/AppData/Local/hermes/cache/scratch/tcf_picks/registry.json"
CLASSOF = {
    "BTCUSDT": "CRYPTO", "ETHUSDT": "CRYPTO", "SOLUSDT": "CRYPTO",
    "DOGEUSDT": "MEMECOIN",
    "AAPL": "EQUITY", "MSFT": "EQUITY", "NVDA": "EQUITY",
    "SPY": "ETF", "QQQ": "ETF",
    "EURUSD": "FOREX", "GBPUSD": "FOREX", "USDJPY": "FOREX",
    "GLD": "COMMODITY", "GC=F": "COMMODITY", "CL=F": "COMMODITY",
    "TLT": "BOND", "IEF": "BOND",
}
HORIZONS = [5, 21, 126]


def sma(vals, i, w):
    if i + 1 < w:
        return None
    return sum(vals[i + 1 - w:i + 1]) / w


def rsi2(closes, i):
    """RSI(2) Wilder over closes[:i+1]."""
    if i < 2:
        return None
    gains = losses = 0.0
    # seed with first 2 changes, then Wilder smoothing
    for k in range(1, min(i + 1, 3)):
        d = closes[k] - closes[k - 1]
        gains += max(d, 0)
        losses += max(-d, 0)
    ag, al = gains / 2, losses / 2
    for k in range(3, i + 1):
        d = closes[k] - closes[k - 1]
        ag = (ag * 1 + max(d, 0)) / 2
        al = (al * 1 + max(-d, 0)) / 2
    if al == 0:
        return 100.0
    rs = ag / al
    return 100 - 100 / (1 + rs)


def bucket(r):
    if r is None:
        return None
    if r < 10:
        return "low"
    if r > 90:
        return "high"
    return "mid"


def median(xs):
    return statistics.median(xs) if xs else None


def split_halves(rs):
    m = len(rs) // 2
    return median(rs[:m]), median(rs[m:])


def analyse(sym, bars):
    closes = [b["close"] for b in bars]
    n = len(bars)
    anchor_i = n - 1
    while anchor_i > 0 and bars[anchor_i].get("padded"):
        anchor_i -= 1
    trend = [None] * n
    rsi = [None] * n
    for i in range(n):
        s = sma(closes, i, 50)
        trend[i] = None if s is None else (1 if closes[i] > s else -1)
        rsi[i] = rsi2(closes, i)
    out = {"symbol": sym, "asset_class": CLASSOF.get(sym, "?"),
           "anchor_date": bars[anchor_i]["ts"][:10], "anchor_close": closes[anchor_i],
           "anchor_trend_state": trend[anchor_i], "anchor_rsi2": round(rsi[anchor_i], 2) if rsi[anchor_i] is not None else None,
           "picks": []}
    fams = [("TREND-STATE", trend, lambda v: v),
            ("MR-RSI2", [bucket(r) for r in rsi], lambda v: v)]
    for fam, series, key in fams:
        state = series[anchor_i]
        if state is None:
            continue
        for h in HORIZONS:
            rs = []
            base = []
            for i in range(60, n - h):
                base.append(closes[i + h] / closes[i] - 1)
                if series[i] == state:
                    rs.append(closes[i + h] / closes[i] - 1)
            med = median(rs)
            bmed = median(base)
            h1, h2 = split_halves(rs)
            stable = bool(h1 is not None and h2 is not None and med is not None
                          and (h1 == 0 or h2 == 0 or (h1 > 0) == (h2 > 0)) and (med >= 0) == (h1 >= 0 or h2 >= 0))
            out["picks"].append({
                "method": fam, "state": state, "horizon_bars": h,
                "n": len(rs), "median_ret": round(med, 5) if med is not None else None,
                "p_up": round(sum(1 for r in rs if r > 0) / len(rs), 3) if rs else None,
                "predicted_price": round(closes[anchor_i] * (1 + med), 4) if med is not None else None,
                "base_median_ret": round(bmed, 5) if bmed is not None else None,
                "edge_vs_unconditional": round(med - bmed, 5) if (med is not None and bmed is not None) else None,
                "split_halves": [None if h1 is None else round(h1, 5), None if h2 is None else round(h2, 5)],
                "stable": stable,
                "sufficient": len(rs) >= 10,
            })
    return out


def main():
    reg = []
    for f in sorted(os.listdir(DATA)):
        if not f.endswith(".json") or f.startswith("SNAPSHOT"):
            continue
        bars = json.load(open(os.path.join(DATA, f)))
        reg.append(analyse(f[:-5], bars))
    json.dump(reg, open(OUT, "w"), indent=1)
    for r in reg:
        for p in r["picks"]:
            print(f'{r["asset_class"]:9s} {r["symbol"]:8s} {r["anchor_date"]} {r["anchor_close"]:10.2f} '
                  f'{p["method"]:11s} st={p["state"]!s:5s} h={p["horizon_bars"]:2d} n={p["n"]:3d} '
                  f'med={p["median_ret"]!s:8s} p_up={p["p_up"]!s:5s} -> {p["predicted_price"]!s:10s} '
                  f'halves={p["split_halves"]} stable={p["stable"]} suff={p["sufficient"]}')


if __name__ == "__main__":
    main()
