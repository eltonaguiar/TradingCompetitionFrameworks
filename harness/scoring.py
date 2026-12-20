"""Season scoring: replay a set of entries per agent and build the leaderboard row.

Implements TCF-1 section 7 (Scoring) and section 8 (Leaderboard columns).
Pure functions over in-memory data.
"""
from __future__ import annotations

from . import engine, portfolio, stats

CLASS_COST_BP = {
    "BOND": 1.21, "COMMODITY": 6.32, "ETF": 6.71, "FOREX": 7.533,
    "CRYPTO": 9.97, "EQUITY": 12.07, "PENNY_STOCK": 21.3, "MEMECOIN": 70.0,
}

MIN_RESOLVED = 30
N_EFF_FLOOR = 25
DSR_BAR = 0.95
PBO_BAR = 0.05
DSR_POOL_STD = 0.06  # cross-sectional SR std, from the paper estate's measured dispersion


def cost_for(asset_class):
    return CLASS_COST_BP.get(asset_class, 12.07)


def replay_agent(entries, bars_by_symbol, start_bar_of):
    """Replay all entries of one agent. Returns trade dicts with cost applied."""
    trades = []
    for e in entries:
        bars = bars_by_symbol.get(e["symbol"])
        if not bars:
            continue
        start = start_bar_of(e)
        c = cost_for(e["asset_class"])
        for t in engine.replay(e, bars, start_bar=start, cost_bps=c):
            t["symbol"] = e["symbol"]
            t["asset_class"] = e["asset_class"]
            t["entry_id"] = e["entry_id"]
            t["hypothesis_id"] = e.get("hypothesis_id")
            trades.append(t)
    return trades


def score_agent(agent_id, entries, bars_by_symbol, start_bar_of,
                n_trials=None, avg_corr=0.02, allocation=None):
    """Build one leaderboard row for an agent.

    Per-trade expectancy and the account-level survival column are computed from
    the same replayed trades. ``allocation`` overrides the block carried in the
    entries; costs stay per-class measured because they are already baked into
    each trade's ``net_pct`` by :func:`replay_agent`.
    """
    trades = replay_agent(entries, bars_by_symbol, start_bar_of)
    nets = [t["net_pct"] for t in trades]
    stamps = [t["entry_ts"] for t in trades]
    n = len(nets)
    N = n_trials if n_trials is not None else len(entries)
    n_eff_trials = stats.effective_trials(max(2, N), avg_corr)

    acct = _account_row(trades, entries, bars_by_symbol, allocation)

    row = {
        "agent_id": agent_id,
        "entries": len(entries),
        "n": n,
        "N": int(N),
        "N_eff_trials": round(n_eff_trials, 2),
        "WR": None, "PF_1x": None, "PF_2x": None, "expectancy_bps": None,
        "CI95": None, "t_raw": None, "t_clustered": None,
        "DSR": None, "PBO": None, "split_half": None,
        "luck_percentile": None, "verdict": "INSUFFICIENT_N",
        "equity_final": acct["equity_final"],
        "max_dd": acct["max_dd"],
        "ruin": acct["ruin"],
        "account_verdict": acct["account_verdict"],
        "equity_curve": acct["equity_curve"],
        "allocation": acct["allocation"],
        "positions_skipped": acct["positions_skipped"],
    }
    if n < MIN_RESOLVED:
        return row

    wins = [x for x in nets if x > 0]
    losses = [x for x in nets if x <= 0]
    gross_win = sum(wins)
    gross_loss = -sum(losses)
    row["WR"] = round(len(wins) / n, 4)
    row["PF_1x"] = round(gross_win / gross_loss, 4) if gross_loss > 0 else None
    extra = [cost_for(t["asset_class"]) for t in trades]
    nets2 = [x - c / 100.0 for x, c in zip(nets, extra)]
    wins2 = [x for x in nets2 if x > 0]
    losses2 = [x for x in nets2 if x <= 0]
    row["PF_2x"] = round(sum(wins2) / -sum(losses2), 4) if losses2 and sum(losses2) < 0 else None
    row["expectancy_bps"] = round(stats.mean(nets) * 100.0, 2)
    sd = stats.stdev(nets)
    if sd > 0:
        half = 1.96 * sd / (n ** 0.5)
        row["CI95"] = [round((stats.mean(nets) - half) * 100.0, 2),
                       round((stats.mean(nets) + half) * 100.0, 2)]
    tr = stats.t_one_sample(nets)
    row["t_raw"] = round(tr, 4) if tr is not None else None
    tc = stats.t_clustered(nets, stamps)
    row["t_clustered"] = round(tc, 4) if tc is not None else None
    d = stats.deflated_sharpe(nets, n_eff_trials, DSR_POOL_STD)
    row["DSR"] = None if d is None else round(float(d), 6)
    h1, h2 = stats.split_half(nets)
    row["split_half"] = [round(h1 * 100.0, 3), round(h2 * 100.0, 3)]
    row["verdict"] = _verdict(row, n)
    return row


def _account_row(trades, entries, bars_by_symbol, allocation):
    """Run the account simulation and flatten it to leaderboard columns."""
    alloc = portfolio.allocation_from_entries(entries, allocation)
    clock = portfolio.bar_clock(bars_by_symbol) if bars_by_symbol else None
    sim = portfolio.simulate(trades, allocation=alloc,
                             n_bars=len(clock) if clock is not None else None,
                             bar_ts=clock)
    return {
        "allocation": sim["allocation"],
        "equity_final": round(sim["final_equity"], 2),
        "max_dd": round(sim["max_dd_pct"], 4),
        "ruin": bool(sim["ruin"]),
        "account_verdict": sim["account_verdict"],
        "equity_curve": [round(x, 2) for x in sim["equity_curve"]],
        "positions_skipped": sim["n_skipped"],
    }


def _verdict(row, n):
    if n < MIN_RESOLVED:
        return "INSUFFICIENT_N"
    ci = row.get("CI95")
    if row.get("expectancy_bps") is not None and row["expectancy_bps"] < 0 and ci and ci[1] < 0:
        return "KILLED"
    if row.get("t_clustered") is None or n < 100:
        return "UNDER-POWERED"
    if ((row.get("PF_2x") or 0) > 1.0 and ci and ci[0] > 0
            and (row.get("DSR") or 0) >= DSR_BAR
            and row.get("PBO") is not None and row["PBO"] <= PBO_BAR
            and row.get("split_half") and row["split_half"][0] > 0 and row["split_half"][1] > 0):
        return "PROVEN_T2"
    return "NOT_PROVEN"


def leaderboard(rows):
    order = {"PROVEN_T2": 0, "NOT_PROVEN": 1, "UNDER-POWERED": 2,
             "INSUFFICIENT_N": 3, "KILLED": 4}
    return sorted(rows, key=lambda r: (order.get(r["verdict"], 9),
                                       -(r.get("expectancy_bps") or -1e9)))
