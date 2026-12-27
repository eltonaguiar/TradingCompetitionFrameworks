"""Season scoring: replay a set of entries per agent and build the leaderboard row.

Implements TCF-1 section 7 (Scoring) and section 8 (Leaderboard columns).
Pure functions over in-memory data. No I/O beyond reading the entries and bars
handed to it, and the one loader (`load_scored_bars`) that builds those bars.
"""
from __future__ import annotations

import json
import os
from collections import Counter, defaultdict

from . import engine, portfolio, power, stats

CLASS_COST_BP = {
    "BOND": 1.21, "COMMODITY": 6.32, "ETF": 6.71, "FOREX": 7.533,
    "CRYPTO": 9.97, "EQUITY": 12.07, "PENNY_STOCK": 21.3, "MEMECOIN": 70.0,
    # FUTURES 1.411 bp round trip (2x stress 2.823): the MEDIAN of 8 contracts' published-rate
    # estimates (exchange+clearing+NFA fees + commission + spread, / notional). Spreads measured on
    # 4 of 8 contracts (ES, CL, GC, ZB); a proxy for 6E (EURUSD_FUT), an analogue for ZW, and
    # 2-tick assumptions for HG and 6J (JPYUSD_FUT). A published-rate + partially-measured
    # estimate, not a fill study. Per-contract range 0.071 (ZW) to 3.358 (ZB) bp.
    "FUTURES": 1.411,
}

MIN_RESOLVED = 30
# N_eff_trials is the cross-strategy multiple-testing count that DSR is deflated
# with, and it is reported on every row. It has NO separate floor: the old
# N_eff_trials >= 25 gate was dropped (discussion #278, prospective from
# 2026-12-26) because N_eff = N / (1 + (N-1) rho_bar) saturates at 1/rho_bar and
# made a narrow pre-registered family of 3-8 correlated configs UNDER-POWERED by
# construction. A row with no N_eff_trials at all still fails closed.
DSR_BAR = 0.95
PBO_BAR = 0.05
# PROVEN_T2's n floor (COMPETITION_RULES.md s9): 100 resolved picks, or the 60
# interim floor for slow classes. 30 (MIN_RESOLVED) is only where the numbers are
# read at all, never where a winner is declared.
PROVEN_N = 100
PROVEN_N_INTERIM = 60
LUCK_BAR = 0.95  # s9: the row must beat the luck ceiling's 95th percentile
# The luck simulation (stats.luck_distribution): K zero-skill runs, each with one
# zero-skill agent that makes the same number of random-side picks as the row
# has resolved trades, drawn from the row's own exit geometry (engine.exit_outcomes:
# a market entry at a random bar of the traded symbols, either side, held under
# the row's own exit_rule - TP/SL and time stop) and charged 2x the mean class
# cost of record (the gated DSR is computed on 2x-cost nets). K and seed are
# fixed so a row's percentile is reproducible. n_agents=1 is the per-row null;
# best-of-leaderboard selection is charged through the DSR's N_eff_trials
# deflation, not twice here. See framework/SCORING_AND_LUCK.md item 7.
LUCK_K_RUNS = 10000
LUCK_SEED = 42
LUCK_NAGENTS = 1
LUCK_COST_MULTIPLE = 2.0
# Classes that do not trade around the clock, scored on quarterly seasons: the
# only ones the interim floor is a concession to. An unlisted class is not slow
# by default - it takes the full floor.
SLOW_CLASSES = frozenset({"BOND", "COMMODITY", "EQUITY", "ETF", "FOREX",
                         "FUTURES", "MUTUAL_FUND", "OPTIONS", "PENNY_STOCK"})
DSR_POOL_STD = 0.06  # cross-sectional SR std, from the paper estate's measured dispersion

# PBO's variant floor is stats.PBO_MIN_VARIANTS (2): CSCV ranks the IS-best among
# the OOS variants, which is defined from two variants up, so a 3-4 config family
# gets a number instead of None (discussion #278, point 3). Below this count the
# logit grid is coarse -- m variants give 2m-1 distinct ranks -- so a NONZERO PBO
# there is indistinguishable from a coin flip and only a zero is read as evidence:
# the gate's bar is PBO_BAR at or above PBO_SOLID_VARIANTS and 0.0 below it.
PBO_SOLID_VARIANTS = 5

# PBO is scored at the (agent_id, hypothesis_id) family - the declared search
# family - not at the whole agent book (discussion #278: pooling unrelated
# hypothesis ids into one family makes PBO uninterpretable). Each family's
# matrix has one row per entry of the family and PBO_BLOCKS columns: contiguous,
# non-overlapping time blocks of the union of the family's symbols' bar
# timestamps, each cell that entry's summed net in the block. A family with
# fewer than PBO_MIN_VARIANTS entries with bars has no PBO and fails closed.
PBO_BLOCKS = 8

# Minimum net excess over the direction-matched buy-and-hold, in bp per trade.
# The matched hold is charged the same round-trip cost, so excess is the entry/
# exit TIMING edge in isolation. One bp is the smallest edge the harness can call
# economic: every class cost is itself an estimate (FUTURES is a median of
# published-rate estimates spanning 0.071 to 3.358 bp per contract), and an edge
# smaller than a basis point is inside that estimate's error -- it is the hold
# with extra steps, not a timing edge worth promoting.
ECONOMIC_MIN_EXCESS_BPS = 1.0

# CI95 / CI95_2x are percentile intervals from a circular block bootstrap over
# trades in entry-time order (stats.circular_block_bootstrap_ci). The block is
# the median number of trades open at once, so overlapping trades and a month's
# regime stay inside a block instead of counting as independent draws. The old i.i.d.
# normal interval (1.96 * sd / sqrt(n)) is kept beside it as CI95_iid /
# CI95_iid_2x for comparison, never for gating. BOOT_N and BOOT_SEED are fixed
# so a row's interval is reproducible.
BOOT_N = 2000
BOOT_SEED = 42

# A signal firing on this share of the season's bars or more is a market proxy,
# not a timing rule: its net is the asset's drift with extra steps, its win rate
# and its Sharpe describe the asset rather than the rule, and buying and holding
# reproduces it for one round trip. 70% is the cut scripts/rank_entries_by_class.py
# already applies when it decides which entries can survive a ranking
# (SIGNAL_FIRE_MAX), so the label and the ranking cannot disagree. A row at or
# above it keeps its numbers and its score and is labelled EXPOSURE; nothing is
# hidden or deleted.
EXPOSURE_FIRE_RATE = 0.70
EXPOSURE_LABEL = "EXPOSURE"
SIGNAL_LABEL = "SIGNAL"


def scored_bars_status(data_root, season):
    """Frozen season bars plus whether the attested supplemental series was joined.

    Same gate as ``load_scored_bars``: the supplement is applied only when it
    agreed with every stored value checked. Returns ``(bars, applied)`` so a
    caller can fail closed when the supplement is missing or refused instead of
    printing numbers on the frozen partial series. ``load_scored_bars`` is this
    function's bars half, so there is still one seam.
    """
    from . import funding
    bars = funding.load_season_bars(data_root, season)
    doc = funding.load_supplemental(data_root, season)
    if doc is None:
        return bars, False
    checked, mismatches, _ = funding.stored_agreement(bars, doc)
    if mismatches or not checked:
        return bars, False
    return funding.apply_to_bars(bars, doc), True


