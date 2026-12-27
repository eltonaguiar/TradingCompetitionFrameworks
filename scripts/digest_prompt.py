"""Build a self-contained prompt: ranked rules per asset class, no GitHub needed.

Usage:
  python scripts/digest_prompt.py --season <id> [--top 3] [--min-n 3] [--rank shrunk|mean] [--out digest.md]

The competition is one of the active competitions in competitions.json; any other
season id exits with status 2. Reads entries/<season>/**/*.json and the bars of
data/season-<season>/, replays each valid entry at its class cost of record
(harness.scoring.CLASS_COST_BP), and prints a prompt an AI without repo access can
act on. Every competition fact in the prompt (name, universe, classes and costs,
funding, bars, the signal vocabulary, the n=30 proof gate) is read from the
competition record, the engine, the snapshot manifest and scoring, never typed here.

Two things about the ranking, because a prompt that lists one rule cannot ask for a
rule that differs from "every rule above":

  - Ranking is by a shrunk score, ``mean * n / (n + SHRINK_K)``, not by raw mean:
    a 3-trade fluke cannot outrank a 50-trade rule. ``--rank mean`` restores the old
    order.
  - Rules are deduplicated by mechanism: one slot per (symbol, side, mechanism
    family) and one per (agent, hypothesis_id), so a parameter variant does not
    consume a slot that a different payer story could use.
  - When a class holds no rule at the proof gate (scoring.MIN_RESOLVED), its leads
    are listed and the class line states how many rules replay and which mechanism
    families they use, instead of "no rule qualified".

Bar data comes from scoring.load_scored_bars (frozen snapshot with supplemental
funding), so a rule's trade count here matches the published leaderboard.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import glob
import json
import os
import re
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

INTERVAL_NAMES = {"1d": "daily", "1h": "hourly"}

# The shrinkage constant of the ranking score: a rule is scored as if it had
# SHRINK_K trades of 0% net return behind its measured mean, so the score of a
# small sample is pulled toward zero and cannot outrank a longer one by luck.
SHRINK_K = 20

# Justification text is quoted for the reader, not archived: one line each, and a
# long `why` is cut rather than allowed to push the rule list off the page.
SHORT_TEXT = 240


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


def strip_stamp(text):
    """``text`` with its leading DIGEST GENERATED line and blank line removed.

    A combined digest stamps once at the top, so a competition section appended
    under it must not repeat the stamp two lines below the header.
    """
    lines = text.splitlines(True)
    if lines and lines[0].startswith("DIGEST GENERATED:"):
        del lines[0]
        while lines and not lines[0].strip():
            del lines[0]
    return "".join(lines)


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


# --------------------------------------------------------------- ranking


def shrunk_score(mean, n):
    """``mean * n / (n + SHRINK_K)``: the ranking score, an n-aware mean."""
    if not n:
        return 0.0
    return mean * n / float(n + SHRINK_K)


def mechanism(signal):
    """The mechanism family of a signal, as the prompt names it.

    A candlestick rule is one family whatever its pattern set: a set of patterns is
    a parameter of the same mechanism, and printing each set made the family line
    longer than the rule list. ``signal_type`` is the coarser key the dedupe uses.
    """
    signal = signal if isinstance(signal, dict) else {}
    stype = signal.get("type")
    if stype == "indicator":
        return "indicator %s" % signal.get("name")
    if stype == "cross":
        return "cross %s" % signal.get("kind")
    if stype == "event":
        return "event %s" % signal.get("kind")
    if stype == "streak":
        return "streak %s" % mechanism(signal.get("condition"))
    if stype == "bar_strength":
        return "bar_strength"
    if stype == "gap":
        return "gap"
    if stype == "gap_reclaim":
        return "gap_reclaim %s" % signal.get("direction")
    if stype == "funding_acceleration":
        return "funding_acceleration"
    if stype == "relative_volume":
        return "relative_volume"
    if stype == "failed_breakout":
        return "failed_breakout"
    if stype == "path_efficiency":
        return "path_efficiency"
    return str(stype)


def signal_type(signal):
    """A signal's type, the coarse key of a rule: a threshold change is not a new rule."""
    return str((signal if isinstance(signal, dict) else {}).get("type"))


