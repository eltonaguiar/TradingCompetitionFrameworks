"""Tests for the digest prompt's pure helpers: ranking, de-duplication, text shaping.

No season data and no replay here: the digest's replay is the engine and scoring
call the dashboard already publishes, so these tests pin the digest's own
decisions instead - which rule wins a slot, what is counted, what is cut, and
what is printed when an entry says nothing.
"""
from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import digest_prompt as dp  # noqa: E402


def row(symbol="SOLUSDT", side="SHORT", signal_type="breakout", time_stop=12,
        agent_id="a/one", hypothesis_id=None, mean=10.0, n=10, tp=3.0, path=None,
        verdict="INSUFFICIENT_N"):
    # One hypothesis per symbol by default: the de-dupe tests that need a shared
    # or a split hypothesis pass it in explicitly.
    hypothesis_id = hypothesis_id or "h-%s" % symbol
    return {
        "class": "CRYPTO", "symbol": symbol, "side": side,
        "signal": {"type": signal_type, "lookback": 20},
        "exit": {"tp_atr": tp, "sl_atr": 2.0, "time_stop_bars": time_stop},
        "n": n, "mean": mean, "expectancy_bps": round(mean * 100.0, 2),
        "WR": 0.5, "PF_1x": 1.5, "verdict": verdict,
        "agent_id": agent_id, "hypothesis_id": hypothesis_id,
        "justification": {"why": "w", "payer": "p"},
        "kill_criterion": None,
        "path": path or "entries/OMS-1/x/%s-%s-%s.json" % (agent_id.replace("/", "__"),
                                                          hypothesis_id, symbol),
        "entry": {"agent_id": agent_id, "entry_id": path or symbol,
                  "asset_class": "CRYPTO", "symbol": symbol,
                  "signal": {"type": signal_type, "lookback": 20},
                  "exit_rule": {"tp_atr": tp, "sl_atr": 2.0, "time_stop_bars": time_stop}},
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
    """The 3-trade row that used to top the digest loses to a long record by default."""
    short = row(mean=13.08, n=3, symbol="BTCUSDT")
    long_ = row(mean=4.0, n=200, symbol="ETHUSDT")
    assert sorted([short, long_], key=dp.rank_key("shrunk"))[0] is long_
    assert sorted([short, long_], key=dp.rank_key("mean"))[0] is short


def test_idea_key_ignores_take_profit_but_not_time_stop():
    assert dp.idea_key(row(tp=3.0)) == dp.idea_key(row(tp=4.0))
    assert dp.idea_key(row(time_stop=12)) != dp.idea_key(row(time_stop=20))
    assert dp.idea_key(row(side="LONG")) != dp.idea_key(row(side="SHORT"))
    assert dp.idea_key(row(signal_type="cross")) != dp.idea_key(row(signal_type="breakout"))
    assert dp.idea_key(row(symbol="PEPEUSDT")) != dp.idea_key(row(symbol="SOLUSDT"))
    assert dp.idea_key({"symbol": "X", "side": "LONG"})[2:] == (None, None)
    assert dp.idea_key({"symbol": "X", "side": "LONG", "signal": "junk",
                        "exit": ["junk"]})[2:] == (None, None)


def test_origin_key_is_agent_and_hypothesis():
    assert dp.origin_key(row(hypothesis_id="h1")) == ("a/one", "h1")
    assert dp.origin_key(row(hypothesis_id="h1", agent_id="b/two")) != \
        dp.origin_key(row(hypothesis_id="h1"))
    assert dp.origin_key({}) == (None, None)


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
            row(symbol="SOLUSDT", tp=4.0, mean=8.0),
            dict(row(symbol="PEPEUSDT", mean=7.0), **{
                "class": "MEMECOIN",
                "exit": {"tp_atr": 5.0, "sl_atr": 2.0, "time_stop_bars": 20}})]
    picked, eligible, unique = dp.classify(rows, top=3, rank="shrunk", dedupe=True)
    assert eligible == 3
    assert unique == 2
    assert [len(v) for v in picked.values()] == [1, 1]
    assert list(picked) == ["CRYPTO", "MEMECOIN"]
    _, eligible_off, unique_off = dp.classify(rows, top=3, rank="shrunk", dedupe=False)
    assert eligible_off == 3 and unique_off == 3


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
    assert dp.field({"why": "   "}, "why") == ""
    assert dp.field({"why": []}, "why") == dp.NOT_DECLARED


def _section(picked, rank="shrunk", dedupe=True, proof_n=30, top=3, markdown=True,
             eligible=7, unique=5, min_n=3):
    return "\n".join(dp.section(picked, eligible, unique, top, rank, dedupe,
                                proof_n, min_n, markdown))