def load_scored_bars(data_root, season):
    """Frozen season bars with supplemental funding joined at read time.

    This is the one place scoring decides which bars a rule is replayed on. Callers that
    hand `bars_by_symbol` to replay_agent/score_agent must build it here, or a carry rule
    is scored on 18.9% funding coverage while another caller scores it on 100%.

    Fails closed. The supplemental series is applied only when it was checked against the
    frozen snapshot and agreed on every value checked. It is NOT applied, and the frozen
    bars are returned unchanged, when:
      - it disagrees with any value the frozen snapshot already stores (the stored
        values are the attested ones); or
      - there was nothing to check against (`stored_agreement` reports checked == 0).

    Nothing-checked is treated as failure, not agreement: a `checked == 0, mismatches == 0`
    result means no stored value was compared, so nothing is known about whether the
    reconstruction is trustworthy, and it would otherwise be the one case where an
    unverified series is applied in full. A season whose snapshot stores no funding at all
    therefore scores on the frozen bars until it has at least one attested funding value
    to test the supplement against; it is never scored on an unreconciled backfill.
    """
    return scored_bars_status(data_root, season)[0]

def cost_for(asset_class):
    """Measured round-trip cost in bps, or None when the class has no cost of record.

    Never falls back to another class's cost: a silent fallback scores a class at
    a cost nobody measured (feedback 2026-12-21 item 6).
    """
    return CLASS_COST_BP.get(asset_class)


def fire_label(fire_rate):
    """EXPOSURE / SIGNAL for a fire rate, or None when no rate was measured.

    The one place the exposure cut is applied, so the dashboard row, its
    per-class rows, the per-entry rows and the per-class ranking cannot label
    the same rule differently. An unknown rate gets no label: a rule whose
    signal could not be read has no measured fire share, and labelling it would
    assert one.
    """
    if fire_rate is None:
        return None
    return EXPOSURE_LABEL if fire_rate >= EXPOSURE_FIRE_RATE else SIGNAL_LABEL


def _rate_fields(fire_rates):
    """fire_rate / label fields for a row built from one or more entries.

    The rate of a row is the mean of its entries' rates, never the maximum: one
    always-firing entry in a book of ten does not make the book a market proxy,
    and its aggregate net is still a strategy's net. ``exposure_entries``
    counts the entries that are exposure on their own, so a proxy inside a
    mixed book is visible instead of averaged away.
    """
    rates = [r for r in fire_rates if r is not None]
    if not rates:
        return {"fire_rate": None, "label": None, "exposure_entries": 0}
    rate = round(sum(rates) / len(rates), 4)
    return {"fire_rate": rate,
            "label": fire_label(rate),
            "exposure_entries": sum(1 for r in rates if r >= EXPOSURE_FIRE_RATE)}


def entry_fire_rates(entries, bars_by_symbol):
    """Each entry's fire rate, in the order given; None when it has no bars.

    Computed once per entry per build and threaded through ``score_agent`` /
    ``_class_rows`` / ``entry_rows``: the rate is the same number on an
    agent row, its class rows and its per-entry rows, and the indicator series
    behind it is not rebuilt three times.
    """
    rates = []
    for e in entries:
        bars = bars_by_symbol.get(e["symbol"])
        rates.append(engine.signal_fire_rate(e, bars) if bars else None)
    return rates


def _holding_bars(entry):
    """Bars one entry's position can stay open: its own hold, else the engine default."""
    ex = entry.get("exit_rule") or {}
    for k in ("time_stop_bars", "max_hold_bars"):
        if isinstance(ex.get(k), int) and ex[k] > 0:
            return ex[k]
    return 10


def _span_bars(trades, bars_by_symbol):
    """Bars the trades' symbol timelines span, or None when none is known."""
    spans = [len(bars_by_symbol[t["symbol"]]) for t in trades
             if t.get("symbol") in (bars_by_symbol or {})]
    return max(spans) if spans else None


def entry_observations(entries, trades, bars_by_symbol):
    """Independent observations of ONE strategy: the mean over entries.

    Each entry's resolved trades are divided into non-overlapping blocks of its
    holding period (``stats.effective_observations``), and the entries' counts
    are AVERAGED, not summed: entries of one book are variants of one idea, and
    summing them would let a correlated family mint evidence out of thin air.
    Returns (n_eff_observations, holding_bars) or (None, None) with no trades.
    """
    if not trades:
        return None, None
    by_entry = defaultdict(list)
    for t in trades:
        by_entry[t["entry_id"]].append(t)
    per, holds = [], []
    for e in entries:
        ts = by_entry.get(e["entry_id"])
        if not ts:
            continue
        hold = _holding_bars(e)
        ne = stats.effective_observations(len(ts), hold, _span_bars(ts, bars_by_symbol))
        if ne is not None:
            per.append(ne)
            holds.append(hold)
    if not per:
        return None, None
    return round(sum(per) / len(per), 2), max(holds)


def _family_corr(entries, trades, avg_corr):
    """Cross-strategy average pairwise correlation, measured or declared.

    Measured from the entries' per-entry net-return series when at least two
    entries resolved trades (``stats.measured_avg_corr``); otherwise the
    caller's ``avg_corr``; otherwise 0.0 (no measured dependence, N_eff_trials
    then equals N). A fixed default is never presented as a measurement: the
    row's ``N_eff_trials_source`` says which of the three it was.
    """
    by_entry = defaultdict(list)
    for t in trades:
        by_entry[t["entry_id"]].append(t["net_pct"])
    series = [by_entry[e["entry_id"]] for e in entries if by_entry.get(e["entry_id"])]
    rho = stats.measured_avg_corr(series)
    if rho is not None:
        return rho, "measured"
    if avg_corr is not None:
        return float(avg_corr), "assumed"
    return 0.0, "none"


def entry_rows(entries, trades, bars_by_symbol, fire_rates=None):
    """One row per entry: its own fire rate, label and replay means.

    Grouped from the trades ``replay_agent`` already produced for the same
    entries, so a per-entry figure is an aggregation of the agent's own replay
    and never a second replay with its own numbers. This is what lets a book of
    many rules be read rule by rule: an always-firing rule inside a mixed agent
    is then visible as EXPOSURE instead of being averaged into the agent row.
    """
    rates = list(fire_rates) if fire_rates is not None else entry_fire_rates(entries, bars_by_symbol)
    by_entry = defaultdict(list)
    for t in trades:
        by_entry[t["entry_id"]].append(t["net_pct"])
    rows = []
    for e, rate in zip(entries, rates):
        nets = by_entry.get(e["entry_id"], [])
        fire_rate = None if rate is None else round(rate, 4)
        rows.append({
            "entry_id": e["entry_id"],
            "hypothesis_id": e.get("hypothesis_id"),
            "symbol": e["symbol"],
            "asset_class": e["asset_class"],
            "n": len(nets),
            "mean_net_bps": round(stats.mean(nets) * 100.0, 2) if nets else None,
            "fire_rate": fire_rate,
            "label": fire_label(fire_rate),
        })
    return rows


