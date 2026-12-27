"""Tests for the T2 gates: family PBO floor, power/MDE pre-registration, economic
significance. Run: python -m pytest harness/tests -q

Every test here pins a rule that was absent before: a 3-4 config family had no
PBO at all, a pre_registration.power block was never read, and _verdict promoted
on DSR/PBO/split-half alone with no economic floor. The companion record is
discussion #278 ("T2 gate: what can a 30-day season actually prove?").
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from harness import engine, power, scoring, stats  # noqa: E402

# 16 periods so CSCV can cut S=16 blocks; 32 + 32 is a half-season split when
# n_per is 64, and here the exact halves are what make the overfit case exact.
_HALF = 32


def _anti_persistent_family(m):
    """m variants where the IS-best is always the OOS-worst: PBO is exactly 1."""
    rows = []
    for k in range(m):
        # variant k is best in its own block of the first half and worst after
        rows.append([float(k)] * _HALF + [float(m - k)] * _HALF)
    return rows


# ------------------------------------------------------------------ (a) PBO floor
def test_pbo_is_defined_for_a_two_to_four_variant_family():
    """CSCV's rank is defined from two variants up; 3-4 must not be None."""
    for m in (2, 3, 4):
        v = stats.pbo_cscv(_anti_persistent_family(m))
        assert v is not None, m
        assert v["S"] == 16 and v["combos"] == 12870
        assert v["pbo"] == 1.0, (m, v["pbo"])


def test_pbo_still_needs_two_variants_and_enough_periods():
    assert stats.pbo_cscv([[1.0, 2.0, 3.0]]) is None          # one variant, no rank
    assert stats.pbo_cscv([]) is None
    assert stats.pbo_cscv([[1.0] * 6, [2.0] * 6]) is None      # 8 periods is the floor
    assert stats.PBO_MIN_VARIANTS == 2


def test_score_agent_reports_pbo_for_a_three_variant_family():
    from test_harness import _bars, _entry
    bars = {"BTC-USD": _bars()}
    variants = [_entry(entry_id="e-%d" % i,
                       exit_rule={"tp_atr": 1.0 + i, "sl_atr": 1.5, "time_stop_bars": 5})
                for i in range(3)]
    row = scoring.score_agent("a/b", variants, bars, lambda s: 0)
    assert row["n"] >= scoring.MIN_RESOLVED
    assert row["PBO"] is not None and 0.0 <= row["PBO"] <= 1.0
    assert row["PBO_variants"] == 3


def test_pbo_is_scored_per_hypothesis_family_not_the_agent_book():
    """Unrelated hypothesis ids are never pooled into one PBO family (#278)."""
    from test_harness import _bars, _entry
    bars = {"BTC-USD": _bars()}
    entries = [_entry(entry_id="e-%d" % i, hypothesis_id="fam-a",
                      exit_rule={"tp_atr": 1.0 + i, "sl_atr": 1.5, "time_stop_bars": 5})
               for i in range(3)]
    entries.append(_entry(entry_id="e-lone", hypothesis_id="fam-b"))
    row = scoring.score_agent("a/b", entries, bars, lambda s: 0)
    fams = {f["hypothesis_id"]: f for f in row["PBO_families"]}
    assert set(fams) == {"fam-a", "fam-b"}
    assert fams["fam-a"]["variants"] == 3 and fams["fam-a"]["pbo"] is not None
    assert fams["fam-b"]["variants"] == 1 and fams["fam-b"]["pbo"] is None
    # below 5 variants only a zero PBO passes the coarse grid
    assert fams["fam-a"]["pass"] == (fams["fam-a"]["pbo"] == 0.0)
    assert fams["fam-b"]["pass"] is False
    # the row shows the measured family; the lone family still blocks T2
    assert row["PBO"] == fams["fam-a"]["pbo"] and row["PBO_variants"] == 3
    blockers = scoring.t2_blockers(row)
    assert any("PBO unavailable for 1 of 2 hypothesis families" in x for x in blockers)


