"""Build a self-contained prompt: top strategies per asset class, no GitHub needed.

Usage:
  python scripts/digest_prompt.py --season <id> [--top 3] [--min-n 3]
                                  [--rank {shrunk,mean}] [--no-dedupe]
                                  [--proof-n 30] [--format {markdown,text}]
                                  [--out digest.md]

The competition is one of the active competitions in competitions.json; any other
season id exits with status 2. Reads entries/<season>/**/*.json and the bars of
data/season-<season>/, replays each valid entry at its class cost of record
(harness.scoring.CLASS_COST_BP), keeps the best rules per class (n >= min_n),
and prints a prompt an AI without repo access can act on. Every competition fact
in the prompt (name, universe, classes and costs, funding, bars) is read from the
competition record, the engine and the snapshot, never typed here.

Ranking is n-aware by default (--rank shrunk): a rule with three trades is worth
mean * n/(n+SHRINK_K), so one lucky small sample cannot outrank a long record.
--rank mean restores the raw mean ordering. De-duplication is on by default
(--no-dedupe turns it off): one idea fills one slot, so a parameter twin of a
rule already listed cannot take the second slot.

Each rule's numbers come from harness.scoring.strategy_rows, the same per-entry
row the dashboard publishes, so WR / PF / mean / verdict here are that code's
definitions and not a second copy. Bar data comes from
scoring.load_scored_bars (frozen snapshot with supplemental funding), so a rule's
trade count here matches the published leaderboard.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

INTERVAL_NAMES = {"1d": "daily", "1h": "hourly"}

# Shrinkage constant for the n-aware score mean * n / (n + SHRINK_K): a rule with
# n trades is pulled toward zero by SHRINK_K phantom trades. Without it the
# unfiltered top row here was a 3-trade rule (BTCUSDT SHORT, +13.08%, n=3) ahead
# of every longer record, which makes the digest a list of lucky small samples
# instead of the best evidence.
SHRINK_K = 20
# Trades from which a rule's own win rate, PF or DSR can be read at all: the
# harness's own MIN_RESOLVED gate (harness.scoring.MIN_RESOLVED is 30).
PROOF_N = 30
TRUNCATE_AT = 400
NOT_DECLARED = "not declared"


def load_competitions():
    """Every active competition record, as listed in competitions.json."""
    with open(os.path.join(ROOT, "competitions.json"), encoding="utf-8") as fh:
        return json.load(fh)["active_competitions"]


def find_competition(season, competitions=None):
    """The record of active competition ``season``, or None when it is not active."""
    if competitions is None:
        competitions = load_competitions()
    for record in competitions:
        if record["season"] == season:
            return record
    return None


def load_snapshot(competition):
    """The frozen snapshot manifest of data/season-<season>/."""
    path = os.path.join(ROOT, "data", "season-" + competition["season"], "SNAPSHOT_MANIFEST.json")
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def load_bars(competition):
    """(bars per symbol, universe) of the competition's snapshot at data/season-<season>/."""
    from harness import scoring
    # Score on the same bars as the leaderboard: frozen snapshot + supplemental funding.
    # Loading the raw <SYMBOL>.json here made a carry rule unrankable in the digest.
    bars = scoring.load_scored_bars(os.path.join(ROOT, "data"), competition["season"])
    return bars, set(load_snapshot(competition)["universe"])


def shrink_score(mean, n):
    """n-aware mean: a small sample is pulled toward zero, a long one is not."""
    return mean * n / (n + SHRINK_K)


def idea_key(row):
    """Identity of one trading idea: same market, side, trigger and time stop.

    tp_atr / sl_atr may differ and the rule still counts as the same idea, so
    parameter twins (tp 3 vs tp 4) cannot fill the list: it removed a SOL tp_atr
    4.0 twin of a SOL tp_atr 3.0 rule. A different exit horizon is a different
    idea and is kept.
    """
    signal = row.get("signal") if isinstance(row.get("signal"), dict) else {}
    exit_rule = row.get("exit") if isinstance(row.get("exit"), dict) else {}
    return (row.get("symbol"), row.get("side"), signal.get("type"),
            exit_rule.get("time_stop_bars"))


