"""Portfolio and allocation layer for the TCF-1 harness.

The replay engine answers "does this rule have an edge per trade". This module
answers the account-level question "does an account that has to fund its own
trades survive the rule". Every closed trade of one agent is merged onto a
single bar clock, sized from one shared bankroll, and replayed through a cash
ledger with a concurrency cap.

Sizing model (deliberately simple and deterministic):

* notional for a trade = equity * (risk_pct / 100) * conviction
* equity = cash + notional already committed to open positions (cost basis,
  no mark-to-market, so the curve only moves when a trade closes)
* a trade is skipped, never downsized, when cash cannot fund that notional
* a trade is skipped when ``max_concurrent`` positions are already open

A position's P&L is ``notional * net_pct / 100`` where ``net_pct`` is the
per-trade net return the replay engine already produced after that asset
class's measured round-trip cost. Costs therefore stay per-class measured and
are never re-derived here.

Paper only. No order execution, no market data, no network.
"""
from __future__ import annotations

import math

DEFAULT_BANKROLL = 10_000.0
DEFAULT_RISK_PCT = 1.0
DEFAULT_MAX_CONCURRENT = 5
DEFAULT_CONVICTION = 1.0
DEFAULT_RUIN_DD_PCT = 50.0

SURVIVED = "SURVIVED"
RUINED = "RUINED"
UNDER_POWERED = "UNDER-POWERED"

SKIP_INSUFFICIENT_CASH = "INSUFFICIENT_CASH"
SKIP_MAX_CONCURRENT = "MAX_CONCURRENT"
SKIP_HALTED = "HALTED"
SKIP_INVALID = "INVALID"

ALLOCATION_FIELDS = ("bankroll", "risk_pct", "max_concurrent", "conviction",
                     "ruin_dd_pct")

_EPS = 1e-9
_NUMERIC = (int, float)


def default_allocation():
    """Return a fresh allocation block with the documented defaults."""
    return {
        "bankroll": DEFAULT_BANKROLL,
        "risk_pct": DEFAULT_RISK_PCT,
        "max_concurrent": DEFAULT_MAX_CONCURRENT,
        "conviction": DEFAULT_CONVICTION,
        "ruin_dd_pct": DEFAULT_RUIN_DD_PCT,
    }


def _is_number(x):
    return isinstance(x, _NUMERIC) and not isinstance(x, bool) and math.isfinite(x)


def validate_allocation(block):
    """Return a list of human-readable errors for an allocation block."""
    if not isinstance(block, dict):
        return ["allocation must be an object"]
    errors = []
    for key in block:
        if key not in ALLOCATION_FIELDS:
            errors.append("unknown allocation field: %s" % key)

    if "bankroll" in block and not (_is_number(block["bankroll"]) and block["bankroll"] > 0):
        errors.append("allocation.bankroll must be a number > 0")
    if "risk_pct" in block:
        r = block["risk_pct"]
        if not (_is_number(r) and 0 < r <= 100):
            errors.append("allocation.risk_pct must be a number in (0, 100]")
    if "max_concurrent" in block:
        m = block["max_concurrent"]
        if not (isinstance(m, int) and not isinstance(m, bool) and m >= 1):
            errors.append("allocation.max_concurrent must be an int >= 1")
    if "conviction" in block:
        c = block["conviction"]
        if not (_is_number(c) and 0 < c <= 100):
            errors.append("allocation.conviction must be a number in (0, 100]")
    if "ruin_dd_pct" in block:
        d = block["ruin_dd_pct"]
        if not (_is_number(d) and 0 < d <= 100):
            errors.append("allocation.ruin_dd_pct must be a number in (0, 100]")
    return errors


def normalize_allocation(block=None, **overrides):
    """Merge defaults, an allocation block and explicit overrides.

    Raises ValueError if the merged block is invalid.
    """
    alloc = default_allocation()
    for src in (block, overrides):
        if not src:
            continue
        errors = validate_allocation(src)
        if errors:
            raise ValueError("; ".join(errors))
        for key, value in src.items():
            if value is not None:
                alloc[key] = value
    alloc["bankroll"] = float(alloc["bankroll"])
    alloc["risk_pct"] = float(alloc["risk_pct"])
    alloc["max_concurrent"] = int(alloc["max_concurrent"])
    alloc["conviction"] = float(alloc["conviction"])
    alloc["ruin_dd_pct"] = float(alloc["ruin_dd_pct"])
    return alloc


