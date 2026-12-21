"""Build a self-contained prompt: top strategies per asset class, no GitHub needed.

Usage:
  python scripts/digest_prompt.py [--top 3] [--min-n 3] [--out digest_prompt.md]

Reads entries/OMS-1/**/*.json and data/season-OMS-1/*.json, replays each valid
entry at its class cost of record, keeps the best rules per class (n >= min_n),
and prints a prompt an AI without repo access can act on. Emits markdown by
default; pass --format text for a plain block.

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


def collect(top, min_n):
    from harness import engine, scoring
    data = os.path.join(ROOT, "data", "season-OMS-1")
    # Score on the same bars as the leaderboard: frozen snapshot + supplemental funding.
    # Loading the raw <SYMBOL>.json here made a carry rule unrankable in the digest.
    bars = scoring.load_scored_bars(os.path.join(ROOT, "data"), "OMS-1")
    universe = set(json.load(open(os.path.join(data, "SNAPSHOT_MANIFEST.json")))["universe"])
    rows = []
    for path in glob.glob(os.path.join(ROOT, "entries", "OMS-1", "**", "*.json"), recursive=True):
        try:
            e = json.load(open(path))
        except (OSError, ValueError):
            continue
        if not isinstance(e, dict) or e.get("symbol") not in bars:
            continue
        if engine.validate_entry(e, universe=universe):
            continue
        tr = engine.replay(e, bars[e["symbol"]], 0, scoring.CLASS_COST_BP.get(e.get("asset_class"), 0))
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


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=3)
    ap.add_argument("--min-n", type=int, default=3)
    ap.add_argument("--format", choices=("markdown", "text"), default="markdown")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    from harness import engine, scoring
    best, _ = collect(args.top, args.min_n)
    now = _dt.datetime.now(_dt.timezone.utc)
    try:
        from zoneinfo import ZoneInfo
        local = now.astimezone(ZoneInfo("America/New_York"))
    except Exception:  # no tzdata: December is EST = UTC-5
        local = now - _dt.timedelta(hours=5)
    stamp = local.strftime("%Y-%m-%d %H:%M %Z")
    lines = [
        "DIGEST GENERATED: %s (%s UTC) - regenerate if older than the latest entries." % (
            stamp, now.strftime("%Y-%m-%dT%H:%MZ")),
        "",
        "You are helping design entries for TCF OMS-1 (paper only). You have NO access to the",
        "repository, so every rule you need is below.",
        "",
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
        "BEST VERIFIED RULES PER CLASS (replayed on a 200-bar snapshot at cost of record;",
        "n is the trade count - under 30 means no win rate or DSR is readable, so these are",
        "leads, not proof):",
    ]
    for cls in sorted(best):
        lines.append("")
        lines.append("%s:" % cls)
        for r in best[cls]:
            lines.append("  - %s %s %s | exit %s | n=%d mean=%+.2f%% | agent %s" % (
                r["symbol"], r["side"], json.dumps(r["signal"]), json.dumps(r["exit"]),
                r["n"], r["mean"], r["agent"]))
    lines += [
        "",
        "TASK: propose 3 NEW rules that differ in MECHANISM from every rule above (a different",
        "payer story, not a parameter variant). For each give the complete entry JSON, one",
        "sentence on the payer, the expected trade count on 200 daily bars, the honest",
        "trials_declared, and a kill criterion. Then name the ONE rule you would pre-register",
        "first and why. Do not claim any forward or backtested performance.",
    ]
    text = "\n".join(lines) + "\n"
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
        print("wrote", args.out)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
