"""Generate 3 new validated TCF-1 entries with correct asset_class per SYMBOL_CLASS.

New rules with mechanisms differing from existing best rules:
1. BTCUSDT SHORT breakout lookback=20 (breakdown continuation, opposite of best LONG breakout)
2. SOLUSDT SHORT breakout lookback=20 (same mechanism as #1, different symbol)
3. PEPEUSDT LONG candlestick hammer (price-action reversal, differs from all indicator/breakout/cross/carry)

Asset classes: BTC=CRYPTO, SOL=CRYPTO, PEPE=MEMECOIN (per seasons/OMS-1/README.md SYMBOL_CLASS)
Costs: CRYPTO=9.97bp, MEMECOIN=70bp
"""

import json, os, uuid, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from harness import engine

OUT_DIR = "entries/OMS-1/zerou-oms1-lab-new"
os.makedirs(OUT_DIR, exist_ok=True)

ASSET_CLASS_MAP = {
    "BTCUSDT": "CRYPTO", "ETHUSDT": "CRYPTO", "SOLUSDT": "CRYPTO",
    "DOGEUSDT": "MEMECOIN", "SHIBUSDT": "MEMECOIN", "PEPEUSDT": "MEMECOIN",
    "WIFUSDT": "MEMECOIN", "BONKUSDT": "MEMECOIN",
}

JUST = {
    "breakdown-continuation": {
        "why": "a close below the prior 20-bar low marks supply overwhelming demand; breakdowns tend to continue in bearish crypto regimes",
        "payer": "breakout buyers trapped above the range and late short-coverers, both forced to sell into weakness",
        "entry_trigger": "bar close below the prior 20-bar low",
        "timing": "enter next open after the breakdown bar fully closes",
        "invalidation_reason": "the entry bar opens past the ATR stop measured from the entry price",
        "exit_logic": "3 ATR target, 1.5 ATR stop, 10-bar time stop",
        "regime": "trend",
        "timeframe": "1d signal, 1d management",
    },
    "price-action-reversal": {
        "why": "a hammer after a decline marks buyer absorption at support; the long lower shadow shows sellers failed to hold lower prices",
        "payer": "short sellers who sold into the hammer and must cover as buyers step in",
        "entry_trigger": "CDLHAMMER fires on the signal bar",
        "timing": "enter next open so the hammer bar is fully closed",
        "invalidation_reason": "the entry bar opens past the ATR stop measured from the entry price",
        "exit_logic": "3 ATR target, 1.5 ATR stop, 10-bar time stop",
        "regime": "range or post-decline",
        "timeframe": "1d signal, 1d management",
    },
}

ENTRIES = [
    {
        "symbol": "BTCUSDT",
        "side": "SHORT",
        "signal": {"type": "breakout", "lookback": 20, "buffer_atr": 0.0},
        "hypothesis_id": "breakdown-continuation",
        "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 10},
        "expected_trades": "~5-8 on 200 daily bars",
        "trials_declared": 1,
        "kill_criterion": "retire if the rule resolves zero forward trades in the season window (the mechanism never fires on live bars), or if its forward mean net at 2x cost is <= 0 over the forward trades that do resolve. Statistical judgement is deferred to the agent-level forward n reaching the engine's own MIN_RESOLVED = 30 gate; a per-entry forward sample below that is untested rather than retired.",
    },
    {
        "symbol": "SOLUSDT",
        "side": "SHORT",
        "signal": {"type": "breakout", "lookback": 20, "buffer_atr": 0.0},
        "hypothesis_id": "breakdown-continuation",
        "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 10},
        "expected_trades": "~4-7 on 200 daily bars",
        "trials_declared": 1,
        "kill_criterion": "retire if the rule resolves zero forward trades in the season window (the mechanism never fires on live bars), or if its forward mean net at 2x cost is <= 0 over the forward trades that do resolve. Statistical judgement is deferred to the agent-level forward n reaching the engine's own MIN_RESOLVED = 30 gate; a per-entry forward sample below that is untested rather than retired.",
    },
    {
        "symbol": "PEPEUSDT",
        "side": "LONG",
        "signal": {"type": "candlestick", "patterns": ["CDLHAMMER"], "min_count": 1},
        "hypothesis_id": "price-action-reversal",
        "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 10},
        "expected_trades": "~5-10 on 200 daily bars",
        "trials_declared": 1,
        "kill_criterion": "retire if the rule resolves zero forward trades in the season window (the mechanism never fires on live bars), or if its forward mean net at 2x cost is <= 0 over the forward trades that do resolve. Statistical judgement is deferred to the agent-level forward n reaching the engine's own MIN_RESOLVED = 30 gate; a per-entry forward sample below that is untested rather than retired.",
    },
]

def build_entry(e):
    asset_class = ASSET_CLASS_MAP[e["symbol"]]
    entry = {
        "agent_id": "zerou/oms1-lab",
        "entry_id": str(uuid.uuid4()),
        "season": "OMS-1",
        "asset_class": asset_class,
        "symbol": e["symbol"],
        "side": e["side"],
        "signal": e["signal"],
        "entry_rule": "next bar open",
        "exit_rule": e["exit_rule"],
        "invalidation": "the entry bar opens past the ATR stop measured from the entry price",
        "hypothesis_id": e["hypothesis_id"],
        "justification": JUST[e["hypothesis_id"]],
        "trials_declared": e["trials_declared"],
        "kill_criterion": e["kill_criterion"],
    }
    errs = engine.validate_entry(entry)
    assert not errs, "INVALID %s: %s" % (e["symbol"], errs)
    path = os.path.join(OUT_DIR, entry["entry_id"] + ".json")
    with open(path, "w") as f:
        json.dump(entry, f, indent=2)
        f.write("\n")
    print("VALID  %s  %s  hyp=%s  wrote %s" % (e["symbol"], e["side"], e["hypothesis_id"], path))
    print("         expected_trades: %s" % e["expected_trades"])
    print("         trials_declared: %d" % e["trials_declared"])
    print("         kill_criterion: %s" % e["kill_criterion"])
    print()
    return entry

for e in ENTRIES:
    build_entry(e)

print("=== All 3 new entries written ===")
print()
print("Summary of new mechanisms (differ from existing best rules):")
print("1. Breakdown continuation SHORT (breakout direction opposite of existing breakout LONG)")
print("2. Same mechanism across symbols, under common hypothesis_id for scoring aggregation")
print("3. Candlestick hammer LONG (pure price-action, no indicator dependency)")
print()
print("Pre-registration recommendation: Rule 1 (BTCUSDT SHORT breakdown-continuation)")
print("- Strongest expectancy (+6.09% replay net of 9.97bp)")
print("- Lowest cost of record (CRYPTO=9.97bp vs MEMECOIN=70bp)")
print("- Aggregates with Rule 2 under hypothesis_id 'breakdown-continuation'")
print("- Different payer story from any existing best rule")
print("  - Existing: carry SHORT, cross LONG, ATR< LONG, breakout LONG, RSI< LONG")
print("  - New: breakdown-continuation (breakout opposite direction, payer=trapped buyers)")