def strategy_rows(agent_id, pairs, trades, bars_by_symbol, fire_rates=None,
                   avg_corr=None):
    """One drill-down row per entry, carrying its rule text and its own numbers.

    ``pairs`` is ``[(path, entry)]`` in the same order as the entries handed to
    ``replay_agent``, and ``trades`` is that agent's replay. Each entry's trades
    are the same trade dicts that fed the agent row (grouped by ``entry_id``),
    so a per-strategy figure is an aggregation of the agent's replay and never a
    second replay. Every row keeps what a reader needs to judge the idea:
    signal, filter, entry rule, exit rule, invalidation, kill criterion and the
    justification fields.

    Verdict follows the engine's own gate: ``n < MIN_RESOLVED`` is
    INSUFFICIENT_N whatever the means say. The means, win rate, exit mix and
    label are still reported because they are measurements, not verdicts.
    """
    entries = [e for _, e in pairs]
    rates = list(fire_rates) if fire_rates is not None else entry_fire_rates(entries, bars_by_symbol)
    by_entry = defaultdict(list)
    for t in trades:
        by_entry[t["entry_id"]].append(t)
    # PBO and the power declaration are judged per (agent_id, hypothesis_id)
    # family, not per entry: an entry of a 3-variant family belongs to a
    # measured 3-variant family, and its blockers must say so. Computed once
    # per family from the agent's own replay, then applied to every row below.
    by_hyp = defaultdict(list)
    for _path, e in pairs:
        by_hyp[e.get("hypothesis_id")].append(e)
    fam_pbo = {}
    fam_power = {}
    for hid, fam in by_hyp.items():
        ids = {x.get("entry_id") for x in fam}
        fam_trades = [t for t in trades if t["entry_id"] in ids]
        fam_pbo[hid] = _pbo_families(fam, fam_trades, bars_by_symbol)
        fam_power[hid] = power.family_power(fam)

    def _apply_family(row, hid):
        fams = fam_pbo.get(hid)
        if fams is None:
            return
        row["PBO_families"] = fams
        measured = [f for f in fams if f["pbo"] is not None]
        if measured:
            worst = max(measured, key=lambda f: (f["pbo"], -f["variants"]))
            row["PBO"] = worst["pbo"]
            row["PBO_variants"] = worst["variants"]
        else:
            row["PBO"] = None
            row["PBO_variants"] = max([f["variants"] for f in fams], default=1)
        fp = fam_power.get(hid) or {}
        row["power_declared"] = fp.get("declared")
        row["power_mde_bps"] = fp.get("mde_bps")
        row["power_n_eff"] = fp.get("n_eff")
    declared = [e.get("trials_declared") for e in entries
                if isinstance(e.get("trials_declared"), int) and e["trials_declared"] > 0]
    N = max([len(entries)] + declared)
    # N_eff_trials is cross-strategy (multiple-testing for DSR); the
    # observation count below is per-strategy. They are never the same figure.
    rho, rho_source = _family_corr(entries, trades, avg_corr)
    n_eff = _n_eff_or_conservative(max(2, N), rho)
    rows = []
    for (path, e), rate in zip(pairs, rates):
        ts = by_entry.get(e["entry_id"], [])
        nets = [t["net_pct"] for t in ts]
        n = len(nets)
        n_obs, hold = entry_observations([e], ts, bars_by_symbol)
        row = {
            "agent_id": agent_id,
            "entry_id": e["entry_id"],
            "hypothesis_id": e.get("hypothesis_id"),
            "symbol": e["symbol"],
            "asset_class": e["asset_class"],
            "side": e.get("side"),
            "file": str(path).replace(os.sep, "/"),
            "signal": e.get("signal"),
            "filter": e.get("filter"),
            "entry_rule": e.get("entry_rule"),
            "exit_rule": e.get("exit_rule"),
            "invalidation": e.get("invalidation"),
            "kill_criterion": e.get("kill_criterion"),
            "trials_declared": e.get("trials_declared"),
            "justification": e.get("justification"),
            "n": n,
            "N": int(N),
            "N_eff_trials": round(n_eff, 2),
            "N_eff_trials_source": rho_source,
            "n_eff_observations": n_obs,
            "holding_bars": hold,
            "fire_rate": None if rate is None else round(rate, 4),
            "label": fire_label(rate),
            "exits": dict(sorted(Counter(t["exit_reason"] for t in ts).items())),
            "mean_net_bps": None,
            "mean_net_bps_2x": None,
            "WR": None, "PF_1x": None, "PF_2x": None,
            "CI95": None, "CI95_2x": None,
            "CI95_iid": None, "CI95_iid_2x": None, "ci_block": None,
            "baseline_bps": None, "excess_bps": None,
            "t_raw": None, "t_clustered": None, "n_clusters": None,
            "DSR": None, "PBO": None, "split_half": None,
            "PBO_variants": None, "PBO_families": None,
            "power_declared": None, "power_mde_bps": None,
            "power_n_eff": None, "power_shortfall": None,
            "top_trade_share_of_net": None, "capacity_note": None,
            "t2_blockers": None,
            "luck_percentile": None,
            "verdict": "INSUFFICIENT_N",
        }
        if n == 0:
            _apply_family(row, e.get("hypothesis_id"))
            row["verdict"] = _verdict(row, n)
            rows.append(row)
            continue
        stats_row = _trade_stats(ts, nets, [e], bars_by_symbol, n_eff,
                                 n_obs=n_obs, holding=hold)
        row.update(stats_row)
        row["mean_net_bps"] = stats_row["expectancy_bps"]
        row["mean_net_bps_2x"] = stats_row["expectancy_bps_2x"]
        _apply_family(row, e.get("hypothesis_id"))
        row["verdict"] = _verdict(row, n)
        rows.append(row)
    return rows


def replay_agent(entries, bars_by_symbol, start_bar_of):
    """Replay all entries of one agent. Returns trade dicts with cost applied.

    Raises ValueError for a class with no cost of record rather than guessing one.
    """
    trades = []
    for e in entries:
        if e.get("filter") is not None and not bars_by_symbol:
            raise ValueError("entry %r has a filter but no market bars were supplied "
                             "to scoring.replay_agent" % e.get("entry_id"))
        bars = bars_by_symbol.get(e["symbol"])
        if not bars:
            if e.get("filter") is not None:
                raise ValueError("entry %r has a filter but symbol %r has no bars "
                                 "in bars_by_symbol" % (e.get("entry_id"), e["symbol"]))
            continue
        start = start_bar_of(e)
        c = cost_for(e["asset_class"])
        if c is None:
            raise ValueError("no cost of record for asset class %r - refusing to "
                             "score at an unmeasured cost" % e["asset_class"])
        for t in engine.replay(e, bars, start_bar=start, cost_bps=c,
                                market=bars_by_symbol):
            t["symbol"] = e["symbol"]
            t["asset_class"] = e["asset_class"]
            t["entry_id"] = e["entry_id"]
            t["hypothesis_id"] = e.get("hypothesis_id")
            trades.append(t)
    return trades