def test_pbo_family_pools_symbols_on_one_time_axis():
    """A family spans symbols: both entries sit on the 8-block shared clock."""
    from test_harness import _entry
    assert scoring.PBO_BLOCKS == 8
    bars = {"AAA": [{"ts": "2026-01-%02d" % (i + 1)} for i in range(8)],
            "BBB": [{"ts": "2026-01-%02d" % (i + 9)} for i in range(8)]}
    entries = [_entry(entry_id="a1", hypothesis_id="h", symbol="AAA"),
               _entry(entry_id="b1", hypothesis_id="h", symbol="BBB")]
    trades = [{"entry_id": "a1", "exit_ts": "2026-01-01", "net_pct": 1.0},
              {"entry_id": "b1", "exit_ts": "2026-01-16", "net_pct": 2.0}]
    fams = scoring._pbo_families(entries, trades, bars)
    assert len(fams) == 1
    assert fams[0]["hypothesis_id"] == "h" and fams[0]["variants"] == 2
    assert fams[0]["pbo"] is not None and 0.0 <= fams[0]["pbo"] <= 1.0
    # different hypothesis ids on the same symbols are two unmeasured families
    apart = [dict(entries[0], hypothesis_id="h1"), dict(entries[1], hypothesis_id="h2")]
    fams = scoring._pbo_families(apart, trades, bars)
    assert [f["hypothesis_id"] for f in fams] == ["h1", "h2"]
    assert all(f["pbo"] is None and f["variants"] == 1 for f in fams)


def test_strategy_rows_carry_their_hypothesis_family_pbo():
    """An entry of a 3-variant family is judged on its family, not on itself alone.

    Per-strategy rows used to pass [e] to the family PBO, so every one of the
    book's rows said "PBO unavailable for 1 of 1 hypothesis families" even when
    the entry belonged to a measured multi-variant family.
    """
    from test_harness import _bars, _entry
    bars = {"BTC-USD": _bars()}
    variants = [_entry(entry_id="e-%d" % i, hypothesis_id="fam-a",
                       exit_rule={"tp_atr": 1.0 + i, "sl_atr": 1.5, "time_stop_bars": 5})
                for i in range(3)]
    lone = _entry(entry_id="e-lone", hypothesis_id="fam-b")
    pairs = [("p-%d" % i, e) for i, e in enumerate(variants + [lone])]
    trades = scoring.replay_agent([e for _, e in pairs], bars, lambda e: 0)
    rows = scoring.strategy_rows("a/b", pairs, trades, bars)
    fam_rows = [r for r in rows if r["hypothesis_id"] == "fam-a"]
    assert len(fam_rows) == 3
    for r in fam_rows:
        assert r["PBO_variants"] == 3, r["entry_id"]
        assert r["PBO"] is not None, r["entry_id"]
        assert [(f["hypothesis_id"], f["variants"]) for f in r["PBO_families"]] == [("fam-a", 3)]
        assert not any("1 of 1 hypothesis families" in b for b in r["t2_blockers"])
    lone_row = next(r for r in rows if r["entry_id"] == "e-lone")
    assert lone_row["PBO_variants"] == 1 and lone_row["PBO"] is None
    assert any("PBO unavailable for 1 of 1 hypothesis families" in b
               for b in lone_row["t2_blockers"])


def test_strategy_row_power_depends_on_every_family_member():
    """One variant with a power block does not make its siblings pre-registered."""
    from test_harness import _bars, _entry
    bars = {"BTC-USD": _bars()}

    def _rows(blocks):
        variants = [_entry(entry_id="e-%d" % i, hypothesis_id="fam-a",
                           exit_rule={"tp_atr": 1.0 + i, "sl_atr": 1.5, "time_stop_bars": 5},
                           pre_registration={"power": _power_block()} if blocks[i] else None)
                    for i in range(3)]
        pairs = [("p-%d" % i, e) for i, e in enumerate(variants)]
        trades = scoring.replay_agent([e for _, e in pairs], bars, lambda e: 45)
        return scoring.strategy_rows("a/b", pairs, trades, bars)

    all_three = _rows([True, True, True])
    assert all(r["power_declared"] is True for r in all_three)
    assert all(r["power_mde_bps"] == _power_block()["mde_bps"] for r in all_three)
    two_of_three = _rows([True, True, False])
    assert all(r["power_declared"] is False for r in two_of_three)
    assert all(any("pre_registration.power" in b for b in r["t2_blockers"])
               for r in two_of_three)