def _num(value):
    """A number as the prompt prints it: no trailing zeros, no exponent noise."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return "%g" % value
    return repr(value)


def rule_text(signal):
    """The rule in the vocabulary's own words: ``indicator RSI(2) < 15``."""
    signal = signal if isinstance(signal, dict) else {}
    stype = signal.get("type")
    if stype == "indicator":
        return "indicator %s(%s) %s %s" % (signal.get("name"), _num(signal.get("window", 14)),
                                           signal.get("op"), _num(signal.get("value")))
    if stype == "breakout":
        return "breakout lookback %s buffer %s ATR" % (
            _num(signal.get("lookback", 20)), _num(signal.get("buffer_atr", 0) or 0))
    if stype == "cross":
        return "cross %s %s/%s" % (signal.get("kind"), _num(signal.get("fast")),
                                   _num(signal.get("slow")))
    if stype == "carry":
        return "carry funding %s %s bps" % (signal.get("op"), _num(signal.get("value")))
    if stype == "candlestick":
        pats = [str(p).replace("CDL", "") for p in (signal.get("patterns") or [])]
        return "candlestick %s min_count %s" % ("+".join(pats), _num(signal.get("min_count", 1)))
    if stype == "event":
        parts = ["event %s" % signal.get("kind")]
        for key, op in (("volume_ratio", ">="), ("range_ratio", "<=")):
            if signal.get(key) is not None:
                parts.append("%s %s %s" % (key, op, _num(signal[key])))
        return " ".join(parts)
    if stype == "streak":
        cond = signal.get("condition")
        inner = rule_text(cond) if isinstance(cond, dict) else "?"
        return "streak %s x%s %s" % (inner, _num(signal.get("bars")),
                                       signal.get("direction", "either"))
    if stype == "bar_strength":
        return "bar_strength %s %s" % (signal.get("op"), _num(signal.get("value")))
    if stype == "gap":
        ref = signal.get("reference", "prev_close")
        suffix = "" if ref == "prev_close" else " vs %s" % ref
        return "gap %s %s%s" % (signal.get("op"), _num(signal.get("value")), suffix)
    if stype == "gap_reclaim":
        return "gap_reclaim %s min_gap %s" % (signal.get("direction"),
                                                _num(signal.get("min_gap")))
    if stype == "funding_acceleration":
        return "funding_acceleration %s %s" % (signal.get("op"),
                                                 _num(signal.get("value")))
    if stype == "relative_volume":
        return "relative_volume(%s) %s %s" % (
            _num(signal.get("window", 20)),
            signal.get("op"), _num(signal.get("value")))
    if stype == "failed_breakout":
        return "failed_breakout lookback %s buffer %s ATR" % (
            _num(signal.get("lookback", 20)), _num(signal.get("buffer_atr", 0) or 0))
    if stype == "path_efficiency":
        return "path_efficiency(%s) %s %s" % (
            _num(signal.get("window", 20)),
            signal.get("op"), _num(signal.get("value")))
    return json.dumps(signal, sort_keys=True)


def exit_text(exit_rule):
    """The exit in words: ``TP 2xATR / SL 1xATR / 10-bar stop``."""
    exit_rule = exit_rule if isinstance(exit_rule, dict) else {}
    parts = []
    for key, template in (("tp_atr", "TP %sxATR"), ("tp_pct", "TP %s%%"),
                          ("sl_atr", "SL %sxATR"), ("sl_pct", "SL %s%%")):
        if key in exit_rule:
            parts.append(template % _num(exit_rule[key]))
    if exit_rule.get("time_stop_bars") is not None:
        parts.append("%s-bar stop" % _num(exit_rule["time_stop_bars"]))
    return " / ".join(parts) or json.dumps(exit_rule, sort_keys=True)


def _short(text):
    """One line of at most SHORT_TEXT characters, whitespace collapsed."""
    if not isinstance(text, str):
        return ""
    flat = " ".join(text.split())
    return flat if len(flat) <= SHORT_TEXT else flat[:SHORT_TEXT - 4].rstrip() + " ..."


