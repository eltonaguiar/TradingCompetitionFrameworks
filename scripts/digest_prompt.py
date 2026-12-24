"""Build a self-contained prompt: top strategies per asset class, no GitHub needed.

Usage:
  python scripts/digest_prompt.py [--top 3] [--min-n 3] [--rank shrunk]
                                  [--no-dedupe] [--proof-n 30]
                                  [--format {markdown,text}] [--out digest_prompt.md]

Reads entries/OMS-1/**/*.json and data/season-OMS-1/*.json, replays each valid
entry at its class cost of record, keeps the best distinct ideas per class
(n >= min_n), and prints a prompt an AI without repo access can act on.

Ranking is n-aware by default (--rank shrunk): a small-n rule with one lucky
win must not outrank a long record. De-duplication is on by default so one idea
fills one slot. Each rule carries the reasoning text its entry JSON already
holds (why, payer, regime, trigger, invalidation, exit logic, kill criterion).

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
sys.path.insert(0, os.path.join(ROOT, "scripts"))

# Plain-English signal and exit summaries already exist for the dashboard feed.
from build_dashboard_feed import exit_text, signal_text  # noqa: E402

# Shrinkage constant for the n-aware score mean * n / (n + SHRINK_K).
# A rule with n trades is pulled toward zero by 20 phantom trades. Without it a
# 3-trade rule's noise (+-13% swings) tops the list over any long record, which
# makes the digest a list of lucky small samples instead of the best evidence.
SHRINK_K = 20
PROOF_N = 30
TRUNCATE_AT = 400
NOT_DECLARED = "not declared"


def shrink_score(mean, n):
    """n-aware mean: a small sample is pulled toward zero, a long one is not."""
    return mean * n / (n + SHRINK_K)


def idea_key(row):
    """Identity of one trading idea: same market, side, trigger and time stop.

    tp_atr / sl_atr may differ and the rule still counts as the same idea, so
    parameter twins (tp 3 vs tp 4) cannot fill the list. A different exit
    horizon is a different idea and is kept.
    """
    exit_rule = row.get("exit") if isinstance(row.get("exit"), dict) else {}
    signal = row.get("signal") if isinstance(row.get("signal"), dict) else {}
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


def trade_stats(nets):
    """n, mean % and the WR / PF / expectancy display of score_agent, for any n."""
    n = len(nets)
    wins = [x for x in nets if x > 0]
    gross_loss = -sum(x for x in nets if x <= 0)
    return {
        "n": n,
        "mean": sum(nets) / n,
        "WR": len(wins) / n,
        "PF_1x": (sum(wins) / gross_loss) if gross_loss > 0 else None,
        "expectancy_bps": round(sum(nets) / n * 100.0, 2),
    }


def rank_key(rank):
    """Sort key for --rank: n-aware score, then the mean, both high first."""
    if rank == "mean":
        return lambda r: -r["mean"]
    return lambda r: -shrink_score(r["mean"], r["n"])


def collect(min_n):
    """Replay every valid entry at its class cost; return rows and the bars."""
    from harness import engine, scoring
    data = os.path.join(ROOT, "data", "season-OMS-1")
    # Score on the same bars as the leaderboard: frozen snapshot + supplemental funding.
    # Loading the raw <SYMBOL>.json here made a carry rule unrankable in the digest.
    bars = scoring.load_scored_bars(os.path.join(ROOT, "data"), "OMS-1")
    with open(os.path.join(data, "SNAPSHOT_MANIFEST.json"), encoding="utf-8") as fh:
        universe = set(json.load(fh)["universe"])
    rows = []
    for path in sorted(glob.glob(os.path.join(ROOT, "entries", "OMS-1", "**", "*.json"),
                                 recursive=True)):
        try:
            with open(path, encoding="utf-8") as fh:
                e = json.load(fh)
        except (OSError, ValueError):
            continue
        if not isinstance(e, dict) or e.get("symbol") not in bars:
            continue
        if engine.validate_entry(e, universe=universe):
            continue
        tr = engine.replay(e, bars[e["symbol"]], 0,
                           scoring.CLASS_COST_BP.get(e.get("asset_class"), 0))
        if len(tr) < min_n:
            continue
        nets = [t["net_pct"] for t in tr]
        stats = trade_stats(nets)
        prereg = e.get("pre_registration")
        rows.append({
            "class": e.get("asset_class"), "symbol": e["symbol"], "side": e.get("side"),
            "signal": e.get("signal"), "exit": e.get("exit_rule"),
            "n": stats["n"], "mean": stats["mean"], "stats": stats,
            "agent_id": e.get("agent_id"), "hypothesis_id": e.get("hypothesis_id"),
            "justification": e.get("justification"),
            "kill_criterion": (e.get("kill_criterion")
                               or (prereg.get("kill_criterion")
                                   if isinstance(prereg, dict) else None)),
            "path": os.path.relpath(path, ROOT).replace(os.sep, "/"),
            "entry": e,
        })
    return rows, bars


def select(rows, top, rank="shrunk", dedupe=True):
    """Best ``top`` rows of one class, one slot per idea.

    Returns the chosen rows and the number of distinct ideas available.
    """
    ordered = sorted(rows, key=lambda r: (rank_key(rank)(r), r["symbol"] or "",
                                          r["side"] or "", r["agent_id"] or "",
                                          r["path"]))
    ideas = set()
    origins = set()
    chosen = []
    for r in ordered:
        key = idea_key(r)
        if dedupe:
            if key in ideas or origin_key(r) in origins:
                continue
            origins.add(origin_key(r))
        ideas.add(key)
        chosen.append(r)
    return chosen[:top], len(chosen)


def classify(rows, top, rank, dedupe):
    """Split rows per class and select each class's list."""
    by_class = {}
    for r in rows:
        by_class.setdefault(r["class"], []).append(r)
    picked = {}
    eligible = len(rows)
    unique = 0
    for cls in sorted(by_class, key=lambda c: (c is None, c)):
        picked[cls], available = select(by_class[cls], top, rank, dedupe)
        unique += available
    return picked, eligible, unique