def test_class_rows_carry_the_book_family_pbo_and_power():
    """A family that spans two asset classes is one family on every class row.

    Per-class rows used to run the family PBO and power check on their own
    class's entries only, so the memecoin leg of a CRYPTO+MEMECOIN family read
    "PBO unavailable for 1 of 1 hypothesis families" while the agent row showed
    the measured 3-variant family.
    """
    from test_harness import _bars, _entry
    bars = {"BTC-USD": _bars(n=400), "DOGE-USD": _bars(n=400)}
    fam = [_entry(entry_id="e-%d" % i, symbol="BTC-USD", asset_class="CRYPTO",
                  hypothesis_id="fam-a",
                  exit_rule={"tp_atr": 1.0 + i, "sl_atr": 1.5, "time_stop_bars": 5})
           for i in range(2)]
    fam.append(_entry(entry_id="e-doge", symbol="DOGE-USD", asset_class="MEMECOIN",
                      hypothesis_id="fam-a",
                      exit_rule={"tp_atr": 1.0, "sl_atr": 1.5, "time_stop_bars": 5}))
    other = _entry(entry_id="e-other", symbol="BTC-USD", asset_class="CRYPTO",
                   hypothesis_id="fam-b")
    with_power = [dict(e, pre_registration={"power": _power_block()}) for e in fam]
    partial = with_power + [other]
    trades = scoring.replay_agent(partial, bars, lambda e: 0)
    rows = scoring._class_rows("a/b", partial, trades, bars, 0, 0.02)
    for cls in ("CRYPTO", "MEMECOIN"):
        r = rows[cls]
        assert r["n"] >= scoring.MIN_RESOLVED, cls
        assert r["PBO_variants"] == 3, cls
        assert r["PBO"] is not None, cls
        fam_a = next(f for f in r["PBO_families"] if f["hypothesis_id"] == "fam-a")
        assert fam_a["variants"] == 3, cls
        assert not any("unavailable for 1 of 1" in b for b in r["t2_blockers"]), cls
        # e-other has no power block, so the book has not pre-registered
        assert r["power_declared"] is False, cls
    full = with_power + [dict(other, pre_registration={"power": _power_block()})]
    rows = scoring._class_rows("a/b", full, scoring.replay_agent(full, bars, lambda e: 0),
                               bars, 0, 0.02)
    assert rows["CRYPTO"]["power_declared"] is True
    assert rows["MEMECOIN"]["power_declared"] is True
    assert rows["MEMECOIN"]["power_mde_bps"] == _power_block()["mde_bps"]


def test_row_below_the_n_floor_names_the_real_pbo_reason():
    """A row with n < 30 never ran the family block: do not say "0 variants"."""
    row = {"n": 5, "PBO": None, "PBO_variants": None,
           "PF_2x": None, "CI95": None, "CI95_2x": None, "t_source": None,
           "DSR": None, "split_half": None, "luck_percentile": None,
           "excess_bps": None, "power_declared": False, "t_clustered": None}
    blockers = scoring.t2_blockers(row)
    assert any("PBO not computed below 30 resolved picks (n=5)" in b for b in blockers), blockers
    assert not any("PBO unavailable (0 variants)" in b for b in blockers), blockers


# --------------------------------------------------------------------- (b) power
def test_mde_ci_and_required_n_are_one_statement():
    """MDE = (z_{1-a/2}+z_power)*sd/sqrt(n); CI95 = z_{1-a/2}*sd/sqrt(n)."""
    n, sd = 100, 1000.0
    mde = power.mde_bps(n, sd)
    ci = power.ci95_half_bps(n, sd)
    assert round(mde, 6) == round(280.158522, 6), mde
    assert round(ci, 6) == round(195.996398, 6), ci
    # n cancels between the two, so the declared CI95 implies the declared MDE
    assert abs(power.ci95_from_mde(mde) - ci) < 1e-9
    # the n that reaches a target MDE inverts the same formula
    assert power.min_observations(mde, sd) == n
    # a 10% power increase must cost observations, never save them
    assert power.min_observations(100.0, sd, power=0.9) > power.min_observations(100.0, sd, power=0.8)
    assert power.mde_bps(0, sd) is None and power.mde_bps(n, 0) is None