def origin_key(row):
    """One hypothesis gets one slot: its parameter variants are one trial family."""
    return (row.get("agent_id"), row.get("hypothesis_id"))


def truncate(text, limit=TRUNCATE_AT):
    """Collapse whitespace, cut past ``limit`` characters, mark the cut with '...'."""
    text = " ".join(str(text).split())
    if len(text) <= limit:
        return text
    return text[:limit - 3].rstrip() + "..."


def field(justification, name):
    """Free-text justification field, or 'not declared' when the entry is silent."""
    value = (justification or {}).get(name) if isinstance(justification, dict) else None
    if value is None or value == "" or value == []:
        return NOT_DECLARED
    return truncate(value)


def rank_key(rank):
    """Sort key for --rank: n-aware score, or the raw mean, both high first."""
    if rank == "mean":
        return lambda r: -r["mean"]
    return lambda r: -shrink_score(r["mean"], r["n"])


def collect(competition, min_n):
    """Replay every valid entry of the competition; return one row per rule, and the bars.

    A row is one rule with its own replay: symbol, side, signal, exit, its trade
    count and mean, and the WR / PF / verdict ``scoring.strategy_rows`` computes
    for it. A roll warning (a breakout or cross on a bar file with a roll_flag
    bar) is not an error, so a warned entry is replayed. A rule whose class has no
    cost of record is left out rather than scored at a cost nobody measured, and
    a rule with fewer than ``min_n`` trades is not a candidate.
    """
    from harness import engine, scoring
    bars, universe = load_bars(competition)
    season = competition["season"]
    by_agent = {}
    for path in sorted(glob.glob(os.path.join(ROOT, "entries", season, "**", "*.json"),
                                 recursive=True)):
        try:
            with open(path, encoding="utf-8") as fh:
                e = json.load(fh)
        except (OSError, ValueError):
            continue
        if not isinstance(e, dict) or e.get("symbol") not in bars:
            continue
        findings = engine.validate_entry(e, universe=universe, bars=bars[e["symbol"]])
        if any(not engine.is_warning(x) for x in findings):
            continue
        if scoring.cost_for(e.get("asset_class")) is None:
            continue
        rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
        by_agent.setdefault(e["agent_id"], []).append((rel, e))
    rows = []
    for agent_id, pairs in sorted(by_agent.items()):
        entries = [e for _, e in pairs]
        # One replay per agent, grouped per entry: strategy_rows returns a row per
        # entry in the order of ``pairs``, carrying that entry's own numbers.
        trades = scoring.replay_agent(entries, bars, lambda e: 0)
        for (path, e), srow in zip(pairs, scoring.strategy_rows(agent_id, pairs, trades, bars)):
            if srow["n"] < min_n:
                continue
            prereg = e.get("pre_registration")
            rows.append({
                "class": srow["asset_class"], "symbol": srow["symbol"], "side": srow["side"],
                "signal": srow["signal"], "exit": srow["exit_rule"],
                "n": srow["n"],
                # scoring's own per-entry mean and expectancy, not a second formula.
                "mean": (srow["expectancy_bps"] or 0.0) / 100.0,
                "expectancy_bps": srow["expectancy_bps"],
                "WR": srow["WR"], "PF_1x": srow["PF_1x"],
                "agent_id": agent_id, "hypothesis_id": srow["hypothesis_id"],
                "justification": srow["justification"],
                "kill_criterion": srow["kill_criterion"] or (
                    prereg.get("kill_criterion") if isinstance(prereg, dict) else None),
                "path": path, "entry": e,
                "verdict": srow["verdict"],
            })
    return rows, bars


def verdict_of(row, bars):
    """The verdict ``scoring.score_agent`` gives this rule on its own.

    The rule is scored as a one-entry book, so the verdict follows the harness's
    own gate (INSUFFICIENT_N under MIN_RESOLVED trades) instead of a label the
    digest invents.
    """
    from harness import scoring
    return scoring.score_agent(row["agent_id"], [row["entry"]], bars, lambda e: 0)["verdict"]


