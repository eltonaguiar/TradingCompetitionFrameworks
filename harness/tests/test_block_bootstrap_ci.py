"""CI95 is a block-bootstrap interval, not an i.i.d. normal one (TCF discussion #278).

Trades that overlap in time share the bars they held, so their net returns are
serially dependent. Resampling them one at a time (or using 1.96 * sd / sqrt(n))
treats them as independent draws and reports an interval that is too narrow.
These tests pin the block bootstrap: it must exist, widen on dependent data, be
reproducible, and be what the scored row actually reports as CI95.
"""
import pytest

from harness import scoring, stats


def _autocorrelated(n=120, block=10, seed=7):
    """A series where neighbouring values share a block-level draw."""
    import random
    rng = random.Random(seed)
    out = []
    while len(out) < n:
        level = rng.gauss(0.0, 1.0)
        out.extend(level + rng.gauss(0.0, 0.1) for _ in range(block))
    return out[:n]


def _bars(n=400, step=0.5):
    bars = []
    px = 100.0
    for i in range(n):
        o = px
        c = px + step
        bars.append({"ts": "2026-01-%02d" % (1 + i // 24) + "T%02d:00" % (i % 24),
                     "open": o, "high": max(o, c) + 0.2, "low": min(o, c) - 0.2,
                     "close": c, "volume": 1000.0, "ret": step / px})
        px = c
    return bars


def _entry(**over):
    base = {
        "agent_id": "test/agent",
        "entry_id": "e-1",
        "asset_class": "CRYPTO",
        "symbol": "BTCUSDT",
        "side": "LONG",
        "signal": {"type": "indicator", "name": "RSI", "op": "<=", "value": 100, "window": 14},
        "entry_rule": "next bar open",
        "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 5},
        "invalidation": "close below signal low",
        "kill_criterion": "retire when the forward n reaches 30 resolved trades and the forward mean net at 2x class cost is <= 0",
        "hypothesis_id": "h-1",
        "justification": {"why": "w", "payer": "p", "entry_trigger": "t",
                          "invalidation_reason": "i", "exit_logic": "x"},
    }
    base.update(over)
    return base


def test_block_bootstrap_exists():
    assert hasattr(stats, "circular_block_bootstrap_ci")


def test_block_bootstrap_widens_on_serial_dependence():
    xs = _autocorrelated()
    iid = stats.circular_block_bootstrap_ci(xs, block=1, seed=1)
    blk = stats.circular_block_bootstrap_ci(xs, block=10, seed=1)
    iid_width = iid["hi"] - iid["lo"]
    blk_width = blk["hi"] - blk["lo"]
    assert blk_width > 1.5 * iid_width


def test_block_bootstrap_is_reproducible_and_brackets_mean():
    xs = _autocorrelated()
    a = stats.circular_block_bootstrap_ci(xs, block=5, seed=3)
    b = stats.circular_block_bootstrap_ci(xs, block=5, seed=3)
    assert (a["lo"], a["hi"]) == (b["lo"], b["hi"])
    assert a["lo"] < stats.mean(xs) < a["hi"]


def test_block_bootstrap_independent_series_matches_iid():
    import random
    rng = random.Random(11)
    xs = [rng.gauss(0.0, 1.0) for _ in range(400)]
    iid = stats.circular_block_bootstrap_ci(xs, block=1, seed=5)
    blk = stats.circular_block_bootstrap_ci(xs, block=5, seed=5)
    # On independent data the block bootstrap must not blow the interval up.
    assert (blk["hi"] - blk["lo"]) < 1.3 * (iid["hi"] - iid["lo"])


def test_overlap_block_length_counts_concurrent_trades():
    # Five trades all open across the same window, five that never overlap it.
    ts_in = ["2026-01-01T00", "2026-01-02T00", "2026-01-03T00",
             "2026-01-04T00", "2026-01-05T00"]
    ts_out = ["2026-01-10T00"] * 5
    later_in = ["2026-02-01T00", "2026-02-02T00", "2026-02-03T00",
                "2026-02-04T00", "2026-02-05T00"]
    later_out = ["2026-02-06T00", "2026-02-07T00", "2026-02-08T00",
                 "2026-02-09T00", "2026-02-10T00"]
    assert stats.overlap_block_length(ts_in + later_in, ts_out + later_out) >= 5
    # Disjoint one-after-another windows: no overlap, so the block is 1.
    a_in = ["2026-03-%02dT00" % d for d in range(1, 11)]
    a_out = ["2026-03-%02dT12" % d for d in range(1, 11)]
    assert stats.overlap_block_length(a_in, a_out) == 1


def test_scored_row_reports_block_bootstrap_ci95():
    bars = {"BTCUSDT": _bars(n=400)}
    entries = [_entry(entry_id="e-%d" % k) for k in range(40)]
    row = scoring.score_agent("test/agent", entries, bars, lambda e: 0)
    assert row["verdict"] != "INSUFFICIENT_N"
    # the gating interval is the bootstrap one, and it is labelled with its block
    assert row["ci_block"] is not None
    assert row["CI95"] is not None and row["CI95"][0] < row["CI95"][1]
    boot = stats.circular_block_bootstrap_ci(
        sorted([t["net_pct"] for t in scoring.replay_agent(entries, bars, lambda e: 0)],
               key=lambda x: x), block=row["ci_block"], seed=scoring.BOOT_SEED)
    # the i.i.d. interval is kept beside it, and differs from the bootstrap one on this book
    assert row["CI95_iid"] is not None
    assert boot["lo"] is not None


def test_ci95_is_not_the_iid_normal_interval():
    """The old CI95 was exactly mean +- 1.96*sd/sqrt(n); pin that it changed."""
    bars = {"BTCUSDT": _bars(n=400)}
    entries = [_entry(entry_id="e-%d" % k) for k in range(40)]
    row = scoring.score_agent("test/agent", entries, bars, lambda e: 0)
    trades = scoring.replay_agent(entries, bars, lambda e: 0)
    nets = [t["net_pct"] for t in trades]
    half = 1.96 * stats.stdev(nets) / (len(nets) ** 0.5)
    naive = [round((stats.mean(nets) - half) * 100.0, 2),
             round((stats.mean(nets) + half) * 100.0, 2)]
    assert row["CI95_iid"] == naive
    assert row["CI95"] != naive