def allocation_from_entries(entries, overrides=None):
    """Resolve the agent-level allocation from its entries.

    Entries may repeat the same block. Two entries that disagree on a field is
    an entry bug, not a scoring decision, so it raises unless the caller passed
    an explicit override for that field.
    """
    merged = {}
    for e in entries:
        block = e.get("allocation")
        if not block:
            continue
        errors = validate_allocation(block)
        if errors:
            raise ValueError("entry %s: %s" % (e.get("entry_id"), "; ".join(errors)))
        for key, value in block.items():
            if key in merged and merged[key] != value and not (overrides or {}).get(key):
                raise ValueError(
                    "entries disagree on allocation.%s: %r vs %r"
                    % (key, merged[key], value))
            merged[key] = value
    return normalize_allocation(merged, **(overrides or {}))


def bar_clock(bars_by_symbol):
    """Return the shared bar timestamp axis and reject misaligned snapshots.

    Symbols may have different lengths (a delisted series just ends); their
    common indices must still carry the same timestamp, otherwise entry_idx and
    exit_idx from different symbols are not comparable.
    """
    longest = []
    for bars in bars_by_symbol.values():
        if len(bars) > len(longest):
            longest = bars
    clock = [b.get("ts") for b in longest]
    for symbol, bars in bars_by_symbol.items():
        for i, bar in enumerate(bars):
            if i >= len(clock):
                raise ValueError("%s has more bars than the shared clock" % symbol)
            ts, ref = bar.get("ts"), clock[i]
            if ts is not None and ref is not None and ts != ref:
                raise ValueError("bar clock mismatch on %s at index %d: %r != %r"
                                 % (symbol, i, ts, ref))
    return clock


def merge_trades(trades):
    """Merge every trade of one agent onto one deterministic time axis.

    Returns copies sorted by (entry_idx, exit_idx, symbol, conviction, net_pct).
    Sorting on a total key keeps the simulation independent of the order the
    caller happened to concatenate trades in.
    """
    merged = []
    for i, trade in enumerate(trades):
        try:
            entry_idx = int(trade["entry_idx"])
            exit_idx = int(trade["exit_idx"])
            net_pct = float(trade["net_pct"])
        except (KeyError, TypeError, ValueError):
            raise ValueError("trade %d lacks numeric entry_idx/exit_idx/net_pct" % i)
        if entry_idx < 0 or exit_idx < entry_idx or not math.isfinite(net_pct):
            raise ValueError("trade %d has an invalid time span or net_pct" % i)
        rec = dict(trade)
        rec.update({
            "entry_idx": entry_idx,
            "exit_idx": exit_idx,
            "net_pct": net_pct,
            "symbol": trade.get("symbol", ""),
            "conviction": trade.get("conviction"),
        })
        rec["_order"] = i
        merged.append(rec)
    merged.sort(key=lambda t: (t["entry_idx"], t["exit_idx"], str(t["symbol"]),
                               t["conviction"] if t["conviction"] is not None else -1.0,
                               t["net_pct"], t["_order"]))
    for rec in merged:
        rec.pop("_order", None)
    return merged