def select(rows, top, rank="shrunk", dedupe=True):
    """Best ``top`` rows of one class, one slot per idea.

    Returns the chosen rows and the number of distinct ideas the class has.
    """
    key = rank_key(rank)
    ordered = sorted(rows, key=lambda r: (key(r), r["symbol"] or "", r["side"] or "",
                                          r["agent_id"] or "", r["path"]))
    ideas = set()
    origins = set()
    chosen = []
    for r in ordered:
        if dedupe:
            origin = origin_key(r)
            if idea_key(r) in ideas or origin in origins:
                continue
            origins.add(origin)
        ideas.add(idea_key(r))
        chosen.append(r)
    return chosen[:top], len(chosen)


def classify(rows, top, rank, dedupe):
    """Split rows per class and select each class's list.

    Returns ``(picked, eligible, unique)``: the chosen rows per class, how many
    rules were replayed at all, and how many distinct ideas those rules hold.
    """
    by_class = {}
    for r in rows:
        by_class.setdefault(r["class"], []).append(r)
    picked = {}
    unique = 0
    for cls in sorted(by_class, key=lambda c: (c is None, c)):
        picked[cls], available = select(by_class[cls], top, rank, dedupe)
        unique += available
    return picked, len(rows), unique


def _num(value, fmt, missing="n/a"):
    return missing if value is None else fmt % value


def rule_block(index, row, proof_n):
    """One numbered rule: the rule itself, then the reasoning its entry filed."""
    label = "PROOF" if row["n"] >= proof_n else "LEAD"
    horizon = "%d+ trades" % proof_n if label == "PROOF" else "under %d trades" % proof_n
    j = row["justification"]
    return [
        "%d. %s %s %s + %s [%s: n=%d, %s]" % (
            index, row["symbol"], row["side"], json.dumps(row["signal"], sort_keys=True),
            json.dumps(row["exit"], sort_keys=True), label, row["n"], horizon),
        "   numbers: n=%d, mean %+.2f%% = %+.2f bps, WR %s, PF(1x) %s, verdict %s" % (
            row["n"], row["mean"], row["expectancy_bps"],
            _num(None if row["WR"] is None else row["WR"] * 100.0, "%.1f%%"),
            _num(row["PF_1x"], "%.2f"), row["verdict"]),
        "   why: %s" % field(j, "why"),
        "   payer: %s" % field(j, "payer"),
        "   regime: %s" % field(j, "regime"),
        "   entry trigger: %s" % field(j, "entry_trigger"),
        "   invalidation: %s" % field(j, "invalidation_reason"),
        "   exit logic: %s" % field(j, "exit_logic"),
        "   kill criterion: %s" % (truncate(row["kill_criterion"])
                                   if row["kill_criterion"] else NOT_DECLARED),
        "   entry: %s | agent %s | hypothesis %s" % (
            row["path"], row["agent_id"], row["hypothesis_id"] or NOT_DECLARED),
    ]


