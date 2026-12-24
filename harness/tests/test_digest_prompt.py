"""Tests for the digest prompt's pure helpers: ranking, de-duplication, text shaping.

No season data and no replay here - the digest's replay is the same engine and
scoring call the dashboard already publishes, so these tests pin the digest's
own decisions instead: which rule wins a slot, what is cut, and what is printed
when an entry says nothing.
"""
from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import digest_prompt as dp  # noqa: E402


def row(symbol="SOLUSDT", side="SHORT", signal_type="breakout", time_stop=12,
        agent_id="a/one", hypothesis_id=None, mean=10.0, n=10, tp=3.0, path=None):
    # One hypothesis per symbol by default: the de-dupe tests that need a shared
    # or split hypothesis pass it in explicitly.
    hypothesis_id = hypothesis_id or "h-%s" % symbol
    return {
        "class": "CRYPTO", "symbol": symbol, "side": side,
        "signal": {"type": signal_type, "lookback": 20},
        "exit": {"tp_atr": tp, "sl_atr": 2.0, "time_stop_bars": time_stop},
        "n": n, "mean": mean, "stats": dp.trade_stats([mean] * n),
        "agent_id": agent_id, "hypothesis_id": hypothesis_id,
        "justification": {"why": "w", "payer": "p"},
        "kill_criterion": None,
        "path": path or "entries/OMS-1/x/%s-%s-%s.json" % (agent_id.replace("/", "__"),
                                                          hypothesis_id, symbol),
    }


def test_shrink_score_pulls_small_samples_toward_zero():
    # same mean, more trades: the longer record scores higher
    assert dp.shrink_score(10.0, 300) > dp.shrink_score(10.0, 3)
    # K phantom trades at zero, so the score sits below the raw mean
    assert dp.shrink_score(10.0, 20) == 5.0
    assert dp.shrink_score(-10.0, 20) == -5.0
    # a long losing record sinks further, so it cannot outrank a short one
    assert dp.shrink_score(-10.0, 300) < dp.shrink_score(-10.0, 3)


def test_rank_key_orders_by_shrunk_score_and_by_mean_when_asked():
    short = row(mean=13.0, n=3, symbol="BTCUSDT")
    long_ = row(mean=4.0, n=200, symbol="ETHUSDT")
    assert sorted([short, long_], key=dp.rank_key("shrunk"))[0] is long_
    assert sorted([short, long_], key=dp.rank_key("mean"))[0] is short


def test_idea_key_ignores_take_profit_but_not_time_stop():
    a = row(tp=3.0)
    b = row(tp=4.0)
    assert dp.idea_key(a) == dp.idea_key(b)
    assert dp.idea_key(row(time_stop=12)) != dp.idea_key(row(time_stop=20))
    assert dp.idea_key(row(side="LONG")) != dp.idea_key(row(side="SHORT"))
    assert dp.idea_key(row(signal_type="cross")) != dp.idea_key(row(signal_type="breakout"))
    assert dp.idea_key({"symbol": "X", "side": "LONG"})[2:] == (None, None)


def test_select_drops_a_parameter_twin_and_counts_the_ideas_left():
    twin_tp3 = row(tp=3.0, mean=12.2)
    twin_tp4 = row(tp=4.0, mean=9.4)
    other = row(symbol="BTCUSDT", mean=1.0)
    twin_tp4["hypothesis_id"] = twin_tp3["hypothesis_id"] = "h-twin"
    chosen, available = dp.select([twin_tp4, twin_tp3, other], top=3)
    assert [r["symbol"] for r in chosen] == ["SOLUSDT", "BTCUSDT"]
    assert chosen[0] is twin_tp3
    assert available == 2
    off, available_off = dp.select([twin_tp4, twin_tp3, other], top=3, dedupe=False)
    assert len(off) == 3 and available_off == 3


def test_select_keeps_a_different_time_stop():
    # distinct hypotheses, so only the idea key can drop one of them
    chosen, _ = dp.select([row(time_stop=12, mean=9.0, hypothesis_id="h-a"),
                           row(time_stop=20, mean=8.0, hypothesis_id="h-b")], top=3)
    assert [r["exit"]["time_stop_bars"] for r in chosen] == [12, 20]


def test_select_gives_one_slot_per_hypothesis():
    same_pair_a = row(symbol="SOLUSDT", hypothesis_id="h1", mean=9.0)
    same_pair_b = row(symbol="ETHUSDT", hypothesis_id="h1", mean=8.0)
    other_pair = row(symbol="BTCUSDT", hypothesis_id="h2", mean=1.0)
    chosen, available = dp.select([same_pair_a, same_pair_b, other_pair], top=3)
    assert [r["symbol"] for r in chosen] == ["SOLUSDT", "BTCUSDT"]
    assert available == 2
    # a different agent with the same hypothesis id is a different family
    chosen2, _ = dp.select([row(symbol="SOLUSDT", agent_id="a/one"),
                            row(symbol="ETHUSDT", agent_id="b/two")], top=2)
    assert len(chosen2) == 2


def test_select_respects_top_and_is_stable():
    rows = [row(symbol="AAAUSDT", mean=1.0, path="p3"),
            row(symbol="BBBUSDT", mean=5.0, path="p1"),
            row(symbol="CCCUSDT", mean=3.0, path="p2")]
    chosen, available = dp.select(rows, top=2)
    assert [r["symbol"] for r in chosen] == ["BBBUSDT", "CCCUSDT"]
    assert available == 3
    # equal scores keep a stable order regardless of input order
    a, b = row(symbol="AAAUSDT", mean=5.0), row(symbol="BBBUSDT", mean=5.0)
    assert [r["symbol"] for r in dp.select([b, a], top=2)[0]] == ["AAAUSDT", "BBBUSDT"]


