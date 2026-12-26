"""Season scoring: replay a set of entries per agent and build the leaderboard row.

Implements TCF-1 section 7 (Scoring) and section 8 (Leaderboard columns).
Pure functions over in-memory data. No I/O beyond reading the entries and bars
handed to it, and the one loader (`load_scored_bars`) that builds those bars.
"""
from __future__ import annotations

import os
from collections import Counter, defaultdict

from . import engine, portfolio, stats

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
# Floor on N_eff_trials (independent hypotheses), NOT on trades or observations:
# N_eff_trials = N / (1 + (N-1) rho_bar) saturates at 1/rho_bar, so a narrow
# family whose variants correlate at rho_bar still needs ~floor*rho_bar declared
# trials. A pre-registered family of 3-8 configs is therefore UNDER-POWERED for
# PROVEN_T2 by construction unless its variants are close to independent; the
# family route to T2 is pooled multi-season evidence, not a smaller floor.
N_EFF_FLOOR = 25
DSR_BAR = 0.95
PBO_BAR = 0.05
DSR_POOL_STD = 0.06  # cross-sectional SR std, from the paper estate's measured dispersion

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
    from . import funding
    bars = funding.load_season_bars(data_root, season)
    doc = funding.load_supplemental(data_root, season)
    if doc is None:
        return bars
    checked, mismatches, _ = funding.stored_agreement(bars, doc)
    if mismatches or not checked:
        return bars
    return funding.apply_to_bars(bars, doc)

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
    declared = [e.get("trials_declared") for e in entries
                if isinstance(e.get("trials_declared"), int) and e["trials_declared"] > 0]
    N = max([len(entries)] + declared)
    # N_eff_trials is cross-strategy (multiple-testing for DSR); the
    # observation count below is per-strategy. They are never the same figure.
    rho, rho_source = _family_corr(entries, trades, avg_corr)
    n_eff = stats.effective_trials(max(2, N), rho)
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
            "N_eff_trials": round(_n_eff_or_conservative(n_eff), 2),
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
            "verdict": "INSUFFICIENT_N",
        }
        if n == 0:
            rows.append(row)
            continue
        stats_row = _trade_stats(ts, nets, [e], bars_by_symbol,
                                 _n_eff_or_conservative(n_eff),
                                 n_obs=n_obs, holding=hold)
        row.update(stats_row)
        row["mean_net_bps"] = stats_row["expectancy_bps"]
        row["mean_net_bps_2x"] = stats_row["expectancy_bps_2x"]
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
    n_eff_trials = stats.effective_trials(max(2, N), rho)
    n_obs, hold = entry_observations(entries, trades, bars_by_symbol)
    rates = list(fire_rates) if fire_rates is not None else entry_fire_rates(entries, bars_by_symbol)

    # per-class rows (``leaderboard_by_class`` reads them off the agent row)
    by_class = _class_rows(agent_id, entries, trades, bars_by_symbol,
                           max(declared) if declared else 0, avg_corr, fire_rates=rates)

    row = {
        "agent_id": agent_id,
        "entries": len(entries),
        "n": n,
        "N": int(N),
        "N_eff_trials": round(_n_eff_or_conservative(n_eff_trials), 2),
        "N_eff_trials_source": rho_source,
        "n_eff_observations": n_obs,
        "holding_bars": hold,
        "WR": None, "PF_1x": None, "PF_2x": None, "expectancy_bps": None,
        "expectancy_bps_2x": None, "CI95": None, "CI95_2x": None,
        "CI95_iid": None, "CI95_iid_2x": None, "ci_block": None,
        "t_raw": None, "t_clustered": None,
        "DSR": None, "PBO": None, "split_half": None,
        "baseline_bps": None, "excess_bps": None,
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


def _n_eff_or_conservative(n_eff):
    """N_eff_trials for a row, or the conservative 1.0 when it is not calibrated.

    ``stats.effective_trials`` returns None for a negative measured rho: the
    formula would exceed the declared N and clamping to 0 returns exactly N.
    One effective trial is the same conservative figure used when no
    correlation is measurable, and it keeps the ``N_eff >= 25`` gate failing
    closed instead of passing vacuously (or crashing on ``round(None)``).
    """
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
    row["PBO"] = _pbo(entries, trades, bars_by_symbol)
    h1, h2 = stats.split_half(nets, stamps)
    row["split_half"] = [round(h1 * 100.0, 3), round(h2 * 100.0, 3)]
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
            n_eff = stats.effective_trials(max(2, row["N"]), rho)
            row["N_eff_trials"] = round(_n_eff_or_conservative(n_eff), 2)
            row["N_eff_trials_source"] = rho_source
            row.update(_trade_stats(cls_trades, nets, cls_entries, bars_by_symbol, n_eff))
            row["mean_net_bps"] = row["expectancy_bps"]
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


def _pbo(entries, trades, bars_by_symbol):
    """PBO via CSCV over a strategy x period matrix, or None when unavailable.

    Rows are the agent's entries, columns are bar indices of the shared snapshot
    timeline, and a cell is that entry's net return resolved on that bar. PBO
    asks whether the in-sample best variant is below median out-of-sample, so
    it needs several variants and several periods (stats.pbo_cscv enforces
    >= 5 variants and >= 8 periods and returns None below that).
    """
    if len(entries) < 5 or not trades:
        return None
    ids = [e["entry_id"] for e in entries]
    pos = {eid: k for k, eid in enumerate(ids)}
    spans = [len(bars_by_symbol[e["symbol"]]) for e in entries if e.get("symbol") in bars_by_symbol]
    if not spans:
        return None
    matrix = [[0.0] * max(spans) for _ in ids]
    for t in trades:
        k, j = pos.get(t["entry_id"]), t["exit_idx"]
        if k is not None and j is not None and j < len(matrix[k]):
            matrix[k][j] += t["net_pct"]
    res = stats.pbo_cscv(matrix)
    return None if res is None else _fmt(res["pbo"])


def _verdict(row, n):
    if n < MIN_RESOLVED:
        return "INSUFFICIENT_N"
    ci = row.get("CI95")
    # KILLED is defined at the 2x cost stress (COMPETITION_RULES.md s9), not 1x.
    exp2 = row.get("expectancy_bps_2x", row.get("expectancy_bps"))
    ci2 = row.get("CI95_2x") if row.get("CI95_2x") is not None else ci
    if exp2 is not None and exp2 < 0 and ci2 and ci2[1] < 0:
        return "KILLED"
    # N_eff_trials is the cross-strategy multiple-testing count. A missing value
    # fails closed: an absent power figure is not evidence of power.
    n_eff = row.get("N_eff_trials")
    if n_eff is None or n_eff < N_EFF_FLOOR:
        return "UNDER-POWERED"
    # clustered t must be at least 2 for PROVEN_T2
    t_clustered = row.get("t_clustered")
    if t_clustered is None or t_clustered < 2:
        return "UNDER-POWERED"
    # A DSR deflated by the raw trade count certifies luck as skill (overlapping
    # trades are not independent draws), so such a row can never certify.
    if row.get("t_source") == "trade_count":
        return "NOT_PROVEN"
    if (row.get("PF_2x") or 0) > 1.0 and ci and ci[0] > 0 and (row.get("DSR") or 0) >= DSR_BAR             and row.get("PBO") is not None and row["PBO"] <= PBO_BAR             and row.get("split_half") and row["split_half"][0] > 0 and row["split_half"][1] > 0:
        # Also check the luck ceiling: DSR must exceed the luck threshold
        luck = row.get("luck_percentile")
        if luck is not None and luck >= 0.95:
            return "NOT_PROVEN"  # exceeded luck ceiling
        return "PROVEN_T2"
    return "NOT_PROVEN"


def leaderboard(rows, mean_field="expectancy_bps"):
    """Rows in rank order: verdict rank, then mean net return (bps) descending.

    Agent rows carry the mean as ``expectancy_bps``; per-class rows as
    ``mean_net_bps`` (``leaderboard_by_class``), hence ``mean_field``.
    """
    order = {"PROVEN_T2": 0, "NOT_PROVEN": 1, "UNDER-POWERED": 2,
             "INSUFFICIENT_N": 3, "KILLED": 4}
    return sorted(rows, key=lambda r: (order.get(r["verdict"], 9),
                                       -(r.get(mean_field) or -1e9)))