def section(picked, eligible, unique, top, rank, dedupe, proof_n, min_n, markdown):
    """The ranked-rules section: the computed counts, then one block per rule.

    A pure function of what ``collect`` and ``classify`` decided, so the counts
    it prints are the ones it was handed, never a typed number.
    """
    score_desc = ("the n-aware score mean * n/(n+%d), so a three-trade rule cannot top a "
                  "longer record" % SHRINK_K if rank == "shrunk"
                  else "the raw mean %% per trade (--rank mean), so a lucky small sample can "
                  "top the list")
    lines = [
        "BEST RULES PER CLASS (snapshot replay at cost of record, not forward performance).",
        "Ranked by %s." % score_desc,
        "Each rule carries the reasoning its entry filed; a field the entry left out prints",
        "\"%s\" rather than a guess." % NOT_DECLARED,
        "n is the trade count. LEAD means under %d trades: too few to read a win rate or a" % proof_n,
        "DSR. PROOF means %d or more trades." % proof_n,
    ]
    if dedupe:
        lines += [
            "One slot per idea: a rule with the same symbol, side, signal type and time stop",
            "as a rule already listed is skipped, so a parameter twin cannot fill the list.",
        ]
    else:
        lines += [
            "De-duplication is OFF (--no-dedupe): parameter twins of one idea fill separate",
            "slots, so two rows here can be the same idea at a different setting.",
        ]
    lines.append("")
    if dedupe:
        lines.append("ELIGIBLE: %d rules replayed, %d unique ideas after de-duplication, "
                     "showing top %d per class." % (eligible, unique, top))
    else:
        lines.append("ELIGIBLE: %d rules replayed, de-duplication off, showing top %d per class."
                     % (eligible, top))
    shown = [r for rows in picked.values() for r in rows]
    leads = sum(1 for r in shown if r["n"] < proof_n)
    proofs = len(shown) - leads
    lines.append("SHOWN: %d rule%s: %d LEAD (under %d trades) and %d PROOF (%d or more)." % (
        len(shown), "" if len(shown) == 1 else "s", leads, proof_n, proofs, proof_n))
    if shown and not proofs:
        lines.append("Every rule shown is a LEAD: none reaches %d trades, so none has the sample" %
                     proof_n)
        lines.append("a win rate or a DSR can be read from. Read them as leads, not proof.")
    for cls in sorted(picked, key=lambda c: (c is None, c)):
        lines.append("")
        lines.append(("### %s" if markdown else "%s:") % cls)
        if not picked[cls]:
            lines.append("  no rule with at least %d trades qualified in this snapshot." % min_n)
        for i, row in enumerate(picked[cls], 1):
            lines.extend(rule_block(i, row, proof_n))
    return lines


def _stamp(now):
    """The DIGEST GENERATED line for ``now`` (UTC datetime)."""
    try:
        from zoneinfo import ZoneInfo
        local = now.astimezone(ZoneInfo("America/New_York"))
    except Exception:  # no tzdata: December is EST = UTC-5
        local = now - _dt.timedelta(hours=5)
    return "DIGEST GENERATED: %s (%s UTC) - regenerate if older than the latest entries." % (
        local.strftime("%Y-%m-%d %H:%M %Z"), now.strftime("%Y-%m-%dT%H:%MZ"))


def class_line(competition):
    """The CLASS OF RECORD line: each symbol's class from the engine, each cost from scoring."""
    from harness import engine, scoring
    by_class = {}
    for symbol in competition["universe"]:
        try:
            cls = engine.class_of(symbol)
        except KeyError:
            cls = None
        by_class.setdefault(cls, []).append(symbol)
    parts = []
    for cls in sorted(by_class, key=lambda c: (c is not None, c)):
        symbols = " ".join(by_class[cls])
        if cls is None:
            parts.append("no class of record = %s" % symbols)
            continue
        cost = scoring.cost_for(cls)
        cost_text = "no cost of record" if cost is None else "%g bp" % cost
        parts.append("%s (%s) = %s" % (cls, cost_text, symbols))
    return "CLASS OF RECORD (sets cost, must match the symbol): " + "; ".join(parts) + "."


def bar_text(bars, interval):
    """How many bars of which interval each rule was replayed on."""
    interval_name = INTERVAL_NAMES.get(interval, interval)
    counts = sorted({len(b) for b in bars.values()})
    span = str(counts[0]) if len(counts) == 1 else "%d to %d" % (counts[0], counts[-1])
    return "%s %s bars per symbol" % (span, interval_name)


