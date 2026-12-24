"""Arena sweep verdicts, keyed by ``(season, entry_id)``, for the dashboard feed.

The sweep in ``scripts/agent_cell_sweep.py`` decides FORWARD-TEST vs DROP for
every one of our agent cells (``research/2026-12-25-agent-cell-sweep.md``) with
the first failing clause and the external-evidence verdict that decides each
one. The dashboard shows the per-entry numbers but none of that decision, so a
falsified rule could read as an unexamined one.

This module is the single place that turns an entry into its sweep verdict. It
imports the decision rule from the sweep itself (``family_of``, ``verdict_for``,
``EVIDENCE``, ``CLAUSES``) and builds the same row the sweep builds
(``scripts.rank_entries_by_class.row_for``), so the feed can never disagree with
the research document. It covers the entries the sweep covers - the agent ids
in ``agent_cell_sweep.AGENTS`` - and returns nothing for any other entry: a
verdict is never guessed for an entry the sweep did not judge.
"""
from __future__ import annotations

import os

from scripts import agent_cell_sweep as sweep
from scripts import rank_entries_by_class as ranker
from harness import scoring

# The clause texts, so the feed can carry a plain reason next to the clause key.
CLAUSE_TEXT = dict(sweep.CLAUSES)

# The sweep's AGENTS, as a {(agent_id, season)} set: only these entries are swept.
SWEPT = {(agent_id, season) for agent_id, season in sweep.AGENTS}


def verdict_for_entry(entry, season, bars_by_symbol):
    """The sweep decision for one accepted entry, or None when it is not swept.

    ``bars_by_symbol`` is the season's scored bars (``scoring.load_scored_bars``)
    and is also the market context for cross-symbol filters, exactly as the
    sweep passes it. Returns a dict with the verdict, the clause, the mechanism
    family, the external evidence (verdict/url/says) and a plain reason, or
    None when the entry is not one the sweep covers or cannot be replayed.
    """
    if not entry or (entry.get("agent_id"), season) not in SWEPT:
        return None
    symbol = entry.get("symbol")
    bars = (bars_by_symbol or {}).get(symbol)
    if not bars:
        return None
    row = ranker.row_for(season, entry.get("_path") or "", entry, bars_by_symbol)
    if row is None:
        return None
    family = sweep.family_of(entry)
    verdict, clause = sweep.verdict_for(row, family)
    ev = sweep.EVIDENCE.get(family)
    if clause:
        reason = "DROP: %s (%s)" % (clause, CLAUSE_TEXT.get(clause, clause))
    else:
        reason = "FORWARD-TEST: clears every numeric clause"
    if family not in sweep.EVIDENCE:
        reason += "; mechanism family not classified, so no evidence is attached"
    elif ev and ev.get("verdict") == "CONTRADICTED" and clause == "mechanism":
        reason += "; external evidence contradicts this mechanism for the universe"
    return {
        "arena_verdict": verdict,
        "arena_clause": clause,
        "arena_family": family,
        "arena_evidence_verdict": ev["verdict"] if ev else "NO EVIDENCE",
        "arena_evidence_url": ev["url"] if ev else None,
        "arena_evidence_says": ev["says"] if ev else None,
        "arena_reason": reason,
    }