def _power_block(**over):
    block = {
        "mde_bps": 280.159,
        "power": 0.8,
        "alpha": 0.05,
        "expected_effective_n": 100,
        "expected_ci95_bps": 195.996,
        "expected_cost_bps_1x": 9.97,
        "expected_cost_bps_2x": 19.94,
        "symbols": ["BTCUSDT"],
        "regimes": ["trend"],
    }
    block.update(over)
    return block


def test_a_complete_consistent_power_block_validates():
    assert power.errors(_power_block()) == []
    from test_harness import _entry
    e = _entry(pre_registration={"power": _power_block()})
    assert engine.errors(e) == []


def test_an_inconsistent_or_incomplete_power_block_is_an_intake_error():
    from test_harness import _entry
    # CI95 100 bp at the declared MDE 280 bp is a different design, not a rounding
    bad = _power_block(expected_ci95_bps=100.0)
    assert any("disagrees" in x for x in power.errors(bad)), power.errors(bad)
    assert any("disagrees" in x for x in engine.validate_entry(
        _entry(pre_registration={"power": bad})))
    # every field is required: an n target alone is the old pre-registration
    for field in power.REQUIRED_FIELDS:
        block = _power_block()
        del block[field]
        assert any(field in x for x in power.errors(block)), field
    # and an unknown field is refused rather than ignored
    assert any("unknown" in x for x in power.errors(_power_block(expected_n=100)))
    # 2x stress cost below 1x is not a stress
    assert any("below" in x for x in power.errors(
        _power_block(expected_cost_bps_2x=5.0)))


def test_family_power_is_the_weakest_member_and_names_the_rest():
    fam = [{"entry_id": "a", "pre_registration": {"power": _power_block()}},
           {"entry_id": "b", "pre_registration": {"power": _power_block(
               expected_effective_n=40, mde_bps=400.0, expected_ci95_bps=279.84)}},
           {"entry_id": "c"}]
    fp = power.family_power(fam)
    assert fp["declared"] is False and fp["missing"] == ["c"]
    assert fp["n_eff"] == 40 and fp["mde_bps"] == 400.0


# ---------------------------------------------------------- (b)+(c) the verdict
def _t2_row(**over):
    """A row that clears every T2 gate, so a test can fail exactly one of them."""
    row = {
        "n": 100, "N_eff_trials": 50, "t_clustered": 3.0, "n_clusters": 40,
        "PF_2x": 1.2, "CI95": [1.0, 5.0], "CI95_2x": [0.5, 4.5],
        "expectancy_bps": 5.0, "expectancy_bps_2x": 300.0,
        "DSR": 0.96, "PBO": 0.01, "PBO_variants": 5,
        "split_half": [1.0, 2.0], "luck_percentile": 0.97,
        "t_source": "independent",
        "n_eff_observations": 10.0,
        "excess_bps": 5.0, "top_trade_share_of_net": 0.1,
        "power_declared": True, "power_mde_bps": 280.0, "power_n_eff": 30,
    }
    row.update(over)
    return row


def test_the_reference_row_is_proven():
    assert scoring._verdict(_t2_row(), 100) == "PROVEN_T2"


def test_a_small_family_needs_a_zero_pbo_to_prove():
    """Below 5 variants the logit grid is coarse: only PBO 0 is evidence."""
    row = _t2_row(PBO_variants=4, PBO=0.01)
    assert scoring._verdict(row, 100) == "NOT_PROVEN"
    assert any("PBO" in b for b in row["t2_blockers"])
    assert scoring._verdict(_t2_row(PBO_variants=4, PBO=0.0), 100) == "PROVEN_T2"
    assert scoring._verdict(_t2_row(PBO_variants=5, PBO=0.01), 100) == "PROVEN_T2"


def test_t2_requires_a_power_block():
    row = _t2_row(power_declared=False, power_mde_bps=None, power_n_eff=None)
    assert scoring._verdict(row, 100) == "NOT_PROVEN"
    assert any("power" in b for b in row["t2_blockers"])


def test_delivered_edge_below_the_declared_mde_is_under_powered():
    assert scoring._verdict(_t2_row(expectancy_bps_2x=300.0), 100) == "PROVEN_T2"
    row = _t2_row(expectancy_bps_2x=50.0, power_mde_bps=280.0)
    assert scoring._verdict(row, 100) == "UNDER-POWERED"
    assert "MDE" in row["power_shortfall"]