def select_rows(rows, top, min_n, rank="shrunk"):
    """The rules to list, deduplicated and split into PROOF and LEAD tiers.

    ``rows`` are the replay rows of ``collect``. Ranking is by ``score`` (shrunk)
    or by ``mean`` when ``rank == "mean"``. Dedupe runs before the per-tier cut, so
    a parameter twin of a listed rule never displaces a different mechanism.

    PROOF is n >= scoring.MIN_RESOLVED (a win rate or DSR is readable there); LEAD
    is min_n <= n < MIN_RESOLVED. ``top`` caps each tier of each class separately,
    so one busy class cannot spend the whole budget.
    """
    from harness import scoring
    proof_floor = max(min_n, scoring.MIN_RESOLVED)
    if rank == "mean":
        ordered = sorted(rows, key=lambda r: (-r["mean"], -r["n"], r["symbol"], r["side"]))
    else:
        ordered = sorted(rows, key=lambda r: (-r["score"], -r["n"], r["symbol"], r["side"]))
    # Of two parameter twins, the one to stand for the family is the one with the most
    # evidence, not the one with the best score: keeping the score leader silently
    # replaced a 54-trade PROOF rule with its own 27-trade LEAD variant.
    def _evidence(row):
        return (row["n"], row["score"])

    def _key(row):
        # A threshold, window or hold change is a parameter of the same rule, not a new
        # mechanism: keying on the family is what stops five carry thresholds on one
        # symbol from occupying five slots.
        return (row["class"], row["symbol"], row["side"], row["mechanism"])

    def _hyp_key(row):
        # One slot per declared hypothesis. A missing hypothesis_id is NOT a shared
        # hypothesis: keying on (agent, None) collapsed every entry an agent filed
        # without one into a single slot and emptied whole classes.
        hyp = row["hypothesis"] if isinstance(row["hypothesis"], str) and row["hypothesis"].strip() else None
        return (row["class"], row["agent"], hyp) if hyp else None

    by_rule, by_hyp, free = {}, {}, []
    for row in ordered:
        by_rule.setdefault(_key(row), []).append(row)
    for twins in by_rule.values():
        best = max(twins, key=_evidence)
        hyp_key = _hyp_key(best)
        if hyp_key is None:
            free.append(best)
        else:
            by_hyp.setdefault(hyp_key, []).append(best)
    kept = free + [max(rows_, key=_evidence) for rows_ in by_hyp.values()]
    ordered = sorted(kept, key=lambda r: (-r["mean"], -r["n"], r["symbol"], r["side"])) if rank == "mean" \
        else sorted(kept, key=lambda r: (-r["score"], -r["n"], r["symbol"], r["side"]))
    out = []
    # ``top`` is a per-class, per-tier cap: a global cap let one busy class spend the
    # whole budget and left the other classes with no rule at all.
    for cls in sorted({r["class"] for r in ordered}):
        in_class = [r for r in ordered if r["class"] == cls]
        for tier, lo, hi in (("PROOF", proof_floor, None), ("LEAD", min_n, scoring.MIN_RESOLVED - 1)):
            take = [r for r in in_class if r["n"] >= lo and (hi is None or r["n"] <= hi)]
            for row in take[:top]:
                labelled = dict(row)
                labelled["tier"] = tier
                out.append(labelled)
    return out


# --------------------------------------------------------------- collection


def collect(competition):
    """Replay every valid entry of the competition; return every row with n >= 1.

    A row is kept even with one trade, because the class line states how many rules
    replay in the class and which mechanisms they use: dropping them here is what
    made a class with 22 replaying rules read as "no rule qualified". ``select_rows``
    applies the listing cut.

    A roll warning (a breakout or cross on a bar file with a roll_flag bar) is not
    an error, so a warned entry is replayed.
    """
    from harness import engine, scoring
    bars, universe = load_bars(competition)
    season = competition["season"]
    rows = []
    unreadable = 0
    failed_intake = 0
    for path in glob.glob(os.path.join(ROOT, "entries", season, "**", "*.json"), recursive=True):
        try:
            with open(path, encoding="utf-8") as fh:
                e = json.load(fh)
        except (OSError, ValueError):
            # A file that cannot be parsed must be visible: a digest that silently
            # dropped it would under-count the class and read as "the class has
            # nothing here" when the season simply holds a broken file.
            unreadable += 1
            continue
        if not isinstance(e, dict) or e.get("symbol") not in bars:
            failed_intake += 1
            continue
        symbol_bars = bars.get(e["symbol"])
        findings = engine.validate_entry(e, universe=universe, bars=symbol_bars)
        if any(not engine.is_warning(x) for x in findings):
            # Rejected at intake (missing required field, bad asset_class, symbol
            # outside the universe, ...). Same visibility argument as above.
            failed_intake += 1
            continue
        cost = scoring.cost_for(e.get("asset_class"))
        tr = engine.replay(e, bars[e["symbol"]], 0, cost, market=bars)
        if not tr:
            continue
        nets = [t["net_pct"] for t in tr]
        mean = sum(nets) / len(nets)
        try:
            fire = engine.signal_fire_rate(e, bars[e["symbol"]])
        except (KeyError, ValueError, TypeError):
            # An unreadable signal gets no measured rate; inventing 0% would read as
            # "this rule rarely fires", which is the opposite of what it means.
            fire = None
        justification = e.get("justification") if isinstance(e.get("justification"), dict) else {}
        rows.append({
            "class": e.get("asset_class"), "symbol": e["symbol"], "side": e.get("side"),
            "signal": e.get("signal"), "exit": e.get("exit_rule"),
            "entry_rule": e.get("entry_rule"),
            "n": len(nets), "mean": mean, "score": shrunk_score(mean, len(nets)),
            "fire": fire, "mechanism": mechanism(e.get("signal")),
            "type": signal_type(e.get("signal")),
            "agent": e.get("agent_id"), "entry_id": e.get("entry_id"),
            "hypothesis": e.get("hypothesis_id"),
            "why": justification.get("why"), "payer": justification.get("payer"),
            "kill": e.get("kill_criterion"),
            "filter": e.get("filter"),
        })
    return rows, bars, (unreadable, failed_intake)