def test_section_prints_the_counts_it_was_handed():
    """ELIGIBLE and SHOWN are computed from the rows, never typed into the text."""
    r = row(n=3, mean=12.2)
    text = _section({"CRYPTO": [r]}, eligible=148, unique=94)
    assert ("ELIGIBLE: 148 rules replayed, 94 unique ideas after de-duplication, "
            "showing top 3 per class.") in text
    assert "SHOWN: 1 rule: 1 LEAD (under 30 trades) and 0 PROOF (30 or more)." in text
    assert "mean * n/(n+20)" in text
    # the labels follow the rows, not the constants
    assert _section({"CRYPTO": [row(n=30)]}).count("PROOF") >= 2
    assert "[PROOF: n=30, 30+ trades]" in _section({"CRYPTO": [row(n=30)]})
    assert "[LEAD: n=29, under 30 trades]" in _section({"CRYPTO": [row(n=29)]})


def test_section_says_plainly_when_no_rule_reaches_proof():
    leads_only = _section({"CRYPTO": [row(n=3), row(n=9)]})
    assert "Every rule shown is a LEAD" in leads_only
    with_proof = _section({"CRYPTO": [row(n=3), row(n=40)]})
    assert "Every rule shown is a LEAD" not in with_proof
    assert "SHOWN: 2 rules: 1 LEAD (under 30 trades) and 1 PROOF (30 or more)." in with_proof


def test_section_labels_dedupe_state_and_honours_proof_n():
    r = row(n=10)
    on = _section({"CRYPTO": [r]})
    off = _section({"CRYPTO": [r]}, dedupe=False)
    assert "One slot per idea" in on and "--no-dedupe" not in on
    assert "De-duplication is OFF (--no-dedupe)" in off and "One slot per idea" not in off
    assert "ELIGIBLE: 7 rules replayed, de-duplication off, showing top 3 per class." in off
    assert "unique ideas" not in off
    assert "[PROOF: n=10, 10+ trades]" in _section({"CRYPTO": [r]}, proof_n=10)


def test_section_names_an_empty_class_and_switches_the_class_header():
    text = _section({"CRYPTO": [], "MEMECOIN": [row(symbol="PEPEUSDT")]}, min_n=5)
    assert "### CRYPTO" in text
    assert "no rule with at least 5 trades qualified in this snapshot." in text
    plain = _section({"CRYPTO": [row()]}, markdown=False)
    assert "\nCRYPTO:" in plain and "###" not in plain


def test_rule_block_prints_the_logic_the_numbers_and_the_provenance():
    r = row(n=3, mean=12.2)
    r["justification"] = {"why": "range broke", "payer": "dip buyers",
                          "entry_trigger": "close below low"}
    r["kill_criterion"] = "retire at zero forward trades"
    lines = dp.rule_block(1, r, proof_n=30)
    text = "\n".join(lines)
    assert lines[0].startswith("1. SOLUSDT SHORT ")
    assert "[LEAD: n=3, under 30 trades]" in text
    assert "numbers: n=3, mean +12.20% = +1220.00 bps, WR 50.0%, PF(1x) 1.50, " \
           "verdict INSUFFICIENT_N" in text
    for expected in ("why: range broke", "payer: dip buyers",
                     "entry trigger: close below low", "kill criterion: retire at zero",
                     "regime: not declared", "exit logic: not declared",
                     "invalidation: not declared"):
        assert expected in text
    assert "entry: entries/OMS-1/x/a__one-h-SOLUSDT-SOLUSDT.json | agent a/one | " \
           "hypothesis h-SOLUSDT" in text
    assert '{"lookback": 20, "type": "breakout"} + {"sl_atr": 2.0, ' \
           '"time_stop_bars": 12, "tp_atr": 3.0}' in text


def test_rule_block_prints_undefined_numbers_as_na():
    """A rule with no losing trade has no PF: it prints n/a rather than a made-up ratio."""
    r = row(n=3, mean=5.0)
    r["WR"] = None
    r["PF_1x"] = None
    r["hypothesis_id"] = None
    r["kill_criterion"] = None
    text = "\n".join(dp.rule_block(2, r, proof_n=30))
    assert "WR n/a, PF(1x) n/a" in text
    assert "kill criterion: not declared" in text
    assert "hypothesis not declared" in text


def test_section_is_deterministic():
    picked = {"CRYPTO": [row(mean=5.0), row(symbol="ETHUSDT", mean=4.0)]}
    assert _section(picked) == _section(picked)