def verdict_of(row, bars):
    """Verdict as harness.scoring defines it for this rule on its own."""
    from harness import scoring
    return scoring.score_agent(row["agent_id"], [row["entry"]], bars, lambda e: 0)["verdict"]


def _num(value, fmt, missing="n/a"):
    return missing if value is None else fmt % value


def signal_summary(row):
    """signal_text for this rule. The entry's side decides high/low when the
    signal block does not declare one, so a SHORT breakout never reads 'high'."""
    signal = row.get("signal")
    if not isinstance(signal, dict):
        return signal_text(signal)
    if signal.get("side") is None and row.get("side"):
        signal = dict(signal, side=row["side"])
    return signal_text(signal)


def _rule_line(index, row, proof_n):
    s = row["stats"]
    label = "PROOF" if s["n"] >= proof_n else "LEAD"
    horizon = ("%d+ trades" % proof_n if label == "PROOF"
               else "under %d trades" % proof_n)
    return [
        "%d. %s %s - %s, %s [%s: n=%d, %s]" % (
            index, row["symbol"], row["side"], signal_summary(row),
            exit_text(row["exit"]), label, s["n"], horizon),
        "   numbers: n=%d, mean %+.2f%%, WR %s, PF(1x) %s, expectancy %+.2f bps, "
        "verdict %s" % (s["n"], s["mean"], _num(s["WR"] * 100.0, "%.1f%%"),
                        _num(s["PF_1x"], "%.2f"), s["expectancy_bps"], row["verdict"]),
    ]


def rule_block(index, row, proof_n):
    """One numbered rule: machine-readable head line, then the logic in words."""
    j = row["justification"]
    return _rule_line(index, row, proof_n) + [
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
        "   json: %s + %s" % (json.dumps(row["signal"], sort_keys=True),
                              json.dumps(row["exit"], sort_keys=True)),
    ]