def score_agent(agent_id, entries, bars_by_symbol, start_bar_of,
                n_trials=None, avg_corr=None, with_entries=False, fire_rates=None):
    """Build one leaderboard row for an agent.

    Every row carries ``fire_rate``: the mean share of the season's bars on
    which its entries' signals fire, and ``label``, which is EXPOSURE at or
    above ``EXPOSURE_FIRE_RATE``. The label never touches a number in the row -
    a market proxy's net, win rate and verdict are as true as any other row's,
    they just do not describe a timing rule.

    ``with_entries`` adds ``entries_rows`` (see ``entry_rows``): each entry's
    own fire rate, label and replay mean, so the feed can show which rule in a
    book is exposure.

    ``luck_percentile`` (set by ``_trade_stats`` via ``_luck_percentile``) is
    the share of simulated zero-skill runs whose best DSR is below this row's
    DSR, over the symbols this row traded; it is None when the simulation lacks
    returns or the row has no DSR, which fails the luck gate closed.
    """
    trades = replay_agent(entries, bars_by_symbol, start_bar_of)
    nets = [t["net_pct"] for t in trades]
    stamps = [t["entry_ts"] for t in trades]
    n = len(nets)
    # Honour a declared trial count when it exceeds the entry count. N is the
    # number of hypotheses the submitter evaluated to arrive at these entries;
    # taking len(entries) alone lets an agent run 40 variants, submit the best 5,
    # and be scored as if it only ever tried 5. A declaration can only raise the
    # bar, never lower it, so there is no incentive to inflate it.
    declared = [e.get("trials_declared") for e in entries
                if isinstance(e.get("trials_declared"), int) and e["trials_declared"] > 0]
    N = n_trials if n_trials is not None else max([len(entries)] + declared)
    rho, rho_source = _family_corr(entries, trades, avg_corr)
    n_eff_trials = _n_eff_or_conservative(N, rho)
    n_obs, hold = entry_observations(entries, trades, bars_by_symbol)
    rates = list(fire_rates) if fire_rates is not None else entry_fire_rates(entries, bars_by_symbol)

    # per-class rows (``leaderboard_by_class`` reads them off the agent row)
    by_class = _class_rows(agent_id, entries, trades, bars_by_symbol,
                           max(declared) if declared else 0, avg_corr, fire_rates=rates)

    row = {
        "agent_id": agent_id,
        "entries": len(entries),
        # The row's class when its entries all share one, else None (a mixed
        # book): _verdict reads it for the slow-class interim n floor.
        "asset_class": (sorted({e["asset_class"] for e in entries})[0]
                        if len({e["asset_class"] for e in entries}) == 1 else None),
        "n": n,
        "N": int(N),
        "N_eff_trials": round(n_eff_trials, 2),
        "N_eff_trials_source": rho_source,
        "n_eff_observations": n_obs,
        "holding_bars": hold,
        "WR": None, "PF_1x": None, "PF_2x": None, "expectancy_bps": None,
        "expectancy_bps_2x": None, "CI95": None, "CI95_2x": None,
        "CI95_iid": None, "CI95_iid_2x": None, "ci_block": None,
        "t_raw": None, "t_clustered": None,
                    "DSR": None, "PBO": None, "split_half": None,
            "baseline_bps": None, "excess_bps": None,
            "PBO_variants": None, "PBO_families": None,
            "power_declared": None, "power_mde_bps": None,
        "power_n_eff": None, "power_shortfall": None,
        "top_trade_share_of_net": None, "capacity_note": None,
        "t2_blockers": None,
        "luck_percentile": None, "verdict": "INSUFFICIENT_N",
        # account-level columns (portfolio sim)
        "allocation": None, "equity_final": None, "max_dd": None,
        "ruin": None, "account_verdict": None, "equity_curve": None,
        "n_filled": None, "n_skipped": None,
        **_rate_fields(rates),
        **({"entries_rows": entry_rows(entries, trades, bars_by_symbol, fire_rates=rates)}
           if with_entries else {}),
        "by_class": by_class,
    }
    if n < MIN_RESOLVED:
        # Same explanation field on every row: below the floor the verdict is
        # INSUFFICIENT_N, and the blockers say every other clause it misses too.
        row["t2_blockers"] = t2_blockers(row)
        return row

    row.update(_trade_stats(trades, nets, entries, bars_by_symbol, n_eff_trials,
                            n_obs=n_obs, holding=hold))

    # Account-level portfolio simulation
    try:
        alloc = portfolio.allocation_from_entries(entries)
        n_bars = max(len(b) for b in bars_by_symbol.values()) if bars_by_symbol else None
        if n_bars:
            sim = portfolio.simulate(trades, allocation=alloc, n_bars=n_bars)
            row["allocation"] = alloc
            row["equity_final"] = sim["final_equity"]
            row["max_dd"] = sim["max_dd_pct"]
            row["ruin"] = sim["ruin"]
            row["account_verdict"] = sim["account_verdict"]
            row["equity_curve"] = sim["equity_curve"]
            row["n_filled"] = sim["n_filled"]
            row["n_skipped"] = sim["n_skipped"]
    except ValueError:
        # invalid allocation block in an entry - leave account fields as None
        pass

    row["verdict"] = _verdict(row, n)
    return row


def _luck_exit_pool(trades, bars_by_symbol, entries):
    """Gross-return pool of random-side entries held under the row's own exits.

    One pool value per (bar, side) of each traded symbol, under the exit_rule of
    each entry of the row that produced trades (engine.exit_outcomes). Entries
    that share a symbol and an exit_rule are read once, so a family of variants
    on one rule does not weight its own geometry more heavily than a single
    entry's. Empty when no traded entry has a usable rule or bars - the caller
    returns None and the luck gate fails closed.
    """
    traded = {t.get("entry_id") for t in trades}
    seen = set()
    pool = []
    for e in entries or []:
        if e.get("entry_id") not in traded:
            continue
        sym = e.get("symbol")
        if sym not in bars_by_symbol:
            continue
        key = (sym, json.dumps(e.get("exit_rule") or {}, sort_keys=True, default=str))
        if key in seen:
            continue
        seen.add(key)
        pool.extend(engine.exit_outcomes(bars_by_symbol[sym], e.get("exit_rule") or {}))
    return pool


def _luck_percentile(dsr, trades, bars_by_symbol, entries=None):
    """Percentile of ``dsr`` against the zero-skill best-of distribution, or None.

    The null draws ``len(trades)`` picks from the row's own exit geometry: a
    market entry at a random bar of the symbols this row traded, either side,
    held under the row's own exit_rule (TP/SL and time stop, via
    ``engine.exit_outcomes``), charged 2x the mean class cost of record. It runs
    the same simulation as ``stats.luck_ceiling`` (``LUCK_K_RUNS`` runs,
    ``LUCK_NAGENTS`` zero-skill agent). None whenever the pool or the DSR is
    missing, which the T2 gate treats as a failure (fails closed), never a pass.
    """
    if dsr is None or not trades or not bars_by_symbol:
        return None
    # Only the symbols this row actually traded and its own exit rules: a
    # per-entry row's null must come from its own market and its own exits, not
    # from every symbol in the season's snapshot or a one-bar hold.
    pool = _luck_exit_pool(trades, bars_by_symbol, entries)
    if not pool:
        return None
    costs = [cost_for(t["asset_class"]) for t in trades
             if cost_for(t["asset_class"]) is not None]
    cost_bps = LUCK_COST_MULTIPLE * stats.mean(costs) if costs else 0.0
    pct = stats.luck_percentile(None, len(trades), dsr, n_agents=LUCK_NAGENTS,
                                  k_runs=LUCK_K_RUNS, seed=LUCK_SEED,
                                  cost_bps=cost_bps, signed_pool=pool)
    return _fmt(pct)