def simulate(trades, allocation=None, n_bars=None, bar_ts=None,
             halt_on_ruin=True):
    """Run one agent's merged trades through a single cash account.

    Returns a dict with the equity curve, drawdown, final equity, ruin state and
    per-trade fill/skip decisions.
    """
    alloc = normalize_allocation(allocation)
    merged = merge_trades(trades)

    if bar_ts is not None:
        if n_bars is not None and n_bars != len(bar_ts):
            raise ValueError("n_bars %r != len(bar_ts) %r" % (n_bars, len(bar_ts)))
        n_bars = len(bar_ts)

    last_idx = max([t["exit_idx"] for t in merged] + [0])
    if n_bars is None:
        n_bars = last_idx + 1
    if n_bars <= last_idx:
        raise ValueError("bar clock (%d bars) ends before trade index %d"
                         % (n_bars, last_idx))

    risk_frac = alloc["risk_pct"] / 100.0
    default_conviction = alloc["conviction"]
    max_concurrent = alloc["max_concurrent"]
    ruin_dd_pct = alloc["ruin_dd_pct"]

    entries_at = {}
    for trade in merged:
        entries_at.setdefault(trade["entry_idx"], []).append(trade)

    cash = alloc["bankroll"]
    open_positions = []
    filled, skipped = [], []
    equity_curve = []
    equity_start = cash
    peak = cash
    max_dd_abs = 0.0
    max_dd_pct = 0.0
    ruin = False
    ruin_bar = None
    ruin_reason = None

    def commit(trade, t, conviction):
        nonlocal cash
        notional = (cash + sum(p["notional"] for p in open_positions)) * risk_frac * conviction
        cash -= notional
        position = {
            "trade": trade,
            "entry_idx": t,
            "exit_idx": trade["exit_idx"],
            "notional": notional,
            "net_pct": trade["net_pct"],
            "conviction": conviction,
        }
        open_positions.append(position)
        return position

    def release(position, t):
        nonlocal cash
        pnl = position["notional"] * position["net_pct"] / 100.0
        cash += position["notional"] + pnl
        position["pnl"] = pnl
        position["exit_bar"] = t
        position["equity_after"] = cash + sum(p["notional"] for p in open_positions
                                             if p is not position)
        open_positions.remove(position)
        filled.append(position)

    for t in range(n_bars):
        for position in list(open_positions):
            if position["exit_idx"] <= t:
                release(position, t)

        for trade in entries_at.get(t, ()):
            if ruin and halt_on_ruin:
                skipped.append(_skip_record(trade, t, SKIP_HALTED))
                continue
            if len(open_positions) >= max_concurrent:
                skipped.append(_skip_record(trade, t, SKIP_MAX_CONCURRENT))
                continue
            conviction = trade["conviction"]
            if conviction is None:
                conviction = default_conviction
            conviction = float(conviction)
            if not (math.isfinite(conviction) and conviction > 0):
                skipped.append(_skip_record(trade, t, SKIP_INVALID))
                continue
            equity_total = cash + sum(p["notional"] for p in open_positions)
            wanted = equity_total * risk_frac * conviction
            if wanted > cash + _EPS:
                skipped.append(_skip_record(trade, t, SKIP_INSUFFICIENT_CASH))
                continue
            position = commit(trade, t, conviction)
            if position["exit_idx"] <= t:
                release(position, t)

        equity = cash + sum(p["notional"] for p in open_positions)
        equity_curve.append(equity)
        peak = max(peak, equity)
        dd_abs = peak - equity
        dd_pct = (dd_abs / peak * 100.0) if peak > 0 else 100.0
        max_dd_abs = max(max_dd_abs, dd_abs)
        max_dd_pct = max(max_dd_pct, dd_pct)
        if not ruin:
            if equity <= 0.0:
                ruin, ruin_bar, ruin_reason = True, t, "EQUITY_ZERO"
            elif dd_pct >= ruin_dd_pct:
                ruin, ruin_bar, ruin_reason = True, t, "MAX_DRAWDOWN"

    final_equity = equity_curve[-1] if equity_curve else equity_start
    if not ruin:
        dd_pct = ((peak - final_equity) / peak * 100.0) if peak > 0 else 100.0
        max_dd_pct = max(max_dd_pct, dd_pct)

    result = {
        "allocation": alloc,
        "n_bars": n_bars,
        "equity_start": equity_start,
        "equity_curve": equity_curve,
        "final_equity": final_equity,
        "peak_equity": peak,
        "max_dd_abs": max_dd_abs,
        "max_dd_pct": max_dd_pct,
        "ruin": ruin,
        "ruin_bar": ruin_bar,
        "ruin_reason": ruin_reason,
        "filled": filled,
        "skipped": skipped,
        "n_filled": len(filled),
        "n_skipped": len(skipped),
    }
    result["account_verdict"] = account_verdict(result)
    return result


def _skip_record(trade, bar, reason):
    return {
        "entry_idx": bar,
        "exit_idx": trade["exit_idx"],
        "symbol": trade["symbol"],
        "entry_id": trade.get("entry_id"),
        "net_pct": trade["net_pct"],
        "reason": reason,
    }


def account_verdict(result, min_trades=30):
    """Account-level verdict: RUINED beats UNDER-POWERED beats SURVIVED."""
    if result.get("ruin"):
        return RUINED
    if result.get("n_filled", 0) < min_trades:
        return UNDER_POWERED
    return SURVIVED


def equity_curve(trades, allocation=None, n_bars=None, bar_ts=None):
    """Convenience wrapper returning just the per-bar equity curve."""
    return simulate(trades, allocation=allocation, n_bars=n_bars,
                    bar_ts=bar_ts)["equity_curve"]