def test_fewer_clusters_than_preregistered_is_under_powered():
    row = _t2_row(n_clusters=3, power_n_eff=10)
    assert scoring._verdict(row, 100) == "UNDER-POWERED"
    assert "clusters" in row["power_shortfall"]
    # a family that declared no power is not UNDER-POWERED for it
    assert scoring._verdict(_t2_row(n_clusters=3, power_n_eff=None,
                                    power_declared=False, power_mde_bps=None), 100) != "UNDER-POWERED"


def test_t2_requires_economic_excess_over_matched_hold():
    row = _t2_row(excess_bps=0.5)
    assert scoring._verdict(row, 100) == "NOT_PROVEN"
    assert any("excess" in b for b in row["t2_blockers"])
    assert scoring._verdict(_t2_row(excess_bps=2.0), 100) == "PROVEN_T2"
    assert scoring._verdict(_t2_row(excess_bps=None), 100) == "NOT_PROVEN"


def test_one_trade_deciding_net_is_a_capacity_block():
    row = _t2_row(top_trade_share_of_net=0.7)
    assert scoring._verdict(row, 100) == "NOT_PROVEN"
    assert any("one trade" in b for b in row["t2_blockers"])


# ------------------------------------------------- (c) luck, t_source, 2x CI
# luck_percentile is the share of simulated zero-skill runs the row's DSR beats
# (SCORING_AND_LUCK.md), so HIGH is good and LOW fails: the pre-#281 reading had
# it inverted and let an unmeasured (None) percentile pass.
@pytest.mark.parametrize("luck", [None, 0.5, 0.0, 0.94])
def test_luck_at_or_below_the_ceiling_is_a_blocker(luck):
    row = _t2_row(luck_percentile=luck)
    assert scoring._verdict(row, 100) == "NOT_PROVEN"
    assert any("luck" in b for b in row["t2_blockers"])


def test_luck_above_the_ceiling_is_not_a_blocker():
    assert scoring.LUCK_BAR == 0.95
    row = _t2_row(luck_percentile=0.99)
    assert scoring._verdict(row, 100) == "PROVEN_T2"
    assert not any("luck" in b for b in row["t2_blockers"])
    # the bar is inclusive: beating exactly the 95th percentile passes
    assert scoring._verdict(_t2_row(luck_percentile=0.95), 100) == "PROVEN_T2"


def test_a_dsr_taken_from_the_trade_count_is_a_blocker():
    row = _t2_row(t_source="trade_count")
    assert scoring._verdict(row, 100) == "NOT_PROVEN"
    assert any("T source" in b for b in row["t2_blockers"])


def test_the_2x_cost_range_is_the_one_that_gates():
    """A positive 1x range does not stand in for the 2x stress."""
    row = _t2_row(CI95=[1.0, 5.0], CI95_2x=[-0.5, 4.5])
    assert scoring._verdict(row, 100) == "NOT_PROVEN"
    assert any("2x CI95" in b for b in row["t2_blockers"])
    row = _t2_row(CI95_2x=None)
    assert scoring._verdict(row, 100) == "NOT_PROVEN"
    assert any("2x CI95" in b for b in row["t2_blockers"])


@pytest.mark.parametrize("over", [
    {"luck_percentile": None}, {"luck_percentile": 0.5},
    {"luck_percentile": 0.99}, {"luck_percentile": 0.95},
    {"t_source": "trade_count"}, {"t_source": "independent"},
    {"t_source": None},
    {"CI95_2x": None}, {"CI95_2x": [0.0, 4.5]}, {"CI95_2x": [0.5, 4.5]},
])
def test_blockers_are_empty_exactly_when_the_verdict_is_proven(over):
    """_verdict's docstring claims PROVEN_T2 exactly when t2_blockers is []."""
    row = _t2_row(**over)
    blockers = scoring.t2_blockers(row)
    verdict = scoring._verdict(dict(row), 100)
    assert (blockers == []) == (verdict == "PROVEN_T2"), (over, blockers, verdict)


def test_capacity_note_states_what_was_measured():
    assert "CAPACITY CAPPED" in scoring.capacity_note(40, 0.62)
    assert "62%" in scoring.capacity_note(40, 0.62)
    assert "below" in scoring.capacity_note(3, 0.9)
    assert "undefined" in scoring.capacity_note(40, None)
    assert "largest trade is 10%" in scoring.capacity_note(40, 0.10)