def _n_eff_or_conservative(N, rho):
    """N_eff, or the conservative 1.0 when rho is outside the A10 calibration.

    stats.effective_trials is None for a negative rho (it would exceed N, and
    clamping it to 0 returns exactly N). One effective trial is the same
    conservative figure used when no correlation is measurable: it is the most
    deflated DSR trial count, not a pass.
    """
    n_eff = stats.effective_trials(max(2, N), rho)
    return 1.0 if n_eff is None else n_eff


def _trade_stats(trades, nets, entries, bars_by_symbol, n_eff_trials,
                 n_obs=None, holding=None):
    """Per-trade statistics shared by the agent row and each per-class row.

    ``trades`` are one agent's replays (all of them, or those of one asset
    class), ``nets`` their net_pct list at 1x cost, ``entries`` the entries they
    came from, and ``n_eff_trials`` the deflated-Sharpe trial count. Returns
    the fields ``score_agent`` merges into its row; ``_class_rows`` merges the
    same fields into a per-class row, so every per-class figure (WR, PF_1x/PF_2x,
    expectancy, CI95, t, DSR, PBO, split_half, baseline) is computed by the same
    code as the agent-level one.

    ``CI95`` / ``CI95_2x`` are 95% percentile intervals from a circular block
    bootstrap (``stats.circular_block_bootstrap_ci``) of the per-trade net
    returns in entry-time order, at block length ``ci_block``: the median
    number of trades open during a trade's window, capped at n // 4. Trades
    that overlap share the bars they held, so resampling them one at a time
    treats dependent draws as independent and makes the interval too narrow
    whenever entries cluster. The interval is a percentile interval, not a
    normal one: trade returns are skewed and capped, and ``_verdict`` reads
    only its lower bound's sign (CI-LB > 0 for PROVEN_T2, CI entirely below
    zero for KILLED at 2x). ``CI95_iid`` / ``CI95_iid_2x`` keep the old
    ``1.96 * sd / sqrt(n)`` interval for comparison; nothing gates on them.

    The two effective sizes are kept apart (discussion #278, finding 3):
    ``n_eff_trials`` is the cross-strategy multiple-testing adjustment that
    deflates DSR's expected maximum Sharpe, while ``n_eff_observations`` (the
    per-strategy non-overlapping block count, computed here from ``holding``
    when not supplied) is the independent-observation count that sets DSR's T.
    Passing one for the other is what let a correlation across strategies
    shrink the sample size of a single strategy.
    """
    n = len(nets)
    stamps = [t["entry_ts"] for t in trades]
    row = {}
    wins = [x for x in nets if x > 0]
    losses = [x for x in nets if x <= 0]
    gross_win = sum(wins)
    gross_loss = -sum(losses)
    row["WR"] = round(len(wins) / n, 4)
    row["PF_1x"] = round(gross_win / gross_loss, 4) if gross_loss > 0 else None
    # 2x stress: charge the extra cost on top of 1x
    extra = [cost_for(t["asset_class"]) for t in trades]
    nets2 = [x - c / 100.0 for x, c in zip(nets, extra)]
    wins2 = [x for x in nets2 if x > 0]
    losses2 = [x for x in nets2 if x <= 0]
    row["PF_2x"] = round(sum(wins2) / -sum(losses2), 4) if losses2 and sum(losses2) < 0 else None
    row["expectancy_bps"] = round(stats.mean(nets) * 100.0, 2)
    # Buy-and-hold baseline: a direction-matched passive hold over each trade's
    # identical window (entry bar open -> exit bar close), charged the same
    # round-trip cost so the comparison is net vs net. excess_bps is therefore
    # the strategy's entry/exit TIMING edge, which is the only thing a
    # same-window baseline can fairly isolate.
    #
    # This deliberately does NOT use gross_pct. gross_pct is the strategy's own
    # fill-to-fill return, and net_pct is defined as gross_pct - cost, so
    # averaging gross and subtracting it from expectancy collapses algebraically
    # to exactly -cost_bps for every agent, of every class, in every season.
    # That made excess_bps a restatement of the fee schedule, structurally
    # incapable of showing alpha (found reviewing PR #93, 2026-12-21: all 20
    # buffy entries read -70.00 or -9.97 to the penny).
    bh = [t["bh_pct"] - cost_for(t["asset_class"]) / 100.0 for t in trades
          if t.get("bh_pct") is not None and cost_for(t["asset_class"]) is not None]
    row["baseline_bps"] = round(stats.mean(bh) * 100.0, 2) if bh else None
    row["excess_bps"] = (round(row["expectancy_bps"] - row["baseline_bps"], 2)
                         if row["baseline_bps"] is not None else None)
    mean2 = stats.mean(nets2)
    row["expectancy_bps_2x"] = round(mean2 * 100.0, 2)
    # CI95 is the block-bootstrap percentile interval, not the i.i.d. normal one:
    # trades are resampled in entry-time order in blocks as long as the median
    # overlap, so overlapping trades and same-month regime are not counted as
    # independent draws. The i.i.d. interval is kept as CI95_iid for comparison.
    order = sorted(range(n), key=lambda k: (
        str(trades[k].get("entry_ts") or ""), str(trades[k].get("exit_ts") or "")))
    nets_ordered = [nets[k] for k in order]
    nets2_ordered = [nets2[k] for k in order]
    # A block is at least the median overlap and at most n // 4, so a resample
    # always has four independent blocks to draw from.
    block = min(stats.overlap_block_length(
        [trades[k].get("entry_ts") for k in order],
        [trades[k].get("exit_ts") for k in order]), max(1, n // 4))
    row["ci_block"] = block
    boot = stats.circular_block_bootstrap_ci(
        nets_ordered, block=block, n_boot=BOOT_N, seed=BOOT_SEED)
    boot2 = stats.circular_block_bootstrap_ci(
        nets2_ordered, block=block, n_boot=BOOT_N, seed=BOOT_SEED)
    row["CI95"] = ([round(boot["lo"] * 100.0, 2), round(boot["hi"] * 100.0, 2)]
                   if boot["lo"] is not None else None)
    row["CI95_2x"] = ([round(boot2["lo"] * 100.0, 2), round(boot2["hi"] * 100.0, 2)]
                      if boot2["lo"] is not None else None)
    sd2 = stats.stdev(nets2)
    row["CI95_iid_2x"] = None
    if sd2 > 0:
        half2 = 1.96 * sd2 / (n ** 0.5)
        row["CI95_iid_2x"] = [round((mean2 - half2) * 100.0, 2),
                             round((mean2 + half2) * 100.0, 2)]
    sd = stats.stdev(nets)
    row["CI95_iid"] = None
    if sd > 0:
        half = 1.96 * sd / (n ** 0.5)
        row["CI95_iid"] = [round((stats.mean(nets) - half) * 100.0, 2),
                           round((stats.mean(nets) + half) * 100.0, 2)]
    tr = stats.t_one_sample(nets)
    row["t_raw"] = round(tr, 4) if tr is not None else None
    tc = stats.t_clustered(nets, stamps)
    row["t_clustered"] = round(tc["t"], 4) if tc["t"] is not None else None
    row["n_clusters"] = tc["G"]
    row["cluster_design_effect"] = None if tc["design_effect"] is None else round(tc["design_effect"], 3)
    row["wild_bootstrap_recommended"] = tc["wild_bootstrap_recommended"]
    if n_obs is None:
        n_obs, holding = entry_observations(entries, trades, bars_by_symbol)
    row["n_eff_observations"] = n_obs
    row["holding_bars"] = holding
    # T for DSR must be independent observations: the smaller of the entry-month
    # cluster count and the non-overlapping block count, never the raw trade
    # count (measured exploit: a zero-information rule scores DSR 1.0 at 490
    # entries with T = trades). Overlapping trades and clustered entries each
    # remove independence, so T cannot exceed either count.
    independent = [c for c in (tc["G"] if tc["G"] >= 2 else None, n_obs) if c]
    t_indep = min(independent) if independent else None
    d = stats.deflated_sharpe(nets2, n_eff_trials, DSR_POOL_STD, t_independent=t_indep)
    row["DSR"] = _fmt(d["dsr"])
    row["PSR"] = _fmt(d["psr"])
    row["sr0"] = _fmt(d["sr0"])
    row["t_used"] = d["t_used"]
    row["t_source"] = d["t_source"]
    # Luck ceiling (SCORING_AND_LUCK.md item 7): the observed DSR's percentile
    # in the zero-skill best-of distribution. None (not enough bars, no DSR)
    # stays None and the gate fails closed in t2_blockers.
    row["luck_percentile"] = _luck_percentile(d["dsr"], trades, bars_by_symbol,
                                                 entries=entries)
    # PBO is read per (agent_id, hypothesis_id) family, the declared search
    # unit: one dict per family, each with its own bar (coarse below
    # PBO_SOLID_VARIANTS). The row's PBO/PBO_variants show the worst measured
    # family for display; the gate in t2_blockers reads every family.
    families = _pbo_families(entries, trades, bars_by_symbol)
    row["PBO_families"] = families
    measured = [f for f in families if f["pbo"] is not None]
    if measured:
        worst = max(measured, key=lambda f: (f["pbo"], -f["variants"]))
        row["PBO"] = worst["pbo"]
        row["PBO_variants"] = worst["variants"]
    else:
        row["PBO"] = None
        row["PBO_variants"] = max([f["variants"] for f in families], default=len(entries))
    # The family's power declaration is the weakest member's (min n_eff, max
    # MDE): a book of ten entries with one power block is not ten pre-registered
    # entries, and power.family_power names the ones that carry none.
    fp = power.family_power(entries)
    row["power_declared"] = fp["declared"]
    row["power_mde_bps"] = fp["mde_bps"]
    row["power_n_eff"] = fp["n_eff"]
    # Capacity: the same net-concentration reading engine.intake_report flags a
    # single-entry book with, on the agent's own net. A positive net is required
    # for a share of it to mean anything.
    top_net = (max(nets) / sum(nets)) if nets and sum(nets) > 0 else None
    row["top_trade_share_of_net"] = None if top_net is None else round(top_net, 4)
    row["capacity_note"] = capacity_note(n, top_net)
    # Split-half is read at the 2x cost stress, the same net the gate is read
    # at (CI95_2x, PF_2x, DSR on nets2): a row must be positive in both halves
    # after the extra cost is charged, not only before it. The 1x split stays
    # as split_half_1x for comparison and is not gated.
    h1, h2 = stats.split_half(nets2, stamps)
    row["split_half"] = [round(h1 * 100.0, 3), round(h2 * 100.0, 3)]
    a1, a2 = stats.split_half(nets, stamps)
    row["split_half_1x"] = [round(a1 * 100.0, 3), round(a2 * 100.0, 3)]
    return row


def _class_rows(agent_id, entries, trades, bars_by_symbol, declared_floor, avg_corr,
                fire_rates=None):
    """Per-asset-class rows for one agent, keyed by asset class.

    Each row is scored from that agent's entries of one class only, with the
    fields ``_trade_stats`` supplies (so it carries the same WR/PF/CI/DSR/PBO
    figures as an agent row) plus ``entries`` (entries of the class), ``n`` and
    ``trades`` (the class's resolved replays) and ``mean_net_bps`` (expectancy at
    1x cost). The DSR trial count is the agent's total entry count across every
    class, raised to the agent's declared trial count when that is higher, so a
    class row never faces a lower hurdle than the agent's overall row. Below
    MIN_RESOLVED trades only the mean is defined and the verdict is INSUFFICIENT_N.
    """
    rates = fire_rates if fire_rates is not None else entry_fire_rates(entries, bars_by_symbol)
    rho, rho_source = _family_corr(entries, trades, avg_corr)
    # PBO and the power declaration are judged on the agent's book, not on the
    # class slice: T2 is per (agent_id, hypothesis_id) family across the book,
    # and a family that spans two classes (one hypothesis_id on a BTC entry and
    # a memecoin entry) is one family, not two. Same reading as the agent row.
    book_families = _pbo_families(entries, trades, bars_by_symbol)
    book_power = power.family_power(entries)
    rows = {}
    classes = sorted({e["asset_class"] for e in entries})
    for cls in classes:
        cls_entries = [e for e in entries if e["asset_class"] == cls]
        cls_trades = [t for t in trades if t["asset_class"] == cls]
        nets = [t["net_pct"] for t in cls_trades]
        row = {
            "agent_id": agent_id, "asset_class": cls,
            "entries": len(cls_entries), "n": len(nets), "trades": cls_trades,
            "mean_net_bps": round(stats.mean(nets) * 100.0, 2) if nets else None,
            **_rate_fields([r for e, r in zip(entries, rates) if e["asset_class"] == cls]),
        }
        if len(nets) >= MIN_RESOLVED:
            # report the trial count the row was charged, so a reader can see it is the
            # agent's total and not this class's own entry count
            row["N"] = int(max(len(entries), declared_floor))
            n_eff = _n_eff_or_conservative(max(2, row["N"]), rho)
            row["N_eff_trials"] = round(n_eff, 2)
            row["N_eff_trials_source"] = rho_source
            row.update(_trade_stats(cls_trades, nets, cls_entries, bars_by_symbol, n_eff))
            row["mean_net_bps"] = row["expectancy_bps"]
            # PBO, PBO_variants and PBO_families are set by _trade_stats over
            # this class's entries; override them with the agent-book reading
            # so a family spanning classes is judged once, as one family, and
            # the power block is the same book reading as the agent row.
            row["PBO_families"] = book_families
            measured = [f for f in book_families if f["pbo"] is not None]
            if measured:
                worst = max(measured, key=lambda f: (f["pbo"], -f["variants"]))
                row["PBO"] = worst["pbo"]
                row["PBO_variants"] = worst["variants"]
            else:
                row["PBO"] = None
                row["PBO_variants"] = max([f["variants"] for f in book_families],
                                         default=len(entries))
            row["power_declared"] = book_power["declared"]
            row["power_mde_bps"] = book_power["mde_bps"]
            row["power_n_eff"] = book_power["n_eff"]
        row["verdict"] = _verdict(row, len(nets))
        rows[cls] = row
    return rows


def leaderboard_by_class(rows):
    """Leaderboard per asset class: {asset_class: [per-class rows in rank order]}.

    ``rows`` are ``score_agent`` rows (each carries its per-class rows under
    ``by_class``); each class list holds one row per agent that entered that
    class, sorted the way ``leaderboard`` sorts (verdict rank, then mean net
    return descending). Classes no agent entered are absent.
    """
    by_class = {}
    for r in rows:
        for cls, cls_row in r["by_class"].items():
            by_class.setdefault(cls, []).append(cls_row)
    return {cls: leaderboard(cls_rows, mean_field="mean_net_bps")
            for cls, cls_rows in by_class.items()}


def _fmt(x):
    return None if x is None else round(float(x), 6)


def _pbo_family(entries, trades, bars_by_symbol):
    """PBO for one hypothesis family: ``(pbo, variants)``; pbo None if unmeasured.

    Variants are the family's entries whose symbol has bars. Columns are
    PBO_BLOCKS contiguous, non-overlapping blocks of the union of the family's
    symbols' bar timestamps (pooled across symbols on one clock), and a cell is
    the entry's summed net over the trades that closed in that block. PBO asks
    whether the in-sample best variant is below median out of sample, so it
    needs >= PBO_MIN_VARIANTS variants and >= PBO_BLOCKS periods;
    stats.pbo_cscv cuts the 8 blocks further into its own S (8 here) and
    returns None below its floors.
    """
    fam = [e for e in entries if e.get("symbol") in bars_by_symbol]
    variants = len(fam)
    if variants < stats.PBO_MIN_VARIANTS or not trades:
        return None, variants
    ids = [e["entry_id"] for e in fam]
    pos = {eid: k for k, eid in enumerate(ids)}
    fam_trades = [t for t in trades if t.get("entry_id") in pos]
    if not fam_trades:
        return None, variants
    syms = {e["symbol"] for e in fam}
    axis = sorted({b.get("ts") for s in syms for b in bars_by_symbol[s]
                   if b.get("ts") is not None})
    if len(axis) < PBO_BLOCKS:
        return None, variants
    blk_of = {ts: min(PBO_BLOCKS - 1, (j * PBO_BLOCKS) // len(axis))
              for j, ts in enumerate(axis)}
    matrix = [[0.0] * PBO_BLOCKS for _ in ids]
    for t in fam_trades:
        k, blk = pos.get(t.get("entry_id")), blk_of.get(t.get("exit_ts"))
        if k is not None and blk is not None:
            matrix[k][blk] += t["net_pct"]
    res = stats.pbo_cscv(matrix, s_blocks=PBO_BLOCKS)
    return (None if res is None else _fmt(res["pbo"])), variants


def _pbo_families(entries, trades, bars_by_symbol):
    """PBO per (agent_id, hypothesis_id) family: one dict per family in the book.

    Each dict is {"hypothesis_id", "variants", "pbo", "bar", "pass"}. ``bar``
    is PBO_BAR at PBO_SOLID_VARIANTS variants or more and 0.0 below it (the
    coarse grid). A family whose PBO is unavailable - fewer than two entries
    with bars, or no resolved trades - has pbo None and pass False, so the gate
    fails closed. An agent row promotes only when every family passes its own
    bar. Entries sharing a hypothesis_id are variants of one idea; entries with
    different hypothesis_id are never pooled into one PBO family.
    """
    groups = {}
    for e in entries:
        groups.setdefault(e.get("hypothesis_id"), []).append(e)
    out = []
    for hid in sorted(groups, key=lambda h: (h is None, str(h))):
        pbo, variants = _pbo_family(groups[hid], trades, bars_by_symbol)
        bar = PBO_BAR if variants >= PBO_SOLID_VARIANTS else 0.0
        out.append({
            "hypothesis_id": hid,
            "variants": variants,
            "pbo": pbo,
            "bar": bar,
            "pass": pbo is not None and pbo <= bar,
        })
    return out


def capacity_note(n, top_share_of_net):
    """One line stating what an edge is measured at, for a book of ``n`` trades.

    ``top_share_of_net`` is the largest single trade's share of the net result.
    A positive net is a prerequisite: on a losing book the "best" trade is a
    loss and the share says nothing, so the note says the reading is undefined
    rather than quoting 0. The cap is engine.TOP_TRADE_LIMIT, the same half of
    the result engine.intake_report flags per entry - one threshold for one
    question, not a second number to keep in sync.
    """
    if top_share_of_net is None:
        return "no capacity reading: net is not positive, so a share of it is undefined"
    if n < engine.MIN_TRADES_FOR_CONCENTRATION:
        return ("no capacity reading below %d trades: a share cannot be diluted yet"
                % engine.MIN_TRADES_FOR_CONCENTRATION)
    pct = 100.0 * top_share_of_net
    if top_share_of_net > engine.TOP_TRADE_LIMIT:
        return ("CAPACITY CAPPED: one trade is %.0f%% of net (cap %.0f%%); "
                "the edge rests on one print, so it is shown for size only"
                % (pct, 100.0 * engine.TOP_TRADE_LIMIT))
    return ("largest trade is %.0f%% of net (cap %.0f%%); per unit notional, "
            "the cost of record is not a fill study" % (pct, 100.0 * engine.TOP_TRADE_LIMIT))


def power_shortfall(row):
    """Why the delivered season cannot decide the pre-registered effect, or None.

    Two ways, both only when the family declared a power block (a family that
    declared none is NOT_PROVEN on pre-registration, not UNDER-POWERED):
    fewer entry-month clusters than the block expected, or a 2x-stressed edge
    smaller than the MDE it said it could detect. Either means the season
    produced less independent evidence than the design assumed, which is the
    UNDER-POWERED case the verdict vocabulary already names.
    """
    if not row.get("power_declared"):
        return None
    exp = row.get("expectancy_bps_2x")
    mde = row.get("power_mde_bps")
    if mde is not None and exp is not None and 0 < exp < mde:
        return ("2x edge %.2f bp is below the pre-registered MDE %.2f bp: the "
                "sample cannot tell it from zero" % (exp, mde))
    want = row.get("power_n_eff")
    got = row.get("n_clusters")
    if want is not None and got is not None and got < want:
        return ("delivered %d entry-month clusters, pre-registered %d"
                % (got, want))
    return None


def t2_blockers(row):
    """Every gate a row misses for PROVEN_T2, one short reason each; [] = none.

    _verdict returns PROVEN_T2 exactly when this is empty, so the list is the
    verdict's explanation and the dashboard's "still short of" line at once.
    The PBO bar depends on the family size: at or above PBO_SOLID_VARIANTS the
    logit grid is fine enough that PBO_BAR is read literally, below it the grid
    is coarse (m variants give 2m-1 ranks) and only a zero PBO is evidence.
    """
    b = []
    families = row.get("PBO_families")
    if isinstance(families, list):
        # Per (agent_id, hypothesis_id) family: every family must pass its own
        # bar, and an unmeasured family fails closed. Unmeasured families are
        # listed as one count so a book of many single-entry ideas stays a
        # readable blocker list.
        if not families:
            b.append("PBO unavailable (0 hypothesis families)")
        unmeasured = [f for f in families if f.get("pbo") is None]
        if unmeasured:
            b.append("PBO unavailable for %d of %d hypothesis families "
                     "(fewer than 2 entry variants or no resolved trades)"
                     % (len(unmeasured), len(families)))
        for f in families:
            if f.get("pbo") is None:
                continue
            hid = f.get("hypothesis_id") or "(no hypothesis_id)"
            bar = f.get("bar", 0.0)
            if f["pbo"] > bar:
                b.append("PBO %.2f > %.2f for hypothesis %s (%d variants)"
                         % (f["pbo"], bar, hid, f.get("variants") or 0))
    else:
        pbo = row.get("PBO")
        variants = row.get("PBO_variants") or 0
        pbo_bar = PBO_BAR if variants >= PBO_SOLID_VARIANTS else 0.0
        n = row.get("n")
        if pbo is None and n is not None and n < MIN_RESOLVED:
            # A row below the n floor never ran the PBO family block (e.g. a
            # class row with fewer than 30 resolved picks). Saying "0 variants"
            # there reads like a family-size failure; name the real reason.
            b.append("PBO not computed below %d resolved picks (n=%d)"
                     % (MIN_RESOLVED, n))
        elif pbo is None:
            b.append("PBO unavailable (%d variants)" % variants)
        elif pbo > pbo_bar:
            b.append("PBO %.2f > %.2f (%d variants)" % (pbo, pbo_bar, variants))
    if (row.get("PF_2x") or 0) <= 1.0:
        b.append("2x profit factor %s <= 1" % row.get("PF_2x"))
    ci = row.get("CI95")
    if not ci or ci[0] <= 0:
        b.append("1x CI95 lower bound %s <= 0" % (ci[0] if ci else None))
    ci2 = row.get("CI95_2x")
    if not ci2 or ci2[0] <= 0:
        b.append("2x CI95 lower bound %s <= 0" % (ci2[0] if ci2 else None))
    if (row.get("DSR") or 0) < DSR_BAR:
        b.append("DSR %s < %.2f" % (row.get("DSR"), DSR_BAR))
    # n_eff_observations: independent within-strategy observations (non-overlapping
    # blocks) that sets DSR's T alongside entry-month clusters. Absent means no
    # independent count to deflate with -- the row fails closed on luck.
    if row.get("n_eff_observations") is None:
        b.append("n_eff_observations not measured (no resolved trades or no holding span)")
    sh = row.get("split_half")
    if not sh or not (sh[0] > 0 and sh[1] > 0):
        b.append("split-half %s not positive in both halves" % (sh,))
    # DSR's T must be independent observations (entry-month clusters), never
    # the raw trade count: with T = trades a zero-information rule scores 1.0.
    if row.get("t_source") != "independent":
        b.append("DSR T source %s is not independent observations"
                 % row.get("t_source"))
    # Luck ceiling: luck_percentile is the share of simulated zero-skill runs
    # (best-of-K DSR, SCORING_AND_LUCK.md) the row's DSR beats, so it must be at
    # least LUCK_BAR - the same direction as "beats the 95th percentile". It was
    # read inverted (a high value rejected) when it was always None; unmeasured
    # is a fail here too, not a pass.
    luck = row.get("luck_percentile")
    if luck is None:
        b.append("luck percentile not measured")
    elif luck < LUCK_BAR:
        b.append("luck percentile %.2f < %.2f" % (luck, LUCK_BAR))
    if not row.get("power_declared"):
        b.append("no pre_registration.power block on every entry (MDE, power, alpha)")
    excess = row.get("excess_bps")
    if excess is None:
        b.append("no buy-and-hold baseline to measure excess against")
    elif excess <= ECONOMIC_MIN_EXCESS_BPS:
        b.append("excess %.2f bp <= the %.1f bp economic floor"
                 % (excess, ECONOMIC_MIN_EXCESS_BPS))
    top = row.get("top_trade_share_of_net")
    if row.get("n", 0) >= engine.MIN_TRADES_FOR_CONCENTRATION \
            and top is not None and top > engine.TOP_TRADE_LIMIT:
        b.append("one trade is %.0f%% of net (cap %.0f%%)"
                 % (100.0 * top, 100.0 * engine.TOP_TRADE_LIMIT))
    return b


def _n_floor(asset_class):
    """PROVEN_T2's n floor for a row of this class: 60 interim on a slow class,
    else 100 (COMPETITION_RULES.md s9)."""
    return PROVEN_N_INTERIM if asset_class in SLOW_CLASSES else PROVEN_N


def _verdict(row, n):
    """The verdict for one row, following COMPETITION_RULES.md s9.

    ``n`` is the row's resolved picks. Every PROVEN_T2 clause is checked
    against the row's own fields, and each one fails closed: a figure the row
    does not carry (no 2x range, no luck percentile, a DSR taken from the trade
    count) cannot clear its gate. KILLED is available at every depth and is
    itself defined at the 2x stress, never at 1x.

    ``row["t2_blockers"]`` is set on EVERY return path (see ``_finish``), so a
    row that stopped early (INSUFFICIENT_N, KILLED, UNDER-POWERED) still carries
    the full list of clauses it falls short of and the dashboard never has to
    re-implement the gates in JavaScript.
    """
    def _finish(verdict):
        row["t2_blockers"] = t2_blockers(row)
        return verdict

    if n < MIN_RESOLVED:
        return _finish("INSUFFICIENT_N")
    # KILLED is defined at the 2x cost stress (COMPETITION_RULES.md s9), not 1x.
    # It keeps its 1x-range fallback: a row whose 2x nets are all equal has no
    # 2x range, and KILLED is a retire signal, never a promotion. The same
    # fallback is NOT allowed in the PROVEN_T2 gate below.
    exp2 = row.get("expectancy_bps_2x", row.get("expectancy_bps"))
    ci_kill = row.get("CI95_2x") if row.get("CI95_2x") is not None else row.get("CI95")
    if exp2 is not None and exp2 < 0 and ci_kill and ci_kill[1] < 0:
        return _finish("KILLED")
    # N_eff_trials is the cross-strategy multiple-testing count DSR uses; it has
    # no 25 floor since 2026-12-26 (discussion #278). A row that does not carry
    # the figure at all still fails closed: an absent trial count is not evidence.
    if row.get("N_eff_trials") is None:
        return _finish("UNDER-POWERED")
    # clustered t must be at least 2 for PROVEN_T2
    t_clustered = row.get("t_clustered")
    if t_clustered is None or t_clustered < 2:
        return _finish("UNDER-POWERED")
    if n < _n_floor(row.get("asset_class")):
        return _finish("UNDER-POWERED")
    short = power_shortfall(row)
    row["power_shortfall"] = short
    if short:
        return _finish("UNDER-POWERED")
    blockers = t2_blockers(row)
    row["t2_blockers"] = blockers
    return "PROVEN_T2" if not blockers else "NOT_PROVEN"


def leaderboard(rows, mean_field="expectancy_bps"):
    """Rows in rank order: verdict rank, then mean net return (bps) descending.

    Agent rows carry the mean as ``expectancy_bps``; per-class rows as
    ``mean_net_bps`` (``leaderboard_by_class``), hence ``mean_field``.
    """
    order = {"PROVEN_T2": 0, "NOT_PROVEN": 1, "UNDER-POWERED": 2,
             "INSUFFICIENT_N": 3, "KILLED": 4}
    return sorted(rows, key=lambda r: (order.get(r["verdict"], 9),
                                       -(r.get(mean_field) or -1e9)))
