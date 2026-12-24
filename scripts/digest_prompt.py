"""Build a self-contained prompt: top strategies per asset class, no GitHub needed.

Usage:
  python scripts/digest_prompt.py --season <id> [--top 3] [--min-n 3] [--out digest.md]

The competition is one of the active competitions in competitions.json; any other
season id exits with status 2. Reads entries/<season>/**/*.json and the bars of
data/season-<season>/, replays each valid entry at its class cost of record
(harness.scoring.CLASS_COST_BP), keeps the best rules per class (n >= min_n),
and prints a prompt an AI without repo access can act on. Every competition fact
in the prompt (name, universe, classes and costs, funding, bars) is read from the
competition record, the engine and the snapshot, never typed here.

Bar data comes from scoring.load_scored_bars (frozen snapshot with supplemental
funding), so a rule's trade count here matches the published leaderboard.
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


def collect(competition, top, min_n):
    """Replay every valid entry of the competition; return the best ``top`` rules per class.

    Rules are ranked by mean net return over their trades, and only rules with
    at least ``min_n`` trades count. A roll warning (a breakout or cross on a bar
    file with a roll_flag bar) is not an error, so a warned entry is replayed.
    """
    from harness import engine, scoring
    bars, universe = load_bars(competition)
    season = competition["season"]
    rows = []
    for path in glob.glob(os.path.join(ROOT, "entries", season, "**", "*.json"), recursive=True):
        try:
            with open(path, encoding="utf-8") as fh:
                e = json.load(fh)
        except (OSError, ValueError):
            continue
        if not isinstance(e, dict) or e.get("symbol") not in bars:
            continue
        symbol_bars = bars.get(e["symbol"])
        findings = engine.validate_entry(e, universe=universe, bars=symbol_bars)
        if any(not engine.is_warning(x) for x in findings):
            continue
        cost = scoring.cost_for(e.get("asset_class"))
        tr = engine.replay(e, bars[e["symbol"]], 0, cost, market=bars)
        if len(tr) < min_n:
            continue
        nets = [t["net_pct"] for t in tr]
        rows.append({"class": e.get("asset_class"), "symbol": e["symbol"], "side": e.get("side"),
                     "signal": e.get("signal"), "exit": e.get("exit_rule"),
                     "n": len(nets), "mean": sum(nets) / len(nets), "agent": e.get("agent_id")})
    best = {}
    for r in sorted(rows, key=lambda r: -r["mean"]):
        best.setdefault(r["class"], []).append(r)
    return {c: rs[:top] for c, rs in best.items()}, bars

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


def render(competition, top, min_n, now=None):
    """The digest text of one active competition."""
    from harness import scoring
    if now is None:
        now = _dt.datetime.now(_dt.timezone.utc)
    best, bars = collect(competition, top, min_n)
    replayed = bar_text(bars, load_snapshot(competition)["interval"])
    classes = sorted(set(competition["classes"]) | set(best))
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
        "     decides the side: bullish pattern = LONG, bearish = SHORT)",
        "entry_rule: exactly \"next bar open\". exit_rule: tp_atr, sl_atr, time_stop_bars.",
        "Justification needs 5 fields: why, payer, entry_trigger, invalidation_reason, exit_logic.",
        "Invalidation may only describe the engine's void:",
        "the entry bar opens past the ATR stop measured from the entry price.",
        "FUNDING: %s." % competition["funding"],
        "",
        "BEST VERIFIED RULES PER CLASS (snapshot replay at cost of record,",
        "not forward performance; n is the trade count - under %d means no win rate or DSR is" % scoring.MIN_RESOLVED,
        "readable, so these are leads, not proof):",
    ]
    for cls in classes:
        lines.append("")
        if not best.get(cls):
            lines.append("%s: no rule with at least %d trades qualified in this snapshot." % (cls, min_n))
            continue
        lines.append("%s:" % cls)
        for r in best[cls]:
            lines.append("  - %s %s %s | exit %s | n=%d mean=%+.2f%% | agent %s" % (
                r["symbol"], r["side"], json.dumps(r["signal"]), json.dumps(r["exit"]),
                r["n"], r["mean"], r["agent"]))
    if not best:
        lines += ["", "No rule in %s reached %d trades in this snapshot, so no class has a lead." % (
            competition["season"], min_n)]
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
    ap.add_argument("--season", required=True, help="season id of an active competition in competitions.json")
    ap.add_argument("--top", type=int, default=3)
    ap.add_argument("--min-n", type=int, default=3)
    ap.add_argument("--format", choices=("markdown", "text"), default="markdown")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    competitions = load_competitions()
    competition = find_competition(args.season, competitions)
    if competition is None:
        sys.stderr.write("season %r is not an active competition; active: %s\n" % (
            args.season, ", ".join(c["season"] for c in competitions)))
        return 2
    text = render(competition, args.top, args.min_n)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
        print("wrote", args.out)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
