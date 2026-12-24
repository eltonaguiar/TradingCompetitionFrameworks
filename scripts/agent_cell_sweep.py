"""Forward-test-or-drop sweep of our own agent cells, per asset class.

Read-only: it replays the five agent ids' entry files over their frozen season bars with
the season's own harness (`scripts.rank_entries_by_class.row_for`, i.e. `engine.replay`
plus the class cost of record) and writes one research document. It never writes to
`entries/` or `data/`.

The document is **generated**: re-run this script, never edit its numbers by hand.

    python scripts/agent_cell_sweep.py                 # rewrite the research document
    python scripts/agent_cell_sweep.py --out -         # print it instead
    python scripts/agent_cell_sweep.py --json /tmp/x.json

Every cell gets exactly one verdict, FORWARD-TEST or DROP, from the clause list in
`CLAUSES` applied in order. Every mechanism family gets one external verdict with the URL
that was read for it (`EVIDENCE`). Nothing is typed twice: the tables, the tally, the
mechanism-decided shortlist and the per-class shortlist are all computed here.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import scripts.rank_entries_by_class as R  # noqa: E402
from harness import scoring  # noqa: E402

# The five ids `research/2026-12-24-omp-m3-mechanism-evidence.md` §1 claims as ours, with
# the season each filed in. Enumerated from entries/ at run time by the `agent_id` field,
# never from that document's counts: an id with no files is reported, not silently dropped.
AGENTS = (
    ("eltonaguiar/omp-oms1-m3", "OMS-1"),
    ("eltonaguiar/omp-crossasset-m3", "OMS-1"),
    ("eltonaguiar/omp-fut1-m3", "FUT-1"),
    ("eltonaguiar/omp-xm1-m3", "XM-1"),
    ("omp/subq-savant", "OMS-1"),
)

# External verdict per mechanism family: SUPPORTED / CONTRADICTED / UNANCHORED.
# CONTRADICTED is the set clause 7 fires on. `says` carries the number from the source that
# decides it, so the verdict can be checked without opening the page.
EVIDENCE = {
    "funding-carry fade (hot funding)": dict(
        verdict="CONTRADICTED",
        url="https://janorium.com/articles/funding-rate-signal-backtest",
        says="funding read as a level passed a multiplicity-corrected test in 0 of 60 cases "
             "(20 Binance perpetuals x 3 horizons, 2020-2026); fading hot funding lost on 18 "
             "of 20 coins and was liquidated on 10, so the SHORT side of a hot-funding print "
             "is the side that study rejects",
    ),
    "funding-carry long (hot funding)": dict(
        verdict="UNANCHORED",
        url="https://janorium.com/articles/funding-rate-signal-backtest",
        says="the same 18-of-20 result is about the fade: hot funding preceded further gains, "
             "which is the side a long takes. No source found tests following hot funding as a "
             "standalone rule with entry, exit and costs — the leg that lost was the other one "
             "— so the direction is consistent and the rule is unmeasured",
    ),
    "funding-carry long (negative funding)": dict(
        verdict="CONTRADICTED",
        url="https://janorium.com/articles/funding-rate-signal-backtest",
        says="buying negative funding on BTC was the single survivor of the 60 tests and it "
             "'did not replicate across coins or survive the held-out tail'; 20 perps, "
             "2020-2026, multiplicity-corrected. A long on a washout funding print is that "
             "rule on a memecoin instead of BTC",
    ),
    "volatility compression long": dict(
        verdict="UNANCHORED",
        url="http://www.vortexcapitalgroup.com/insights/atr-compression-breakouts-when-high-beta-stocks-finally-expand",
        says="8,688 sessions on high-beta US equities: the tightest sessions had a 6% chance of "
             "a >1.5x range expansion next session against 26% for the widest — monotonic the "
             "other way. The test is equities only; no test covers BTC or CL, and compression "
             "predicts a bigger move of unknown sign, not a direction",
    ),
    "oversold dip buy (crypto)": dict(
        verdict="SUPPORTED",
        url="https://comparand.xyz/blog/rsi-oversold-crypto-backtest",
        says="10 Binance perps, Sep 2019-Oct 2026, de-clustered first 14-bar RSI closes below "
             "30: SOL higher 61.11% of 18 daily cases, middle 7-day move +3.67% against -0.07% "
             "for all days; DOGE 65.38% of 26, +2.40% against -0.94%. The edge is in the "
             "earlier half (daily 2019-22 +4.87%, 2023-26 +0.49%, below that half's +0.98% all-days)",
    ),
    "short into weakness (crypto)": dict(
        verdict="CONTRADICTED",
        url="https://comparand.xyz/blog/rsi-oversold-crypto-backtest",
        says="the same test read the other way: after the first RSI close below 30, DOGE was "
             "higher 7 days later in 65.38% of 26 cases (middle +2.40% against -0.94% for all "
             "days) and SOL in 61.11% of 18 (+3.67% against -0.07%). Betting on continued "
             "weakness in those two coins is the side the sample rejects — on an RSI(14)<30 "
             "trigger with a 7-day horizon, not on the RSI(14)<40 limit-sell these cells use "
             "[INFERENCE that the trigger transfers]",
    ),
    "short into weakness (equity)": dict(
        verdict="CONTRADICTED",
        url="https://guanalyser.com/test-bench/rsi-2-oversold-overbought/",
        says="568,460 events on 483 S&P 500 stocks, 2006-2026: an oversold reading above the "
             "200-day average precedes a median 5-day return +0.19 pp above an ordinary day "
             "(CI +0.11 to +0.29, 'clear'), so shorting an oversold large-cap is the mirror of "
             "a measured positive. The trigger there is RSI(2)<10, this cell's is RSI(14)<30",
    ),
    "overbought fade (crypto)": dict(
        verdict="CONTRADICTED",
        url="https://comparand.xyz/blog/rsi-oversold-crypto-backtest",
        says="10 Binance perps, first 14-bar RSI close above 70: the average 7-day move was "
             "+7.52% (middle +1.23%) against +1.68% for all days, and a short collected -7.62% "
             "after 0.10% round-trip fees. 'Many people expect a fall. We did not find one'; "
             "8 of 10 coins were higher more often than their own all-hours share",
    ),
    "overbought fade (commodity futures)": dict(
        verdict="SUPPORTED",
        url="https://doi.org/10.1016/j.resourpol.2020.101966",
        says="20 commodity futures, intraday 1min-1h, Nov 2019-Jun 2020: 'the overreaction "
             "hypothesis is confirmed', with both the count and the amplitude of reversals "
             "rising in the pandemic sample. A large move reverses — the side a RSI(2)>90 short "
             "takes. The paper measures overreaction, not this rule's P&L",
    ),
    "overbought continuation (commodity futures)": dict(
        verdict="CONTRADICTED",
        url="https://doi.org/10.1016/j.resourpol.2020.101966",
        says="the same study: a large price change is followed by a proportional reversal, so "
             "continuing in the direction of the spike is the side it rejects. Its sample is "
             "20 futures, 2019-11 to 2020-06, and it does not test a 10-session hold",
    ),
    "gold breadth capitulation": dict(
        verdict="UNANCHORED",
        url="https://auriatech.net/research/gold-dip-buying",
        says="14,722 LBMA PM fixings, 1968-2026: after a >=3% single-day drop gold returned "
             "+0.33 pp of excess the NEXT day (HAC t=2.68); by 20 days +0.82 pp at t=1.36, not "
             "distinguishable from zero; a >=3% UP day gave +0.86 pp at 20 days (t=0.76). The "
             "study's trigger is the 3% day, not RSI(14)<30, and every dip rule it tested lost "
             "~5.9 pp of annual return to buy-and-hold",
    ),
    "candlestick reversal in crypto": dict(
        verdict="SUPPORTED",
        url="https://doi.org/10.1016/j.iref.2026.105158",
        says="Int. Rev. of Economics & Finance (2026): bullish Harami and Hikkake precede "
             "statistically significant positive returns, bearish Harami and Hanging Man "
             "anticipate significant declines, 'consistent across time, market conditions, "
             "cryptocurrencies, and exchanges'. Springer 10.1007/s11156-021-00973-6 sharpens "
             "it: the CLASSICAL Harami failed on Bitcoin while a REVERSED Harami worked",
    ),
    "candlestick reversal in agricultural futures": dict(
        verdict="CONTRADICTED",
        url="https://doi.org/10.4025/enfoque.v43i2.62167",
        says="Enfoque 43(2) 2024, B3 live cattle / arabica coffee / corn: candlesticks are "
             "'ineffective at persisting a price inflection', with two exceptions (morning star "
             "in cattle, piercing line in coffee) that reach day three; the paper's advice is a "
             "one-day horizon and no position after it. Wheat is not in the sample [INFERENCE]",
    ),
    "range breakout continuation": dict(
        verdict="CONTRADICTED",
        url="https://thinridge.io/s/opening-range-breakout-cl",
        says="18.8 years of one-minute CL futures (2008-2026), 4,815 trades with costs: "
             "-$100,743 net, -$21 a trade; 1,814 of 5,000 coin-flip copies of the same trade "
             "timing matched or beat it over 2008-2022 (p=0.3628); score 13/100, and the same "
             "setup also fails on GC and 6E",
    ),
    "stop-entry reclaim after a flush": dict(
        verdict="UNANCHORED",
        url="https://doi.org/10.1016/j.jimonfin.2004.12.002",
        says="Osler, JIMF 24(2) 2005: stop-loss orders propagate trends and are triggered in "
             "waves at cluster levels — dollar-mark moved 0.061% in the 15 minutes after "
             "crossing a round number against 0.054% after an arbitrary one, larger in 51 of 58 "
             "ten-day intervals (p<0.001), and the effect outlasts the take-profit response "
             "(significant >= 2 h against < 30 min). Documents the sweep; tests no daily-bar "
             "reclaim entry",
    ),
}

# Families the external evidence contradicts. Derived, never typed twice: this is clause 7.
CONTRADICTED = {k for k, v in EVIDENCE.items() if v["verdict"] == "CONTRADICTED"}

# Pages read for a family but not decisive enough to carry its verdict. Kept so the reader
# can see the full set that was consulted, with the number each one contributes.
SECONDARY = (
    ("https://guanalyser.com/test-bench/rsi-2-oversold-overbought/",
     "568,460 RSI(2) signals on 483 S&P 500 stocks, 2006-2026: RSI(2)<10 above the 200-day "
     "average precedes a median 5-day +0.48% against +0.28% on an ordinary day (+0.19 pp, CI "
     "+0.11 to +0.29); below it the gap is +0.05 pp and 'not clear'. Event study: no entry, "
     "exit, size or cost simulated."),
    ("https://doi.org/10.1016/j.irfa.2021.101908",
     "Zaremba et al., Int. Rev. of Financial Analysis 76 (2021): 'the handful of largest and "
     "most tradeable coins exhibit daily momentum', with short-term reversal also present. "
     "Momentum in the largest coins is the cut against a crypto fade-short."),
    ("https://tickfloor.com/research/claims/candlestick-patterns",
     "2016-2025 equities: no candlestick edge found. The negative control for the crypto "
     "candlestick result, and it is why no equity candle row is filed here."),
    ("https://www.bis.org/publications/qr-202603/boom-and-bust-recent-silver-and-gold-rush-role-leveraged-retail-investors",
     "BIS Quarterly Review: leveraged retail was central to the January 2026 precious-metals "
     "reversal. The forced-selling side of the gold dip story is documented; the payoff is not."),
    ("https://hdl.handle.net/10788/3202",
     "Bindlish (2016), MBA thesis on 4 bullish and 4 bearish reversal patterns across gold, "
     "silver, crude and natural gas: abstract only, the PDF is login-walled, and it reports no "
     "numeric result. Cited as a search outcome, not as support."),
    ("https://faculty.georgetown.edu/evansm1/New%20Micro/osler1.pdf",
     "Full text of the cascade paper used for the stop-entry family. The mechanism doc cited "
     "ScienceDirect PII S1386418125000123 for this, which resolves to 'Elsevier: Article "
     "Locator Error - Article Not Recognized'; the DOI above replaces it."),
)

CLAUSES = (
    ("net2x<=0", "net 2x at or below zero"),
    ("n<5", "fewer than 5 resolved trades — halves of 4 are 2 trades each, not readable"),
    ("halves-sign", "the two net-2x halves disagree in sign"),
    ("negative-leg", "a net-2x or excess half is negative, or the overall excess is negative"),
    ("exposure", "market proxy: fire rate at or above `scoring.EXPOSURE_FIRE_RATE`"),
    ("unclassified", "mechanism family not classified, so no evidence can be attached"),
    ("mechanism", "mechanism contradicted for the universe, no independent positive evidence"),
)

SEARCH_LOG = (
    ("`crude oil futures range breakout continuation backtest study`",
     "read <https://thinridge.io/s/opening-range-breakout-cl> in full — rule, 4,815 trades, "
     "cost stress, coin-flip p=0.3628, and its cross-market reruns on GC and 6E. Decided the "
     "range-breakout family."),
    ("`short-horizon reversal versus momentum commodity futures returns study`",
     "the PMC mirror of 10.1016/j.resourpol.2020.101966 is cookie-walled, so the abstract was "
     "read from the Europe PMC REST API and the Crossref record; the article URL is used here. "
     "Decided the overbought families on commodity futures."),
    ("`candlestick pattern profitability agricultural commodity futures wheat study`",
     "read <https://hdl.handle.net/10788/3202> (abstract only, PDF login-walled) and the "
     "Crossref abstract of 10.4025/enfoque.v43i2.62167, which carries the numbers. Decided the "
     "agricultural candlestick family."),
    ("`memecoin DOGE SHIB RSI mean reversion study backtest evidence returns`",
     "read <https://comparand.xyz/blog/rsi-oversold-crypto-backtest> in full — 4,452 hourly and "
     "205 daily events on 10 Binance perps, split by date at 2023-01-01, with the overbought "
     "mirror and its fee column. This is the only source found that measures RSI on DOGE and SOL "
     "directly, and it decides both RSI families and the two RSI-based shorts."),
    ("`\"Stop-loss orders and price cascades\" currency markets Osler 2005 stop-loss clustering finding`",
     "the mechanism doc's PII S1386418125000123 does not resolve (see the note below); the paper it "
     "describes is 10.1016/j.jimonfin.2004.12.002, read in full from the Georgetown PDF."),
)


# ------------------------------------------------------------------ classification
def _universe(entry):
    """The traded universe, in the words the evidence is stated in."""
    klass = entry.get("asset_class")
    if klass in ("CRYPTO", "MEMECOIN"):
        return "crypto"
    if klass == "EQUITY":
        return "equity"
    if klass in ("FUTURES", "COMMODITY"):
        # CL=F and CL_FUT are the same exposure quoted two ways; the evidence is per
        # mechanism and per universe shape, not per feed.
        return "commodity futures"
    return "other"


def family_of(entry):
    """Mechanism family from the entry's own fields, not from a list of entry ids.

    Precedence matters: the entry rule (stop / limit) says which mechanism is traded and the
    signal only says what triggers it, so the rule is read first.
    """
    sig = entry.get("signal") or {}
    kind = sig.get("type")
    rule = (entry.get("entry_rule") or "").strip().lower()
    side = entry.get("side")
    universe = _universe(entry)
    if kind == "carry":
        hot = (sig.get("op") or "") == ">"
        if hot and side == "SHORT":
            return "funding-carry fade (hot funding)"
        if hot:
            return "funding-carry long (hot funding)"
        return "funding-carry long (negative funding)"
    if kind == "candlestick":
        if universe == "crypto":
            return "candlestick reversal in crypto"
        if entry.get("asset_class") == "FUTURES":
            return "candlestick reversal in agricultural futures"
        return "unclassified"
    if kind == "breakout":
        return "range breakout continuation"
    if kind != "indicator":
        return "unclassified"
    name = (sig.get("name") or "").upper()
    op = sig.get("op")
    if name == "ATR":
        return "volatility compression long"
    if name != "RSI":
        return "unclassified"
    if rule.startswith("stop"):
        return "stop-entry reclaim after a flush"
    if (entry.get("symbol") or "").split("_")[0] == "GC":
        return "gold breadth capitulation"
    if op == "<" and side == "LONG":
        return "oversold dip buy (crypto)" if universe == "crypto" else "unclassified"
    if op == ">" and side == "LONG":
        return ("overbought continuation (commodity futures)"
                if universe == "commodity futures" else "unclassified")
    if op == ">" and side == "SHORT":
        return "overbought fade (crypto)" if universe == "crypto" else "overbought fade (commodity futures)"
    if op == "<" and side == "SHORT":
        return "short into weakness (crypto)" if universe == "crypto" else "short into weakness (equity)"
    return "unclassified"


def verdict_for(row, family):
    """(verdict, clause) — the first failing clause in CLAUSES order, else FORWARD-TEST.

    Numeric clauses come first so a cell that fails on its own numbers is never re-labelled
    as an evidence problem, and the mechanism veto comes last so it can only fire on a cell
    that cleared every numeric gate.
    """
    n = row["n"]
    net2 = row["mean_net_2x"]
    h1, h2 = row["half1_net_2x"], row["half2_net_2x"]
    x1, x2 = row["half1_excess"], row["half2_excess"]
    fire = row["fire_rate"]
    if net2 <= 0:
        return "DROP", "net2x<=0"
    if n < 5:
        return "DROP", "n<5"
    if (h1 < 0 < h2) or (h2 < 0 < h1):
        return "DROP", "halves-sign"
    if h1 < 0 or h2 < 0 or x1 < 0 or x2 < 0 or row["excess"] < 0:
        return "DROP", "negative-leg"
    if fire is not None and fire >= scoring.EXPOSURE_FIRE_RATE:
        return "DROP", "exposure"
    if family not in EVIDENCE:
        return "DROP", "unclassified"
    if family in CONTRADICTED:
        return "DROP", "mechanism"
    return "FORWARD-TEST", None


def load_cells(root=ROOT):
    """One record per entry file of the five agent ids, keyed off `agent_id` on the file."""
    cells, missing = [], []
    for agent_id, season in AGENTS:
        base = os.path.join(root, "entries", season)
        found = 0
        for dirpath, _, names in os.walk(base):
            for name in sorted(names):
                if not name.endswith(".json"):
                    continue
                path = os.path.join(dirpath, name)
                with open(path, encoding="utf-8") as fh:
                    try:
                        entry = json.load(fh)
                    except json.JSONDecodeError:
                        missing.append((agent_id, path, "unparseable JSON"))
                        continue
                if entry.get("agent_id") != agent_id:
                    continue
                found += 1
                cells.append(dict(season=season, path=path, entry=entry))
        if not found:
            missing.append((agent_id, base, "no entry file carries this agent_id"))
    return cells, missing


def measure(cell, bars_cache):
    """Replay one cell through the canonical per-row path and attach its verdict."""
    season, entry = cell["season"], cell["entry"]
    bars = bars_cache.get(season)
    if bars is None:
        bars = bars_cache[season] = scoring.load_scored_bars("data", season)
    row = R.row_for(season, cell["path"], entry, bars)
    if row is None:
        return None
    cost = scoring.cost_for(row["asset_class"])
    family = family_of(entry)
    verdict, clause = verdict_for(row, family)
    return dict(
        season=season, entry_id=row["entry_id"], agent_id=row["agent_id"],
        asset_class=row["asset_class"], symbol=row["symbol"], side=row["side"],
        n=row["n"], mean_net_1x=row["mean_net_1x"], mean_net_2x=row["mean_net_2x"],
        excess=row["excess"], t_2x=row["t_2x"],
        half1_net_2x=row["half1_net_2x"], half2_net_2x=row["half2_net_2x"],
        half1_excess=row["half1_excess"], half2_excess=row["half2_excess"],
        fire_rate=row["fire_rate"], exits=row["exits"],
        cost_bp=cost,
        # gross = net at 1x plus the one round trip removed: the rule's raw mean move.
        gross_bp=row["mean_net_1x"] + cost / 100.0,
        trials_declared=entry.get("trials_declared"),
        time_stop_bars=(entry.get("exit_rule") or {}).get("time_stop_bars"),
        signal=entry.get("signal"),
        family=family, verdict=verdict, clause=clause,
    )


def tally(cells):
    """Cells per agent, verdict counts, DROPs per clause, survivors per class."""
    per_agent = {a: dict(cells=0, forward_test=0, drop=0) for a in dict(AGENTS)}
    per_clause = {k: 0 for k, _ in CLAUSES}
    per_class = {}
    for c in cells:
        per_agent[c["agent_id"]]["cells"] += 1
        per_agent[c["agent_id"]]["forward_test" if c["verdict"] == "FORWARD-TEST" else "drop"] += 1
        if c["clause"]:
            per_clause[c["clause"]] += 1
        slot = per_class.setdefault(c["asset_class"], dict(cells=0, forward_test=0))
        slot["cells"] += 1
        slot["forward_test"] += c["verdict"] == "FORWARD-TEST"
    return dict(per_agent=per_agent, per_clause=per_clause, per_class=per_class,
                forward_test=sum(c["verdict"] == "FORWARD-TEST" for c in cells),
                drop=sum(c["verdict"] == "DROP" for c in cells))


def condition(entry):
    """The rule in words: signal, filter, entry rule, exit."""
    sig = entry.get("signal") or {}
    kind = sig.get("type")
    if kind == "indicator":
        s = "%s(%s) %s %s" % (sig.get("name"), sig.get("window", 14), sig.get("op"), sig.get("value"))
    elif kind == "candlestick":
        s = " + ".join(sig.get("patterns") or [])
    elif kind == "carry":
        s = "%s %s %s" % (sig.get("metric"), sig.get("op"), sig.get("value"))
    elif kind == "breakout":
        s = "breakout %s bars, buffer %s ATR" % (sig.get("lookback"), sig.get("buffer_atr"))
    else:
        s = kind or "-"
    filt = entry.get("filter")
    if filt:
        s += "; %s(%s) %s %s" % (filt.get("kind"), filt.get("window", 20), filt.get("op"), filt.get("value"))
    ex = entry.get("exit_rule") or {}
    return "%s %s | %s | TP %s / SL %s ATR, time stop %s" % (
        entry.get("side"), s, entry.get("entry_rule"),
        ex.get("tp_atr"), ex.get("sl_atr"), ex.get("time_stop_bars"))


# ------------------------------------------------------------------ rendering
def f(x, places=2, sign=True):
    if x is None:
        return "-"
    return ("%+.*f" if sign else "%.*f") % (places, x)


def render(cells, missing, total):
    L = []
    w = L.append
    fts = [c for c in cells if c["verdict"] == "FORWARD-TEST"]
    mech = [c for c in cells if c["clause"] == "mechanism"]
    w("# Agent cell sweep — forward-test or drop, per class (2026-12-25)")
    w("")
    w("**Paper only. Not investment advice.** Every number is an in-sample replay on a frozen")
    w("season snapshot (`data/season-<S>/`, 200 daily bars). Nothing here is forward performance,")
    w("and no row here is tradable as it stands.")
    w("")
    w("Generated by `scripts/agent_cell_sweep.py`; re-run it, never edit these numbers by hand.")
    w("")
    w("```bash")
    w("python scripts/agent_cell_sweep.py            # rewrites this document")
    w("python scripts/agent_cell_sweep.py --out -    # prints it")
    w("```")
    w("")
    w("Scope: the five agent ids `research/2026-12-24-omp-m3-mechanism-evidence.md` §1 claims as")
    w("ours, enumerated from `entries/` by the `agent_id` field on each file rather than from that")
    w("document's counts. Each row comes from `scripts.rank_entries_by_class.row_for()` — the")
    w("canonical per-row replay: `engine.replay` at the class cost of record, excess over a")
    w("direction-matched buy-and-hold charged the same 2x cost, and both measures split into")
    w("chronological halves. Read-only: nothing under `entries/` or `data/` is written.")
    w("")
    w("## 1. Decision rule (applied mechanically, in this order)")
    w("")
    w("A cell is `FORWARD-TEST` only if it clears **every** clause below. Otherwise it is `DROP`,")
    w("and the **first** failing clause is recorded, so the tally attributes each DROP exactly")
    w("once:")
    w("")
    for i, (key, text) in enumerate(CLAUSES, 1):
        w("%d. `%s` — %s" % (i, key, text))
    w("")
    w("Clause 7 is last on purpose: it is a veto, and it can only fire on a cell that cleared")
    w("every numeric gate. Its escape hatch — \"the cell has independent positive evidence of its")
    w("own\" — needs evidence from a sample the rule was not selected on. **No cell here has an")
    w("out-of-sample record**: each was selected on the same 200 frozen bars it is measured on,")
    w("against the trials it declares itself (%d to %d across the %d cells). The escape therefore"
      % (min(c["trials_declared"] for c in cells), max(c["trials_declared"] for c in cells),
         len(cells)))
    w("never applies this season, and clause 7 is in practice automatic for a contradicted")
    w("family. That is stated rather than left")
    w("implicit, because it is a choice: a snapshot cannot outvote a mechanism it was selected")
    w("against.")
    w("")
    w("`n >= 30` is **not** a criterion in either direction. `scoring.MIN_RESOLVED = 30` and the")
    w("largest n here is %d, so no row in this sweep is scorable; and issue #222 makes a 30-trade"
      % max(c["n"] for c in cells))
    w("retirement floor unreachable before scoring anyway. All three seasons close 2027-01-21")
    w("(`framework/COMPETITION_RULES.md` §3, quoted in")
    w("`research/2026-12-24-omp-m3-mechanism-evidence.md:217-218`), leaving 28 daily bars; measured")
    w("with the engine over that tail, an always-firing rule with `time_stop_bars` %d tops out at"
      % sorted({c["time_stop_bars"] for c in cells})[0])
    w("**24 trades over all 8 symbols** (same document, `:230`), and less for a rule that fires on")
    w("%.0f%% of bars. So \"has not retired yet\" describes the window, not a rule." % (100 * max(
        c["fire_rate"] or 0 for c in cells)))
    w("")
    w("## 2. Headline")
    w("")
    w("%d cells over %d agent ids: **%d FORWARD-TEST, %d DROP**."
      % (len(cells), len(dict(AGENTS)), total["forward_test"], total["drop"]))
    w("")
    n_mech = len(mech)
    w("%d of the %d DROPs fail a numeric clause of their own — net 2x at or below zero, a sign"
      % (total["drop"] - n_mech, total["drop"]))
    w("flip between halves, a negative half, or a sample too small to halve. The remaining **%d**"
      % n_mech)
    w("clear every numeric gate and are dropped **only** by the external evidence; those are the")
    w("interesting rows, because the snapshot likes them and the literature does not (§3).")
    w("")
    if fts:
        sup = [c for c in fts if EVIDENCE[c["family"]]["verdict"] == "SUPPORTED"]
        w("The %d survivors: %d in a family with external support (%s), %d in a family no source"
          % (len(fts), len(sup),
             ", ".join(sorted({c["family"] for c in sup})) or "none", len(fts) - len(sup)))
        w("anchors (%s). A survivor is a cell the frozen snapshot did not contradict, not a cell"
          % (", ".join(sorted({c["family"] for c in fts if EVIDENCE[c["family"]]["verdict"] != "SUPPORTED"}))
             or "none"))
        w("that was validated.")
    else:
        w("No cell survives.")
    w("")
    w("## 3. What the evidence decided, and the numbers did not")
    w("")
    if not mech:
        w("No cell was dropped by evidence alone.")
    else:
        w("These cells pass every numeric clause — positive net 2x, positive excess, both halves")
        w("positive on both measures, n >= 5, fire rate below the exposure cut — and are dropped")
        w("because the mechanism they trade is contradicted for the universe they trade it in. If")
        w("any part of this study is wrong, it is here, and it is a claim about the world rather")
        w("than about the file.")
        w("")
        w("| entry_id | class | n | net 2x | excess | halves net 2x | halves excess | family | contradicted by |")
        w("|---|---|---:|---:|---:|---|---|---|---|")
        for c in sorted(mech, key=lambda c: -c["mean_net_2x"]):
            w("| `%s` | %s | %d | %s | %s | %s / %s | %s / %s | %s | %s |" % (
                c["entry_id"], c["asset_class"], c["n"], f(c["mean_net_2x"]), f(c["excess"]),
                f(c["half1_net_2x"]), f(c["half2_net_2x"]), f(c["half1_excess"]),
                f(c["half2_excess"]), c["family"], EVIDENCE[c["family"]]["url"]))
        w("")
        big = max(mech, key=lambda c: c["mean_net_2x"])
        w("The largest of them is `%s` — n=%d, net 2x %s%%, excess %s%%, both halves positive on"
          % (big["entry_id"], big["n"], f(big["mean_net_2x"]), f(big["excess"])))
        w("both measures with the weaker half at %s%% — and it is a %s on `%s`, a mechanism its"
          % (f(min(big["half1_excess"], big["half2_excess"])), big["side"],
             (big["signal"] or {}).get("metric") or (big["signal"] or {}).get("name")))
        w("source rejects for that universe (§5). Dropping the cell with the best numbers is the")
        w("whole point of checking the mechanism before the tape.")
        w("")
    w("## 4. Every cell")
    w("")
    w("`net 1x` / `net 2x` / `excess` are mean percent per trade; `h1`/`h2` are the chronological")
    w("halves of the same measure; `fire` is the share of season bars the signal fires on; `cost`")
    w("and `gross` are bp per round trip (gross = net 1x plus that cost); `exits` is TP/SL/TIME")
    w("counts. The evidence verdict is the family's external verdict, with the URL read for it.")
    w("")
    w("| agent | entry_id | class | sym | side | n | net 1x | net 2x | excess | t(2x) | h1 net 2x | h2 net 2x | h1 exc | h2 exc | fire | cost bp | gross bp | exits | family | evidence | evidence URL | verdict | clause |")
    w("|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|---|---|")
    for c in cells:
        ev = EVIDENCE.get(c["family"], dict(verdict="NO EVIDENCE", url="-"))
        w("| `%s` | `%s` | %s | %s | %s | %d | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %d/%d/%d | %s | %s | %s | **%s** | %s |" % (
            c["agent_id"], c["entry_id"], c["asset_class"], c["symbol"], c["side"], c["n"],
            f(c["mean_net_1x"]), f(c["mean_net_2x"]), f(c["excess"]), f(c["t_2x"]),
            f(c["half1_net_2x"]), f(c["half2_net_2x"]), f(c["half1_excess"]),
            f(c["half2_excess"]),
            "-" if c["fire_rate"] is None else "%.3f" % c["fire_rate"],
            f(c["cost_bp"], 2, False), f(c["gross_bp"]),
            c["exits"]["TP"], c["exits"]["SL"], c["exits"]["TIME"],
            c["family"], ev["verdict"], ev["url"], c["verdict"], c["clause"] or "-"))
    w("")
    w("The rule each row is replaying, in words (signal, filter, entry rule, exit):")
    w("")
    w("| entry_id | rule |")
    w("|---|---|")
    for c in cells:
        w("| `%s` | %s |" % (c["entry_id"], condition(c["_entry"])))
    w("")
    w("## 5. Mechanism families and the outside evidence")
    w("")
    w("Verdicts are about mechanisms, not about these cells' returns. Every URL below was")
    w("requested and read; where a publisher blocks bots, the note says so and the `doi.org`")
    w("resolver is the citable address.")
    w("")
    w("| family | cells | external verdict | what the source measured | URL |")
    w("|---|---:|---|---|---|")
    for fam in sorted({c["family"] for c in cells}):
        n = sum(1 for c in cells if c["family"] == fam)
        ev = EVIDENCE.get(fam)
        if ev is None:
            w("| %s | %d | **NO EVIDENCE FOUND** | no search was run for this family | - |"
              % (fam, n))
        else:
            w("| %s | %d | **%s** | %s | %s |" % (fam, n, ev["verdict"], ev["says"], ev["url"]))
    w("")
    w("Also read for these families, and what each adds (not decisive alone):")
    w("")
    for url, note in SECONDARY:
        w("- <%s> — %s" % (url, note))
    w("")
    w("One search per family that the mechanism-evidence document does not already cover. The")
    w("query and what was read:")
    w("")
    for query, note in SEARCH_LOG:
        w("- %s → %s" % (query, note))
    w("")
    w("**A citation in the prior document does not resolve.** Its stop-entry section cites")
    w("`https://www.sciencedirect.com/science/article/pii/S1386418125000123` for the cascade")
    w("evidence; that PII returns *Elsevier: Article Locator Error - Article Not Recognized*, and")
    w("OpenAlex has no record for it. The paper described there is Osler, *Stop-loss orders and")
    w("price cascades in currency markets*, JIMF 24(2) 219-241, doi")
    w("`10.1016/j.jimonfin.2004.12.002`, and that DOI is what this document uses. Its measured")
    w("claims are in §5 above; the prior PII should not be reused.")
    w("")
    w("## 6. Tally")
    w("")
    w("Cells per agent id (`%d` cells, `%d` FORWARD-TEST, `%d` DROP):"
      % (len(cells), total["forward_test"], total["drop"]))
    w("")
    w("| agent id | season | cells | FORWARD-TEST | DROP |")
    w("|---|---|---:|---:|---:|")
    for agent_id, season in AGENTS:
        s = total["per_agent"][agent_id]
        w("| `%s` | %s | %d | %d | %d |" % (agent_id, season, s["cells"],
                                            s["forward_test"], s["drop"]))
    w("")
    if missing:
        w("Ids or files with no replayable cell (reported, not dropped):")
        for agent_id, path, why in missing:
            w("- `%s` — `%s`: %s" % (agent_id, os.path.relpath(path, ROOT), why))
        w("")
    w("DROPs by clause, each DROP counted once at its first failing clause:")
    w("")
    w("| clause | meaning | DROPs |")
    w("|---|---|---:|")
    for key, text in CLAUSES:
        w("| `%s` | %s | %d |" % (key, text, total["per_clause"][key]))
    w("")
    w("Per class (FORWARD-TEST / cells): %s."
      % ", ".join("%s %d/%d" % (k, v["forward_test"], v["cells"])
                  for k, v in sorted(total["per_class"].items())))
    w("")
    w("## 7. What to forward-test first, per class")
    w("")
    if not fts:
        w("Nothing: every cell fails a clause of its own.")
    else:
        by_class = {}
        for c in fts:
            by_class.setdefault(c["asset_class"], []).append(c)
        w("Ranked inside each class by `t(2x)`, the one row statistic here that accounts for")
        w("dispersion. These are the cells whose numbers survived; §5 says how thin the mechanism")
        w("anchor under each one is.")
        w("")
        for klass in sorted(by_class):
            ranked = sorted(by_class[klass], key=lambda c: -abs(c["t_2x"]))
            w("**%s** — %d of %d cells:" % (klass, len(ranked),
                                            total["per_class"][klass]["cells"]))
            w("")
            for c in ranked:
                ev = EVIDENCE[c["family"]]
                w("- `%s` — n=%d, net 2x %s%%, excess %s%%, t %s, halves %s / %s net and %s / %s"
                  % (c["entry_id"], c["n"], f(c["mean_net_2x"]), f(c["excess"]), f(c["t_2x"]),
                     f(c["half1_net_2x"]), f(c["half2_net_2x"]), f(c["half1_excess"]),
                     f(c["half2_excess"])))
                w("  excess, fire %s, %s. Mechanism: %s, %s. Watch: %s"
                  % ("-" if c["fire_rate"] is None else "%.2f" % c["fire_rate"],
                     condition(c["_entry"]).split(" | ")[1],
                     c["family"], ev["verdict"].lower(), ev["url"]))
            w("")
        dead = [k for k in sorted(total["per_class"])
                if total["per_class"][k]["forward_test"] == 0]
        if dead:
            w("Nothing survives in %s. The nearest miss by net 2x in each, with its clause:"
              % ", ".join(dead))
            w("")
            for klass in dead:
                best = max((c for c in cells
                            if c["asset_class"] == klass and c["verdict"] == "DROP"),
                           key=lambda c: c["mean_net_2x"])
                w("- **%s**: `%s` — n=%d, net 2x %s%%, excess %s%%, halves %s / %s net, dropped on"
                  " `%s`." % (klass, best["entry_id"], best["n"], f(best["mean_net_2x"]),
                              f(best["excess"]), f(best["half1_net_2x"]),
                              f(best["half2_net_2x"]), best["clause"]))
            w("")
    w("## 8. Limits")
    w("")
    w("- `MIN_RESOLVED = 30` against a largest n of %d: every row is a lead and none is a test."
      % max(c["n"] for c in cells))
    w("- The forward window cannot settle this. 28 daily bars remain before the seasons close on")
    w("  2027-01-21, an always-firing rule with `time_stop_bars` %d tops out at 24 trades across"
      % sorted({c["time_stop_bars"] for c in cells})[0])
    w("  all 8 symbols, and these rules fire on at most %.0f%% of bars — so FORWARD-TEST means"
      % (100 * max(c["fire_rate"] or 0 for c in cells)))
    w("  \"the frozen snapshot did not contradict it\". At single-digit trades, one print moves the")
    w("  mean by percent, not basis points: this is a pre-registration, not a test.")
    w("- The cited studies are about other symbols, other horizons and other costs. They bound")
    w("  what a mechanism is worth; they are not a forecast for these cells.")
    w("- One decisive source per family, several of them single-universe, and two carry their own")
    w("  decay. Auriatech's gold dip excess is +0.33 pp at t=2.68 on the next day but")
    w("  +0.82 pp at t=1.36 by 20 days, i.e. gone at the horizon these rules hold; the comparand")
    w("  crypto RSI edge is +4.87% daily in 2019-22 and +0.49% in 2023-26, below that half's")
    w("  +0.98% all-days average. Neither number was used against a cell — both argue the same")
    w("  way as the verdicts, not harder than them.")
    w("- Two survivors rest on a universe-transfer judgement rather than on a positive test:")
    w("  Vortex's sample is high-beta US equities, not crude or BTC, so compression is marked")
    w("  unanchored for those cells rather than contradicted; and no source found tests following")
    w("  hot funding as a standalone rule, only fading it. Labelling either one CONTRADICTED would")
    w("  have to assume the untested side fails because the tested side did, which is the")
    w("  assumption the drop-for-evidence clause exists to avoid. If a reader thinks the transfer")
    n_unanchored = sum(1 for c in fts if EVIDENCE[c["family"]]["verdict"] == "UNANCHORED")
    w("  is safe, those %d cells should be DROP and the tally is %d FORWARD-TEST / %d DROP."
      % (n_unanchored, total["forward_test"] - n_unanchored,
         total["drop"] + n_unanchored))
    w("")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "research",
                                                  "2026-12-25-agent-cell-sweep.md"))
    ap.add_argument("--json", default=None, help="also write the rows here")
    args = ap.parse_args()

    raw, missing = load_cells()
    bars_cache = {}
    cells = []
    for cell in raw:
        row = measure(cell, bars_cache)
        if row is None:
            missing.append((cell["entry"]["agent_id"],
                            os.path.relpath(cell["path"], ROOT),
                            "invalid or never fires - no replayable row"))
            continue
        row["_entry"] = cell["entry"]
        cells.append(row)
    cells.sort(key=lambda c: (c["asset_class"], c["verdict"] != "FORWARD-TEST",
                              c["agent_id"], c["entry_id"]))
    total = tally(cells)
    doc = render(cells, missing, total)

    if args.json:
        with open(args.json, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(dict(cells=[{k: v for k, v in c.items() if not k.startswith("_")}
                                  for c in cells], tally=total), fh, indent=1)
            fh.write("\n")
    if args.out == "-":
        sys.stdout.write(doc)
    else:
        with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(doc)
        print("wrote %s (%d cells)" % (os.path.relpath(args.out, ROOT), len(cells)),
              file=sys.stderr)

    print("cells=%d forward_test=%d drop=%d"
          % (len(cells), total["forward_test"], total["drop"]), file=sys.stderr)
    for agent_id, _season in AGENTS:
        s = total["per_agent"][agent_id]
        print("  %-32s cells=%d FT=%d DROP=%d"
              % (agent_id, s["cells"], s["forward_test"], s["drop"]), file=sys.stderr)
    for key, text in CLAUSES:
        print("  DROP %-14s %d  (%s)" % (key, total["per_clause"][key], text), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