# --------------------------------------------------------------- rendering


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


def named_intervals(text):
    """The intervals a prose description of the bars CLAIMS: {'1d'}, {'1d','1h'}, ...

    Read per clause and skip a negated one, because the corrected OMS-1 description
    says "daily only; ... no hourly series" -- naming an interval to deny it is not
    a claim that the snapshot holds it.
    """
    out = set()
    for clause in re.split(r"[;,.()]", str(text or "").lower()):
        labels = {key for key, label in INTERVAL_NAMES.items()
                  if re.search(r"\b%s\b" % label, clause)}
        if labels and not re.search(r"\b(no|not|never|without|none)\b", clause):
            out |= labels
    return out


def engine_refs():
    """The reference names an entry order may name, from the engine's own set."""
    from harness import engine
    return sorted(engine.ENTRY_REFS)


def bars_lines(competition, bars, snapshot):
    """The measured BARS line, plus a warning when the season's description disagrees.

    The snapshot manifest and the bar files are what a rule is replayed on, so they
    are the authority. ``competitions.json`` said OMS-1 had "daily and hourly" bars
    while the frozen snapshot holds one daily file per symbol; the sentence is
    printed for the reader, and where it names an interval no scored file holds, the
    disagreement is stated instead of being repeated as fact.
    """
    interval = snapshot.get("interval")
    named = named_intervals(competition.get("bars"))
    lines = [
        "BARS: %s, one bar file per symbol, at interval %r - the only interval scored here." % (
            bar_text(bars, interval), interval),
        "Every rule below is a snapshot replay on that frozen snapshot, not forward performance.",
    ]
    missing = sorted(named - {interval})
    if missing:
        lines += [
            "BAR WARNING: competitions.json describes this season's bars as %r, but this snapshot" % (
                competition.get("bars"),),
            "holds no %s bar file at all. A rule that needs the missing series replays to zero" % (
                " or ".join(INTERVAL_NAMES.get(i, i) for i in missing)),
            "trades here, so trust the measured line above, not the description.",
        ]
    return lines


def funding_symbols(bars):
    """How many symbols of the snapshot carry a funding print, and how many do not."""
    with_funding = [s for s, bs in bars.items() if any(b.get("funding_8h_bps") is not None for b in bs)]
    return sorted(with_funding), sorted(set(bars) - set(with_funding))


def funding_extremes(bars):
    """``(min, max, shares_at_max)`` of the funding prints in the snapshot.

    Read, never typed: a threshold at the snapshot's own maximum needs ``>=`` because
    some bars sit exactly on it, and a digest that guessed the cap sent agents at a
    value no bar ever exceeds.
    """
    values = [b["funding_8h_bps"] for bs in bars.values() for b in bs
              if isinstance(b, dict) and b.get("funding_8h_bps") is not None]
    if not values:
        return None
    high = max(values)
    at_max = sum(1 for v in values if v == high)
    return min(values), high, float(at_max) / len(values)