def render(picked, eligible, unique, top, rank, proof_n, markdown):
    """The whole prompt, as a list of lines. Deterministic for a given input."""
    score_desc = ("mean * n/(n+%d), so small-n rules sink" % SHRINK_K
                  if rank == "shrunk" else "raw mean % per trade")
    lines = [
        "UNIVERSE: BTCUSDT ETHUSDT SOLUSDT DOGEUSDT SHIBUSDT PEPEUSDT WIFUSDT BONKUSDT",
        "CLASS OF RECORD (sets cost, must match the symbol): BTC/ETH/SOL = CRYPTO (9.97 bp);",
        "DOGE/SHIB/PEPE/WIF/BONK = MEMECOIN (70 bp).",
        "SIGNAL VOCABULARY (exactly one per entry, no AND/OR):",
        "  indicator {name: RSI|SMA|EMA|ATR, op, value, window}",
        "  breakout {lookback, buffer_atr}   (buffer_atr is IGNORED by the engine)",
        "  cross {fast < slow, kind: SMA|EMA}",
        "  carry {metric: funding_8h_bps, op, value}   (funding caps at 1.0: use >=)",
        "  candlestick {patterns: [TA-Lib names], min_count}",
        "entry_rule: exactly \"next bar open\". exit_rule: tp_atr, sl_atr, time_stop_bars.",
        "Justification needs 5 fields: why, payer, entry_trigger, invalidation_reason, exit_logic.",
        "Invalidation may only describe the engine's void:",
        "the entry bar opens past the ATR stop measured from the entry price.",
        "Funding is joined from the supplemental series at scoring time on every symbol,",
        "in bps, capped at 1.0 for BTC/ETH/SOL/DOGE and 0.5 for WIF.",
        "",
        "BEST RULES PER CLASS (replayed on a 200-bar snapshot at cost of record).",
        "Ranked by %s." % score_desc,
        "n is the trade count. LEAD means under %d trades: too few to read a win rate" % proof_n,
        "or a DSR, so a LEAD is a lead, not proof. PROOF means %d or more trades." % proof_n,
        "One slot per idea: a rule with the same symbol, side, signal type and time stop",
        "as a rule already listed is skipped, so parameter twins cannot fill the list.",
        "",
        "ELIGIBLE: %d rules replayed, %d unique ideas after de-duplication, "
        "showing top %d per class." % (eligible, unique, top),
    ]
    for cls in picked:
        lines.append("")
        lines.append(("### %s" if markdown else "%s:") % cls)
        if not picked[cls]:
            lines.append("  no rule met the bar")
        for i, row in enumerate(picked[cls], 1):
            lines.extend(rule_block(i, row, proof_n))
    lines += [
        "",
        "TASK: propose 3 NEW rules that differ in MECHANISM from every rule above (a different",
        "payer story, not a parameter variant). For each give the complete entry JSON, one",
        "sentence on the payer, the expected trade count on 200 daily bars, the honest",
        "trials_declared, and a kill criterion. Then name the ONE rule you would pre-register",
        "first and why. Do not claim any forward or backtested performance.",
    ]
    return lines


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=3)
    ap.add_argument("--min-n", type=int, default=3)
    ap.add_argument("--rank", choices=("shrunk", "mean"), default="shrunk")
    ap.add_argument("--no-dedupe", dest="dedupe", action="store_false")
    ap.add_argument("--proof-n", type=int, default=PROOF_N)
    ap.add_argument("--format", choices=("markdown", "text"), default="markdown")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)

    rows, bars = collect(args.min_n)
    picked, eligible, unique = classify(rows, args.top, args.rank, args.dedupe)
    for cls in picked:
        for row in picked[cls]:
            row["verdict"] = verdict_of(row, bars)
    now = _dt.datetime.now(_dt.timezone.utc)
    try:
        from zoneinfo import ZoneInfo
        local = now.astimezone(ZoneInfo("America/New_York"))
    except Exception:  # no tzdata: December is EST = UTC-5
        local = now - _dt.timedelta(hours=5)
    stamp = local.strftime("%Y-%m-%d %H:%M %Z")
    head = [
        "DIGEST GENERATED: %s (%s UTC) - regenerate if older than the latest entries." % (
            stamp, now.strftime("%Y-%m-%dT%H:%MZ")),
        "",
        "You are helping design entries for TCF OMS-1 (paper only). You have NO access to the",
        "repository, so every rule you need is below.",
        "",
    ]
    lines = head + render(picked, eligible, unique, args.top, args.rank,
                          args.proof_n, args.format == "markdown")
    text = "\n".join(lines) + "\n"
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        print("wrote", args.out)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