def render(competition, top, min_n, now=None, rank="shrunk", dedupe=True,
           proof_n=PROOF_N, markdown=True):
    """The digest text of one active competition."""
    if now is None:
        now = _dt.datetime.now(_dt.timezone.utc)
    rows, bars = collect(competition, min_n)
    picked, eligible, unique = classify(rows, top, rank, dedupe)
    replayed = bar_text(bars, load_snapshot(competition)["interval"])
    # A class of the competition with no qualifying rule still gets its heading, so
    # an empty class reads as empty rather than as a class that was never described.
    picked = {cls: picked.get(cls, []) for cls in set(competition["classes"]) | set(picked)}
    lines = [
        _stamp(now),
        "",
        "You are helping design entries for TCF %s (paper only): %s. You have NO access to the" % (
            competition["season"], competition["name"]),
        "repository, so every rule you need is below.",
        "",
        "UNIVERSE: %s" % " ".join(competition["universe"]),
        class_line(competition),
        "BARS: %s. Every rule below is a snapshot replay on the frozen snapshot of %s," % (
            competition["bars"], replayed),
        "not forward performance.",
        "SIGNAL VOCABULARY (exactly one per entry, no AND/OR):",
        "  indicator {name: RSI|SMA|EMA|ATR, op, value, window}   (SMA/EMA value is a PRICE",
        "    level, so {\"op\":\"<\",\"value\":0} never fires)",
        "  breakout {lookback, buffer_atr}   (buffer_atr = ATRs of pad beyond the prior extreme)",
        "  cross {fast < slow, kind: SMA|EMA}   (fires on the crossing bar)",
        "  carry {metric: funding_8h_bps, op, value}   (funding caps at 1.0: use >=)",
        "  candlestick {patterns: [closed list of ten], min_count}; the list is",
        "    CDL3WHITESOLDIERS CDLDRAGONFLYDOJI CDLENGULFING CDLHAMMER CDLHARAMI",
        "    CDLINVERTEDHAMMER CDLMORNINGSTAR CDLPIERCING CDLSHOOTINGSTAR CDLTRISTAR",
        "    (CDLEVENINGSTAR and every other TA-Lib name is rejected; the pattern",
        "     decides the side: bullish pattern = LONG, bearish pattern = SHORT)",
        "entry_rule: exactly \"next bar open\". exit_rule: tp_atr, sl_atr, time_stop_bars.",
        "Justification needs 5 fields: why, payer, entry_trigger, invalidation_reason, exit_logic.",
        "Invalidation may only describe the engine's void:",
        "the entry bar opens past the ATR stop measured from the entry price.",
        "FUNDING: %s." % competition["funding"],
        "",
    ]
    lines += section(picked, eligible, unique, top, rank, dedupe, proof_n, min_n, markdown)
    # Apply the harness's own verdict label to each picked rule, as the brief
    # requires that verdict come from scoring.score_agent rather than from a
    # default the digest invents.
    for cls in picked:
        for r in picked[cls]:
            r["verdict"] = verdict_of(r, bars)
    n_bars = min(len(b) for b in bars.values())
    lines += [
        "",
        "TASK: propose 3 NEW rules that differ in MECHANISM from every rule above (a different",
        "payer story, not a parameter variant). For each give the complete entry JSON, one",
        "sentence on the payer, the expected trade count on the %d bars of this snapshot, the" % n_bars,
        "honest trials_declared, and a kill criterion. Then name the ONE rule you would pre-register",
        "first and why. Do not claim any forward or backtested performance.",
    ]
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", default=None,
                    help="season id of an active competition in competitions.json "
                         "(default: the first active competition)")
    ap.add_argument("--top", type=int, default=3)
    ap.add_argument("--min-n", type=int, default=3)
    ap.add_argument("--rank", choices=("shrunk", "mean"), default="shrunk",
                    help="shrunk = mean * n/(n+%d) (default), mean = the raw mean" % SHRINK_K)
    ap.add_argument("--no-dedupe", dest="dedupe", action="store_false",
                    help="let parameter twins of one idea fill separate slots")
    ap.add_argument("--proof-n", type=int, default=PROOF_N,
                    help="trades at which a rule is labelled PROOF instead of LEAD")
    ap.add_argument("--format", choices=("markdown", "text"), default="markdown")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    competitions = load_competitions()
    if args.season is None:
        # CI must not need a season id: competitions.json is the only source of truth.
        args.season = competitions[0]["season"] if competitions else None
    competition = find_competition(args.season, competitions)
    if competition is None:
        sys.stderr.write("season %r is not an active competition; active: %s\n" % (
            args.season, ", ".join(c["season"] for c in competitions)))
        return 2
    text = render(competition, args.top, args.min_n, rank=args.rank, dedupe=args.dedupe,
                  proof_n=args.proof_n, markdown=args.format == "markdown")
    if args.out:
        # newline="\n": the digest is compared byte for byte across runs and machines.
        with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        print("wrote", args.out)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