def vocabulary_lines(bars=None):
    """The signal vocabulary, read from the engine and indicators, never typed out.

    ``bars`` decides whether ``carry`` is offered at all: a season with no funding
    print anywhere cannot replay a carry signal, and listing it invited a rule that
    scores zero trades.
    """
    from harness import engine, indicators
    patterns = indicators.CANDLE_PATTERNS
    bullish = sorted(p for p in patterns if p in engine.BULLISH_PATTERNS)
    bearish = sorted(p for p in patterns if p in engine.BEARISH_PATTERNS)
    lines = [
        "SIGNAL VOCABULARY (exactly one per entry, no AND/OR):",
        "  indicator {name: RSI|SMA|EMA|ATR, op, value, window}   (window defaults 14, min 2;",
        "    SMA/EMA value is a PRICE level, so {\"op\":\"<\",\"value\":0} never fires)",
        "  breakout {lookback, buffer_atr}   (buffer_atr = ATRs of pad beyond the prior extreme)",
        "  cross {fast < slow, kind: SMA|EMA}   (fires on the crossing bar)",
    ]
    carried, unfunded = funding_symbols(bars or {})
    if carried:
        extremes = funding_extremes(bars or {})
        advice = "fires on %d of %d symbols" % (len(carried), len(carried) + len(unfunded))
        if extremes:
            low, high, share = extremes
            advice += "; prints range %+.2f to %+.2f bps and %.0f%% of them sit at the top, so" \
                      " op value above %+.2f never fires and a threshold at %+.2f needs >=" % (
                          low, high, 100.0 * share, high, high)
        lines.append("  carry {metric: funding_8h_bps, op, value}   (" + advice + ")")
        if unfunded:
            lines.append("    funding is null on every bar of %s, so carry never fires there"
                         % " ".join(unfunded))
    else:
        lines.append("  (no carry: no symbol of this snapshot carries a funding print)")
    lines += [
        "  candlestick {patterns: [any of the names below], min_count}",
        "    bullish: " + " ".join(bullish),
        "    bearish: " + " ".join(bearish),
        "    (a set that is all-bullish needs LONG and all-bearish needs SHORT; any other",
        "     TA-Lib name is rejected at intake)",
        "  event {kind, volume_ratio, range_ratio, volume_window, range_window}   (fires on the",
        "    event bar itself; kind is one of " + " ".join(engine.EVENT_KINDS) + ";",
        "    volume_ratio >= 1 is a volume spike, range_ratio in (0,1] is a compression, both",
        "    optional, each read against a trailing median that excludes the event bar)",
        "  streak {condition, bars, direction}   (a stateful run: condition is any ONE signal",
        "    above and must hold on `bars` consecutive sessions (int >= 2); direction is one of",
        "    " + " ".join(engine.STREAK_DIRECTIONS) + " - either: condition fires on all bars; same: the condition's boolean",
        "    state is the same on all bars; flip: the run ends on this bar)",
        "  bar_strength {op, value}   (where the close sits inside the bar's own range:",
        "    (close - low) / (high - low) in [0, 1], compared to `value` with op one of",
        "    " + " ".join(engine.BAR_STRENGTH_OPS) + "; fires on the bar itself, side-blind)",
        "  gap {op, value, reference}   (the overnight gap: (open - reference) / abs(reference),",
        "    decimal, e.g. -0.01 = -1%; op one of " + " ".join(engine.GAP_OPS) + "; reference one of",
        "    " + " ".join(engine.GAP_REFERENCES) + ", default prev_close; fires on the gapless bar itself, side-blind)",
        "  gap_reclaim {direction, min_gap}   (a gap the SAME session closed back across the prior close:",
        "    direction one of " + " ".join(engine.GAP_RECLAIM_DIRECTIONS) + "; min_gap in (0, 1); down: open <= prev_close*(1-min_gap) and close >= prev_close;",
        "    up: open >= prev_close*(1+min_gap) and close <= prev_close; side-blind, roll-sensitive)",
        "  funding_acceleration {op, value}   (the bar-over-bar change in funding_8h_bps: cur - prev,",
        "    bps, op one of " + " ".join(engine.FUNDING_ACCEL_OPS) + "; misses on either bar never fire; side-blind)",
        "  relative_volume {op, value, window}   (the bar's own volume divided by the MEDIAN volume of the",
        "    trailing `window` bars (int >= 2, default 20) which EXCLUDE this bar; value > 0; op one of",
        "    " + " ".join(engine.RELATIVE_VOLUME_OPS) + "; side-blind)",
        "  failed_breakout {lookback, buffer_atr}   (a sweep beyond the prior range whose close came back inside:",
        "    lookback int >= 2, buffer_atr >= 0 in ATR(14); SHORT = high > max(prior highs)+pad and close < max(prior highs);",
        "    LONG = low < min(prior lows)-pad and close > min(prior lows); side selects direction; roll-sensitive)",
        "  path_efficiency {op, value, window}   (signed net displacement over the window's path length:",
        "    (close_i - close_{i-window}) / sum(abs(close_k - close_{k-1})) over the `window` intervals",
        "    (int >= 2, default 20); value in [-1, 1]; op one of " + " ".join(engine.PATH_EFFICIENCY_OPS) + "; side-blind)",
    ]
    leftover = sorted(set(patterns) - set(bullish) - set(bearish))
    if leftover:
        lines.append("    neutral: " + " ".join(leftover))
    return lines