def test_classify_counts_eligible_and_unique_per_class():
    rows = [row(symbol="SOLUSDT", tp=3.0, mean=9.0),
            row(symbol="SOLUSDT", tp=4.0, mean=8.0, hypothesis_id="h-SOLUSDT"),
            dict(row(symbol="PEPEUSDT", mean=7.0), **{
                "class": "MEMECOIN",
                "exit": {"tp_atr": 5.0, "sl_atr": 2.0, "time_stop_bars": 20}})]
    picked, eligible, unique = dp.classify(rows, top=3, rank="shrunk", dedupe=True)
    assert eligible == 3
    assert unique == 2
    assert [len(v) for v in picked.values()] == [1, 1]
    assert list(picked) == ["CRYPTO", "MEMECOIN"]


def test_truncate_keeps_short_text_and_marks_the_cut():
    assert dp.truncate("short reason") == "short reason"
    assert dp.truncate("two\nlines\t spaced") == "two lines spaced"
    exact = "x" * dp.TRUNCATE_AT
    assert dp.truncate(exact) == exact
    cut = dp.truncate("y" * (dp.TRUNCATE_AT + 50))
    assert len(cut) == dp.TRUNCATE_AT and cut.endswith("...")


def test_field_never_invents_text():
    just = {"why": "because", "payer": "", "regime": None}
    assert dp.field(just, "why") == "because"
    assert dp.field(just, "payer") == dp.NOT_DECLARED
    assert dp.field(just, "regime") == dp.NOT_DECLARED
    assert dp.field(just, "exit_logic") == dp.NOT_DECLARED
    assert dp.field(None, "why") == dp.NOT_DECLARED
    assert dp.field("not a dict", "why") == dp.NOT_DECLARED


def test_trade_stats_matches_the_published_definitions():
    s = dp.trade_stats([2.0, -1.0, 4.0, -1.0])
    assert s["n"] == 4
    assert s["mean"] == 1.0
    assert s["WR"] == 0.5
    assert s["PF_1x"] == 3.0            # 6.0 gross win / 2.0 gross loss
    assert s["expectancy_bps"] == 100.0  # mean net % -> bps
    no_loss = dp.trade_stats([1.0, 2.0])
    assert no_loss["PF_1x"] is None      # undefined, not infinity
    assert no_loss["WR"] == 1.0


def _render(picked, markdown=True, proof_n=30, top=3):
    return dp.render(picked, eligible=7, unique=5, top=top, rank="shrunk",
                     proof_n=proof_n, markdown=markdown)


def test_render_shows_the_logic_and_the_counts_line():
    r = row(n=3, mean=12.2)
    r["verdict"] = "INSUFFICIENT_N"
    r["justification"] = {"why": "range broke", "payer": "dip buyers",
                          "entry_trigger": "close below low"}
    lines = _render({"CRYPTO": [r]})
    text = "\n".join(lines)
    assert "ELIGIBLE: 7 rules replayed, 5 unique ideas after de-duplication, " \
           "showing top 3 per class." in text
    assert "[LEAD: n=3, under 30 trades]" in text
    assert "mean * n/(n+20)" in text
    assert "why: range broke" in text
    assert "payer: dip buyers" in text
    assert "kill criterion: not declared" in text
    assert "regime: not declared" in text
    assert "verdict INSUFFICIENT_N" in text
    assert "entries/OMS-1/x/a__one-h-SOLUSDT-SOLUSDT.json | agent a/one | " \
           "hypothesis h-SOLUSDT" in text
    assert 'json: {"lookback": 20, "type": "breakout"} + ' \
           '{"sl_atr": 2.0, "time_stop_bars": 12, "tp_atr": 3.0}' in text


def test_render_labels_proof_at_the_threshold_and_switches_class_header():
    r = row(n=30, mean=1.0)
    r["verdict"] = "UNDER-POWERED"
    assert "[PROOF: n=30, 30+ trades]" in "\n".join(_render({"CRYPTO": [r]}))
    r["n"] = 29
    r["stats"] = dp.trade_stats([1.0] * 29)
    assert "[LEAD: n=29, under 30 trades]" in "\n".join(_render({"CRYPTO": [r]}))
    text_out = "\n".join(_render({"CRYPTO": [r]}, markdown=False))
    assert "\nCRYPTO:" in text_out and "###" not in text_out


def test_signal_summary_takes_side_from_the_entry_not_the_signal():
    short = row(side="SHORT")
    long_ = row(side="LONG")
    assert "20-bar low breakout" in dp.signal_summary(short)
    assert "20-bar high breakout" in dp.signal_summary(long_)
    # an explicit side inside the signal block is left alone
    assert "20-bar high breakout" in dp.signal_summary(dict(short, signal={
        "type": "breakout", "lookback": 20, "side": "LONG"}))
    assert dp.signal_summary({"symbol": "X", "side": "LONG", "signal": None}) == "null"


def test_render_is_deterministic():
    r = row(mean=5.0)
    r["verdict"] = "INSUFFICIENT_N"
    assert _render({"CRYPTO": [r]}) == _render({"CRYPTO": [r]})
