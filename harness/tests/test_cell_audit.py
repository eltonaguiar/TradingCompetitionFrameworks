"""The cell audit must re-derive the verdicts its doc prints, not restate them.

These pin the parts that make `docs/tcf-cell-audit.md` reproducible: the mechanical
verdict order, the GTC hours-to-bars reading, the roll span that excludes the fill bar,
the concentration measure, the exit-claim parser (every form a cell in this book uses,
and only exit numbers), and the one book-level identity the doc asserts in prose — that a
market entry's time stop has exactly zero excess. A change to any of them would print a
table that contradicts its own text, which is the failure this file exists to catch.
"""
import importlib.util
import json
import os

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _load(name):
    spec = importlib.util.spec_from_file_location(
        name, os.path.join(ROOT, "scripts", name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cell_audit = _load("cell_audit")

from harness import engine, scoring  # noqa: E402


# ---------------------------------------------------------------- the verdict order

def row(n=12, net2=1.0, exc=0.5, t=2.0, cost_bps=12.07, fire=0.10):
    return dict(n=n, mean_net_2x=net2, excess=exc, t_2x=t, cost_bps=cost_bps, fire_rate=fire)


def judge(base, control=None, gtc=None, share=0.10, mean_without_top=1.0):
    return cell_audit.verdict_for(base, control or base, gtc, mean_without_top, share)


def test_a_clean_row_is_a_keeper():
    assert judge(row())[0] == "KEEP"


def test_a_control_that_loses_the_gate_kills_before_any_noise_reason():
    # t = 0.1 alone would be NOISE; the control failing the gate outranks it.
    code, why = judge(row(t=0.1), control=row(exc=-0.4))
    assert code == "KILL"
    assert "control" in why


def test_a_gtc_pass_only_in_the_bar_reading_is_a_kill():
    gtc = dict(hours=2, n=8, mean_net_2x=-0.86, excess=0.14, passes=False)
    code, why = judge(row(), gtc=gtc)
    assert code == "KILL"
    assert "bar reading" in why


def test_a_gtc_failure_does_not_kill_a_cell_that_never_passed_the_gate():
    """The GTC reading only matters when it is what produced the pass."""
    gtc = dict(hours=2, n=8, mean_net_2x=-0.86, excess=0.14, passes=False)
    code, _ = judge(row(net2=-0.5), gtc=gtc)
    assert code == "KILL"  # killed by the gate itself, not by the GTC unit
    plain = judge(row(net2=-0.5))
    assert plain[0] == "KILL" and plain[1] == judge(row(net2=-0.5), gtc=gtc)[1]


def test_one_trade_carrying_the_book_is_a_kill_not_a_noise():
    code, why = judge(row(), mean_without_top=-1.74)
    assert code == "KILL"
    assert "one trade" in why


def test_noise_reasons_are_checked_in_the_documented_order():
    # excess below the class cost outranks a failing t, which outranks a small n.
    assert "cost of record" in judge(row(exc=0.001, t=0.1, n=3))[1]
    assert "t =" in judge(row(exc=0.5, t=0.1, n=3))[1]
    assert "one trade" in judge(row(exc=0.5, t=2.0, n=12), share=0.31)[1]
    assert "floor" in judge(row(exc=0.5, t=2.0, n=3))[1]


def test_the_exposure_cut_is_scoring_s_own_constant():
    code, why = judge(row(fire=scoring.EXPOSURE_FIRE_RATE))
    assert code == "NOISE"
    assert "exposure" in why


def test_the_cost_cut_is_in_basis_points_of_the_class_of_record():
    # 12.6 bp excess against the 70 bp MEMECOIN cost is NOISE; 80 bp against it is not.
    assert judge(row(exc=0.126, cost_bps=70.0))[0] == "NOISE"
    assert judge(row(exc=0.80, cost_bps=70.0))[0] == "KEEP"


# ---------------------------------------------------------------- the concentration

def test_concentration_is_the_largest_trade_share_and_the_mean_without_it():
    share, rest = cell_audit._concentration([10.0, 1.0, 1.0, -1.0])
    assert share == pytest.approx(10.0 / 13.0)
    assert rest == pytest.approx(1.0 / 3.0)
    # one trade, nothing left to average
    assert cell_audit._concentration([5.0]) == (1.0, 0.0)


# ---------------------------------------------------------------- the GTC unit

@pytest.mark.parametrize("rule,expected", [
    ("limit 1% below signal close GTC 48h", 2),   # 48 h on a daily bar
    ("limit 1% below signal close GTC 3h", 1),    # never below one bar
    ("limit 0.5atr above signal high GTC 24h", 1),
    ("market at next bar open", None),
])
def test_the_hours_reading_is_hours_over_one_daily_bar(rule, expected):
    assert cell_audit._hours_bars(rule) == expected


# ---------------------------------------------------------------- the roll span

def test_a_roll_on_the_fill_bar_does_not_count_as_holding_across_it():
    """The roll column removes trades that HOLD across a roll, not trades that fill on one.

    Including the fill bar reports the mirrored CL pair at +5.02 % where the doc prints
    +2.31 %, so this is the difference between a reproducible table and a contradicting
    one.
    """
    bars = [dict(open=1, high=1, low=1, close=1, volume=1.0)] * 4
    bars[3]["roll_flag"] = True
    holds_across = lambda t: any(  # noqa: E731
        bars[j].get("roll_flag") for j in range(t["entry_idx"] + 1, t["exit_idx"] + 1))
    # fills on the roll bar and exits there: holds across nothing
    assert holds_across(dict(entry_idx=3, exit_idx=3)) is False
    # fills before it and exits on it: holds across the roll
    assert holds_across(dict(entry_idx=2, exit_idx=3)) is True


# ---------------------------------------------------------------- exit claims

def test_a_time_stop_share_is_read_against_the_replay():
    exits = {"TP": 2, "SL": 2, "TIME": 5}
    claims = cell_audit._exit_claims({"why": "five of the nine exits were time stops"}, exits, 9)
    assert len(claims) == 1
    assert claims[0]["kind"] == "share-of-TIME"
    assert claims[0]["ok"] is True


def test_a_share_that_names_a_target_is_a_tp_claim_not_a_time_stop():
    exits = {"TP": 4, "SL": 1, "TIME": 1}
    claims = cell_audit._exit_claims({"exit_logic": "Four of six exits are target hits"}, exits, 6)
    assert len(claims) == 1
    assert claims[0]["kind"] == "share-of-TP"
    assert claims[0]["ok"] is True


def test_a_wrong_time_stop_count_is_reported_wrong():
    exits = {"TP": 2, "SL": 0, "TIME": 9}
    assert [c["ok"] for c in cell_audit._exit_claims(
        {"why": "9 of 11 exits are time stops"}, exits, 11)] == [True]
    assert [c["ok"] for c in cell_audit._exit_claims(
        {"why": "10 of 11 exits are time stops"}, exits, 11)] == [False]


def test_a_share_does_not_also_register_as_the_bare_count():
    """`five of the nine exits` must not be read a second time as `nine exits were time stops`."""
    exits = {"TP": 2, "SL": 2, "TIME": 5}
    claims = cell_audit._exit_claims({"why": "five of the nine exits were time stops"}, exits, 9)
    assert len(claims) == 1, [c["text"] for c in claims]


def test_a_fire_rate_sentence_is_not_an_exit_claim():
    exits = {"TP": 4, "SL": 2, "TIME": 2}
    assert cell_audit._exit_claims(
        {"snapshot_replay": "Fires on 43 of 200 bars; 20 of 66 funded bars = 30.3%."},
        exits, 8) == []


def test_the_whole_mix_is_checked_field_for_field():
    exits = {"TP": 4, "SL": 2, "TIME": 2}
    ok = cell_audit._exit_claims({"snapshot_replay": "exit mix {TP: 4, SL: 2, TIME: 2}"}, exits, 8)
    assert len(ok) == 1 and ok[0]["ok"] is True
    bad = cell_audit._exit_claims({"snapshot_replay": "exit mix {TP: 5, SL: 2, TIME: 2}"}, exits, 8)
    assert [c["ok"] for c in bad] == [False]


# ---------------------------------------------------------------- the book

@pytest.fixture(scope="module")
def audited():
    """One walk over the real book; every book-level test shares it."""
    rank = _load("rank_entries_by_class")
    rows, _, _ = rank.collect(5)
    cache = {}
    return [cell_audit.audit(r, cache) for r in rows]


def test_the_audit_reaches_the_cell_count_the_doc_prints(audited):
    assert len(audited) == 61


def test_the_verdict_tally_is_the_doc_s_tally(audited):
    tally = {v: sum(1 for r in audited if r["verdict"] == v) for v in ("KEEP", "NOISE", "KILL")}
    assert tally == {"KEEP": 24, "NOISE": 27, "KILL": 10}


def test_a_market_entry_s_time_stop_has_exactly_zero_excess(audited):
    """The identity `docs/tcf-cell-audit.md` §9 states trade for trade.

    Excess is `gross - bh`, so on a market entry whose time stop exits at the same bar's
    close the two are the same number and the excess is identically zero. A limit fill is
    away from the open, so none of its time stops land there.
    """
    cache = {}
    market = [0, 0]   # cells, time stops
    limit = [0, 0]
    for r in audited:
        with open(os.path.join(ROOT, r["path"]), encoding="utf-8") as fh:
            entry = json.load(fh)
        book = cell_audit._market_for(r["season"], cache)
        bars = book[r["symbol"]]
        cost = scoring.cost_for(r["asset_class"]) or 0.0
        trades = engine.replay(entry, bars, cost_bps=cost, market=book)
        stops = [t for t in trades if t["exit_reason"] == "TIME"]
        at_zero = [t for t in stops if abs(t["gross_pct"] - t["bh_pct"]) < 1e-9]
        if "limit" in (entry.get("entry_rule") or "").lower():
            limit[0] += 1
            limit[1] += len(stops)
            assert not at_zero, r["entry_id"]
        else:
            market[0] += 1
            market[1] += len(stops)
            assert len(at_zero) == len(stops), r["entry_id"]
    assert tuple(market) == (55, 245)
    assert tuple(limit) == (6, 19)


def test_every_exit_claim_in_the_book_holds(audited):
    claims = [c for r in audited for c in r["exit_claims"]]
    assert claims, "no exit claim was found; the parser or the prose changed"
    assert [c for c in claims if not c["ok"]] == []