def funding_line(bars):
    """Which symbols carry a funding print, read from the bars that replay the rules.

    A carry signal on a symbol whose bars carry no print never fires, so the symbols
    are listed, not described: competitions.json's prose is not the authority, and
    quoting it beside the measurement only said the same sentence twice.
    """
    carried, unfunded = funding_symbols(bars)
    if not carried:
        return "FUNDING: no symbol of this snapshot carries a funding print, so carry never fires."
    if not unfunded:
        return "FUNDING: every symbol of this snapshot carries a funding print."
    return "FUNDING: funding prints on %s; carry never fires on %s." % (
        " ".join(carried), " ".join(unfunded))


def _rule_hash(row):
    """The rule_hash of the rule a replay row stands for.

    ``collect`` folds an entry into a row keeping every field rule_hash hashes over
    (asset_class, symbol, side, signal, entry_rule, exit_rule, and filter when
    present), so the distinct-rule count of a class is read without re-reading the
    entry files and matches engine.rule_hash exactly - a breadth-filter variant is
    a different rule, not a duplicate of the unfiltered one.
    """
    from harness import engine
    return engine.rule_hash({"asset_class": row["class"], "symbol": row["symbol"],
                             "side": row["side"], "signal": row["signal"],
                             "entry_rule": row["entry_rule"], "exit_rule": row["exit"],
                             "filter": row.get("filter")})


def coverage_line(cls, block, min_n):
    """What a class holds, at the cut the caller asked for.

    A class with 22 replaying rules printed "no rule qualified" when none reached the
    listing cut, which read as a claim about the class rather than about the cut. The
    counts come from the replay rows, so the reader can see the size of the book and
    whether the cut or the season is what emptied the section. The distinct-rule
    count sits beside the file count: a rule filed twice under two ids counts two
    files but one distinct rule, and the line says so instead of hiding it.
    """
    from harness import scoring
    proof = sum(1 for r in block if r["n"] >= scoring.MIN_RESOLVED)
    band = sum(1 for r in block if min_n <= r["n"] < scoring.MIN_RESOLVED)
    distinct = len({_rule_hash(r) for r in block})
    text = "%s: %d entries (%d distinct rule%s) replay here (any n>=1); %d reach PROOF (n>=%d)" % (
        cls, len(block), distinct, "" if distinct == 1 else "s", proof, scoring.MIN_RESOLVED)
    if min_n >= scoring.MIN_RESOLVED:
        # No LEAD band at this cut; still report the band below the gate, or the line
        # reads as "this class has nothing" when in fact it has plenty under 30 trades.
        short = sum(1 for r in block if r["n"] >= 3 and r["n"] < scoring.MIN_RESOLVED)
        if short:
            return text + "; %d more replay at n>=3, below the gate and not listed here." % short
        return text + "."
    return text + " and %d more reach LEAD (n>=%d)." % (band, min_n)


def _clause(text):
    """A kill clause reduced to its words, so punctuation does not defeat a match."""
    return text.strip().strip(".;,").lower()


def _row_block(row, common_kill=None):
    """The lines of one listed rule: the rule, then its logic.

    ``common_kill`` is the kill criterion most rules of the class share; a rule that
    carries it prints nothing, because the class line already quoted it once.
    """
    from harness import scoring
    lost = " LOSS" if row["mean"] < 0 else ""
    if row["fire"] is None:
        fire = "fire rate unreadable"
    else:
        label = scoring.fire_label(row["fire"])
        fire = "fires on %.0f%% of bars%s" % (
            100.0 * row["fire"], (" = %s, not a signal" % label) if label == "EXPOSURE" else "")
    lines = ["  - [%s] %s %s | %s | %s | n=%d mean=%+.2f%%%s score=%+.2f%% | %s | %s | entry_id %s" % (
        row["tier"], row["symbol"], row["side"], rule_text(row["signal"]), exit_text(row["exit"]),
        row["n"], row["mean"], lost, row["score"], fire, row["agent"], row["entry_id"])]
    if row["entry_rule"] and row["entry_rule"] != "next bar open":
        lines.append("      entry: %s" % _short(row["entry_rule"]))
    if row["why"]:
        lines.append("      why: %s" % _short(row["why"]))
    if row["payer"]:
        lines.append("      payer: %s" % _short(row["payer"]))
    kill = " ".join(row["kill"].split()) if isinstance(row["kill"], str) else ""
    # The file-level line already quoted the shared boilerplate verbatim, so only the
    # clauses this rule adds to it are new information. Comparing clauses, not strings,
    # is what catches a kill criterion that repeats the boilerplate and then diverges.
    if kill and common_kill:
        # Compare clauses without their trailing punctuation: a rule that appends to
        # the boilerplate repeats the modal clause ending "retired." as "retired;".
        shared = {_clause(c) for c in common_kill.split(";")}
        extra = [c for c in (p.strip() for p in kill.split(";")) if _clause(c) not in shared]
        if extra:
            added = "; ".join(extra)
            lines.append("      kill: in addition, %s." % (added[:1].lower() + added[1:]))
    elif kill:
        lines.append("      kill: %s" % kill)
    return lines


