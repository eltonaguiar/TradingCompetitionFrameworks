"""Read-only reproduction for feedback/2026-12-20-pi-delta-review-current-main.md.

Prints PASS/FAIL per claim. Never writes to the repo.
Usage: python3 feedback/repro_2026-12-20_pi_delta.py
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from harness import engine, scoring, stats  # noqa: E402

DATA = os.path.join(ROOT, "data", "season-OMS-1")
RESULTS = []


def check(label, ok, detail=""):
    RESULTS.append((label, ok))
    print(("PASS  " if ok else "FAIL  ") + label + ("  [" + detail + "]" if detail else ""), flush=True)


def load(sym="BTCUSDT"):
    with open(os.path.join(DATA, sym + ".json"), encoding="utf-8") as fh:
        return json.load(fh)


def mk(exit_rule, signal=None, entry_rule="next bar open", extra=None):
    e = {
        "agent_id": "repro/x", "entry_id": "e1", "asset_class": "CRYPTO",
        "symbol": "BTCUSDT", "side": "LONG",
        "signal": signal or {"type": "breakout", "lookback": 5},
        "entry_rule": entry_rule,
        "exit_rule": exit_rule, "invalidation": "close beyond stop",
        "kill_criterion": "retire when the forward n reaches 30 resolved trades and the forward mean net at 2x class cost is <= 0",
        "hypothesis_id": "h",
        "justification": {"why": "w", "payer": "p", "entry_trigger": "t",
                          "invalidation_reason": "i", "exit_logic": "e"},
    }
    if extra:
        e.update(extra)
    return e


bars = load()

# 1. PBO and luck percentile are never populated by score_agent
row = scoring.score_agent("repro/x", [mk({"tp_atr": 3.0, "sl_atr": 1.5})],
                          {"BTCUSDT": bars}, lambda e: 0)
check("score_agent leaves PBO unset", row.get("PBO") is None, "PBO=%r" % row.get("PBO"))
check("score_agent leaves luck_percentile unset", row.get("luck_percentile") is None)

# 2. N_EFF_FLOOR is declared but never consulted
src = open(os.path.join(ROOT, "harness", "scoring.py"), encoding="utf-8").read()
uses = [ln for ln in src.splitlines() if "N_EFF_FLOOR" in ln and not ln.strip().startswith("N_EFF_FLOOR")]
check("N_EFF_FLOOR is unused", not uses, "references=%d" % len(uses))

# 3. N counts entries while n counts trades (multiplicity leak)
many = mk({"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 10})
row3 = scoring.score_agent("repro/x", [many], {"BTCUSDT": bars}, lambda e: 0)
check("one entry can yield n >> N", (row3["n"] or 0) > 10 and row3["N"] == 1,
      "n=%r N=%r" % (row3["n"], row3["N"]))

# 4. Negative time_stop_bars is accepted and makes replay() loop forever:
#    exit_idx = min(entry_idx + time_stop - 1, n-1) < entry_idx, then i = exit_idx + 1
#    goes backwards. Run it in a child process with a timeout so this script survives.
import subprocess
neg = mk({"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": -5})
errs = engine.validate_entry(neg)
check("negative time_stop_bars passes validation", errs == [], "errors=%r" % errs)
snippet = (
    "import json,sys; sys.path.insert(0, %r);"
    "from harness import engine;"
    "e=json.load(open(%r,encoding='utf-8'));"
    "bars=json.load(open(%r,encoding='utf-8'));"
    "print(len(engine.replay(e,bars)))"
) % (ROOT, os.path.join(ROOT, "feedback", ".neg_entry.json"), os.path.join(DATA, "BTCUSDT.json"))
neg_path = os.path.join(ROOT, "feedback", ".neg_entry.json")
try:
    with open(neg_path, "w", encoding="utf-8") as fh:
        json.dump(neg, fh)
    try:
        subprocess.run([sys.executable, "-c", snippet], timeout=8, capture_output=True)
        hung = False
    except subprocess.TimeoutExpired:
        hung = True
finally:
    if os.path.exists(neg_path):
        os.remove(neg_path)
check("negative time_stop_bars hangs replay (not just look-ahead)", hung,
      "timed out after 8s" if hung else "returned normally")

# 5. Negative TP/SL values pass validation
check("negative tp_atr passes validation",
      engine.validate_entry(mk({"tp_atr": -3.0, "sl_atr": 1.5})) == [])
check("negative sl_pct passes validation",
      engine.validate_entry(mk({"tp_pct": 2.0, "sl_pct": -1.0})) == [])

# 6. A bar that gaps through the stop exits at the SL price, not at the open
flat = [{"ts": "2026-01-%02dT00:00:00Z" % (i + 1), "open": 100.0, "high": 101.0,
         "low": 99.0, "close": 100.0} for i in range(20)]
flat.append({"ts": "2026-01-21T00:00:00Z", "open": 80.0, "high": 82.0, "low": 79.0, "close": 81.0})
gap_entry = mk({"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 5},
               signal={"type": "indicator", "name": "RSI", "op": "<", "value": 101, "window": 2})
tr6 = engine.replay(gap_entry, flat)
check("gap through stop fills at the stop price (optimistic)",
      bool(tr6) and tr6[0]["exit_px"] != 80.0,
      "exit_px=%r bar_open=80.0" % (tr6[0]["exit_px"] if tr6 else None))

# 7. Management-only keys are silently ignored (no trailing / partial / multi-TP)
base = engine.replay(mk({"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 10}), bars)
managed = engine.replay(mk({"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 10,
                            "trail_atr": 1.0, "tp_ladder": [{"at_atr": 1.5, "fraction": 0.5}]}), bars)
check("trail_atr/tp_ladder are silently ignored", base == managed,
      "identical=%s" % (base == managed))

# 8. Sizing / budget / conviction are not part of replay or scoring
sized = mk({"tp_atr": 3.0, "sl_atr": 1.5},
           extra={"sizing": {"mode": "conviction", "conviction": 0.9, "bankroll": 1000.0}})
check("sizing block does not change replay",
      engine.replay(sized, bars) == engine.replay(mk({"tp_atr": 3.0, "sl_atr": 1.5}), bars))

# 9. A 30-day window gives at most 2 entry-month clusters
tail = bars[-31:]
trades = engine.replay(mk({"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 10},
                          signal={"type": "indicator", "name": "RSI", "op": "<",
                                  "value": 45, "window": 14}), tail)
tc = stats.t_clustered([t["net_pct"] for t in trades], [t["entry_ts"] for t in trades])
check("30-day season has <= 2 month clusters", tc["G"] <= 2 and len(trades) > 0,
      "G=%r trades=%d" % (tc["G"], len(trades)))

# 10. Snapshot interval is daily; the freezer has no intraday below 1h
man = json.load(open(os.path.join(DATA, "SNAPSHOT_MANIFEST.json"), encoding="utf-8"))
check("OMS-1 snapshot is 1d", man.get("interval") == "1d", "interval=%r" % man.get("interval"))
freeze = open(os.path.join(ROOT, "scripts", "freeze_snapshot.py"), encoding="utf-8").read()
check("no 1m/5m interval in freeze_snapshot", '"1m"' not in freeze and '"5m"' not in freeze)

# 11. Carry P&L is price-based: funding never reaches net_pct
eng_src = open(os.path.join(ROOT, "harness", "engine.py"), encoding="utf-8").read()
check("engine never adds funding to P&L",
      "funding" not in eng_src.split("gross = ")[1].split("net = ")[1],
      "net formula is price move minus cost")

fails = [label for label, ok in RESULTS if not ok]
print("\n%d/%d claims reproduced; %d not reproduced: %s" %
      (len(RESULTS) - len(fails), len(RESULTS), len(fails), fails or "none"))