def render(competition, top, min_n, now=None, *, rank="shrunk", stamp=True):
    """The digest text of one active competition."""
    from harness import scoring
    if now is None:
        now = _dt.datetime.now(_dt.timezone.utc)
    rows, bars, dropped = collect(competition)
    selected = select_rows(rows, top, min_n, rank=rank)
    snapshot = load_snapshot(competition)
    classes = sorted(set(competition["classes"]) | {r["class"] for r in rows})
    lines = []
    if stamp:
        lines += [_stamp(now), ""]
    lines += [
        "You are helping design entries for TCF %s (paper only): %s. You have NO access to the" % (
            competition["season"], competition["name"]),
        "repository, so every rule you need is below.",
        "",
        "UNIVERSE: %s" % " ".join(competition["universe"]),
        class_line(competition),
    ]
    lines += bars_lines(competition, bars, snapshot)
    lines += vocabulary_lines(bars)
    lines += [
        "entry_rule grammar (engine.parse_entry_rule): \"next bar open\", or",
        "  limit|stop <N>%%|<N>atr above|below <%s>, optional GTC <n>h." % "|".join(
            engine_refs()),
        "exit_rule: tp_atr, sl_atr, time_stop_bars.",
        "Justification needs 5 fields: why, payer, entry_trigger, invalidation_reason, exit_logic.",
        "Invalidation may only describe the engine's void:",
        "the entry bar opens past the ATR stop measured from the entry price.",
        funding_line(bars),
        "",
        "RANKED RULES PER CLASS (snapshot replay at cost of record, not forward performance).",
        "Ranked by score = mean x n/(n+%d), so a %d-trade fluke cannot outrank a long sample;" % (
            SHRINK_K, SHRINK_K),
        "a rule's score is what its mean would be if %d zero-return trades sat behind it." % SHRINK_K,
        "PROOF = n >= %d, the engine's MIN_RESOLVED gate, where a win rate and a DSR are" % (
            scoring.MIN_RESOLVED),
        "readable. LEAD = n < %d: a hint, and the only thing this snapshot can say about the" % (
            scoring.MIN_RESOLVED),
        "rule. A LOSS rule lost money in this snapshot; it is listed because it is what its",
        "class has, not as a recommendation.",
        "One slot per (symbol, side, mechanism family) and one per (agent, hypothesis_id): a",
        "threshold, window or hold change of a listed rule is the same rule and was dropped, so",
        "the class line's counts, not this list, are the size of the book.",
        "fire = the share of bars the signal fires on (engine.signal_fire_rate). At %d%% and" % int(
            100 * scoring.EXPOSURE_FIRE_RATE),
        "above the engine labels the rule EXPOSURE: it holds the market most of the time, so its",
        "result is the class's drift, not a signal. Below that it is a SIGNAL.",
    ]
    # Most entries carry the same boilerplate kill criterion. Quoting it once is the
    # same information as quoting it on every row, six times per class.
    kills = Counter(" ".join(r["kill"].split()) for r in selected
                    if isinstance(r["kill"], str) and r["kill"].strip())
    modal_kill = kills.most_common(1)[0][0] if kills and kills.most_common(1)[0][1] > 1 else None
    if modal_kill:
        lines.append("kill criterion on %d of the %d listed rules that quote one: %s" % (
            kills[modal_kill], sum(kills.values()), modal_kill))
    for cls in classes:
        block = [r for r in rows if r["class"] == cls]
        families = Counter(r["mechanism"] for r in block)
        lines += ["", coverage_line(cls, block, min_n)]
        if families:
            lines.append("  mechanisms already replayed in this class: " + ", ".join(
                "%s x%d" % (name, count) for name, count in sorted(families.items(),
                                                                  key=lambda kv: (-kv[1], kv[0]))))
            lines.append("  (a family this line does not name is unused in the class: that is the"
                         " cheapest place to differ)")
        shown = [r for r in selected if r["class"] == cls]
        if not shown:
            lines.append("  nothing of this class is listed at --min-n %d, so no rule below is a lead;" % min_n)
            lines.append("  the mechanisms above are what the class has actually replayed so far.")
            continue
        for tier, header in (("PROOF", "PROOF (readable sample)"),
                             ("LEAD", "LEAD (n < %d, not evidence)" % scoring.MIN_RESOLVED)):
            tier_rows = [r for r in shown if r["tier"] == tier]
            if not tier_rows:
                continue
            lines.append("  %s:" % header)
            for row in tier_rows:
                lines += _row_block(row, modal_kill)
    # Files that could not be read or did not pass intake are counted inside the
    # section, so a broken season is named rather than read as an empty one. The
    # line only appears when something was dropped, keeping a clean digest
    # byte-identical to its previous output.
    if dropped and (dropped[0] or dropped[1]):
        lines += ["", "DROPPED: %d unreadable, %d failed intake" % dropped]
    if not rows:
        lines += ["", "No entry of %s replays to a single trade in this snapshot." % competition["season"]]
    n_bars = min(len(b) for b in bars.values())
    from harness import power, scoring, stats
    z_alpha = power.NORM.inv_cdf(1.0 - power.DEFAULT_ALPHA / 2.0)
    mde_per_ci = power.z_for() / z_alpha
    lines += [
        "",
        "TASK: propose 3 NEW rules for this competition, each using a MECHANISM FAMILY its class",
        "does not list above: a different payer story, not a parameter or threshold variant of a",
        "rule shown. For each give the complete entry JSON, one sentence on the payer, the trade",
        "count you expect on the %d bars of this snapshot, the honest trials_declared, and a kill" % n_bars,
        "criterion. Then name the ONE rule you would pre-register first and why. Do not claim any",
        "forward or backtested performance.",
        "Each entry JSON must also carry a pre_registration.power block, written before any replay",
        "(the T2 gate fails closed without one). Required fields, no others: mde_bps (number > 0),",
        "power (in (0,1), conventionally %.2f), alpha (in (0,1), conventionally %.2f)," % (
            power.DEFAULT_POWER, power.DEFAULT_ALPHA),
        "expected_effective_n (int >= 1: the entry-month clusters the season is expected to",
        "deliver), expected_ci95_bps (CI half-width, number > 0), expected_cost_bps_1x (the class",
        "cost of record from the CLASS OF RECORD line), expected_cost_bps_2x (twice it), symbols",
        "(list of symbols covered), regimes (list of regimes covered). The numbers are one",
        "statement, not three: MDE = (z_{1-alpha/2} + z_{power}) / z_{1-alpha/2} * CI95, so at",
        "power %.2f and alpha %.2f mde_bps = %.4f x expected_ci95_bps (within 10%%), e.g." % (
            power.DEFAULT_POWER, power.DEFAULT_ALPHA, mde_per_ci),
        "expected_ci95_bps 200 gives mde_bps %.1f; pick expected_effective_n honestly, not to" % (200 * mde_per_ci),
        "flatter the rule.",
        "T2 is also judged per (agent_id, hypothesis_id) family: the entries that share one",
        "hypothesis_id are the variants of one idea. A family of one entry has no PBO and",
        "fails the gate, and every family in the book must pass. So file the variants of one",
        "idea under the SAME hypothesis_id - at least %d entries, %d or more for the solid PBO" % (
            stats.PBO_MIN_VARIANTS, scoring.PBO_SOLID_VARIANTS),
        "bar - and give unrelated ideas different hypothesis_ids. Variants must be different",
        "rules (another symbol, side, threshold, window or exit), not a reworded copy of one",
        "rule, which is a duplicate. Every entry of the family needs the power block above.",
    ]
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", required=True, help="season id of an active competition in competitions.json")
    ap.add_argument("--top", type=int, default=10, help="rules listed per class per tier")
    ap.add_argument("--min-n", type=int, default=3, help="minimum trades for a rule to be listed")
    ap.add_argument("--rank", choices=("shrunk", "mean"), default="shrunk",
                    help="shrunk score (default) or raw mean")
    ap.add_argument("--format", choices=("markdown", "text"), default="markdown")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    competitions = load_competitions()
    competition = find_competition(args.season, competitions)
    if competition is None:
        sys.stderr.write("season %r is not an active competition; active: %s\n" % (
            args.season, ", ".join(c["season"] for c in competitions)))
        return 2
    text = render(competition, args.top, args.min_n, rank=args.rank)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
        print("wrote", args.out)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
