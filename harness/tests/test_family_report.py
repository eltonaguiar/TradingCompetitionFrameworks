"""Pin the four defects the batch-3 review found in tools/family_report.py.

1. The ledger's rule_hash must be harness.engine.rule_hash, so a stranger can
   rebuild the exact entry from the ledger cell.
2. N_eff must not fall back to rho=0 when the family has too few configs for a
   panel - that made N_eff exactly the declared N and the gate vacuous.
3. The 2x CI must be the clustered interval, not the iid normal one.
4. The verdict vocabulary must be able to say KILLED, as scoring._verdict does.
"""
import importlib.util
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from harness import engine  # noqa: E402

spec = importlib.util.spec_from_file_location(
    "family_report", os.path.join(ROOT, "tools", "family_report.py"))
fr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fr)

FAMILIES = os.path.join(ROOT, "families")
FAMILY = os.path.join(FAMILIES, "batch3", "oms1-barstrength-cont-m5.json")
SMALL_FAMILY = os.path.join(FAMILIES, "batch3", "oms1-breakout7-long-c3.json")
KILLED_FAMILY = os.path.join(FAMILIES, "batch3", "oms1-funding-carry-long-m5.json")
TWO_TRADE_FAMILY = os.path.join(FAMILIES, "batch5", "oms1-sma-cross-10-50-long-c3.json")
LEDGERS = [os.path.join(ROOT, name) for name in
           ("ledger-2026-12-26-batch2.json", "ledger-2026-12-26-batch3.json",
            "ledger-2026-12-26-batch4.json", "ledger-2026-12-26-batch5.json")]


def _family(path=FAMILY):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _report(path, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["family_report.py", "--family", path, "--no-luck", "--json"])
    return json.loads(_capture(fr.main))


def _capture(fn, *a, **kw):
    import io
    from contextlib import redirect_stdout
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = fn(*a, **kw)
    assert rc == 0, buf.getvalue()
    return buf.getvalue()


def _entry(fam, cfg):
    return fr.build_entry(cfg, fam["family_id"], fam["hypothesis_id"])


# ------------------------------------------------- 1. rule_hash provenance
def test_rule_hash_is_the_engine_hash_not_a_private_one():
    fam = _family()
    hashes = fr.config_hashes(fam)
    assert [h["rule_hash"] for h in hashes] == [
        engine.rule_hash(_entry(fam, c)) for c in fam["configs"]]
    assert all(len(h["rule_hash"]) == 20 for h in hashes)  # engine.rule_hash truncates to 20 hex
    assert all(h["entry_hash"] == engine.entry_hash(_entry(fam, c))
               for h, c in zip(hashes, fam["configs"]))


def test_definition_hash_is_the_ledger_definition_hash():
    fam = _family()
    with open(LEDGERS[1], encoding="utf-8") as fh:
        ledger = json.load(fh)
    led = [f for f in ledger["families"] if f["family_id"] == fam["family_id"]][0]
    assert fr.definition_sha256(fam) == led["definition_sha256"]


@pytest.mark.parametrize("ledger_path", LEDGERS)
def test_committed_ledgers_rebuild_from_their_definitions(ledger_path):
    """Every ledger cell names the entry the harness would replay, by engine hash."""
    with open(ledger_path, encoding="utf-8") as fh:
        ledger = json.load(fh)
    problems = fr.check_ledger(ledger, fr.load_families(FAMILIES))
    assert problems == [], "\n".join(problems[:20])


def test_check_ledger_flags_a_tampered_cell():
    with open(LEDGERS[1], encoding="utf-8") as fh:
        ledger = json.load(fh)
    led = ledger["families"][0]
    led["cells"][0] = dict(led["cells"][0], rule_hash="0" * 20)
    problems = fr.check_ledger(ledger, fr.load_families(FAMILIES))
    assert any("rule_hash" in p for p in problems)


# ------------------------------------------------------------- 2. N_eff
def test_n_eff_without_a_panel_is_conservative_and_has_no_gate():
    reason = "PBO needs >= 5 configs (got 3)"
    got = fr.deflation_inputs(None, reason, 194)
    assert got["rho_bar"] == fr.CONSERVATIVE_RHO == 1.0
    assert got["n_eff"] == 1.0  # not the declared 194
    assert got["n_eff_measured"] is False
    assert "n_eff_gate" not in got  # no N_eff floor since discussion #278
    assert reason in got["rho_source"]


def test_n_eff_with_a_panel_uses_the_measured_correlation():
    matrix = [[1.0, 2.0, 3.0], [1.0, 2.5, 2.5], [0.5, 2.0, 3.0], [1.0, 1.5, 3.5], [1.5, 2.0, 2.5]]
    got = fr.deflation_inputs(matrix, ["a", "b", "c"], 100)
    assert got["n_eff_measured"] is True
    rho = fr.mean_pairwise_corr(matrix)
    assert got["rho_bar"] == rho and 0.0 < rho < 1.0
    assert got["n_eff"] == pytest.approx(100 / (1 + 99 * rho))
    assert "n_eff_gate" not in got  # no N_eff floor since discussion #278


def test_negative_measured_rho_reports_no_n_eff():
    """A measured rho < 0 is outside the A10 calibration: N_eff is None."""
    from harness import stats
    assert stats.effective_trials(100, -0.2) is None
    assert stats.effective_trials(100, -0.2) != stats.effective_trials(100, 0.0)
    # five configs whose period returns are negatively correlated: a real panel, rho < 0
    matrix = [[1.0, -1.0, 1.0], [-1.0, 1.0, -1.0], [1.0, -1.0, 1.0],
              [-1.0, 1.0, -1.0], [1.0, -1.0, -1.0]]
    got = fr.deflation_inputs(matrix, ["a", "b", "c"], 100)
    assert got["rho_bar"] < 0 and got["n_eff_measured"] is True
    assert got["n_eff"] is None
    assert "n_eff_gate" not in got


def test_small_family_report_reports_conservative_n_eff_without_gate(monkeypatch):
    rep = _report(SMALL_FAMILY, monkeypatch)
    assert rep["deflation"]["n_eff_measured"] is False
    assert rep["deflation"]["n_eff"] == 1.0
    assert not any("N_eff" in k for k in rep["gates"])  # no N_eff floor since discussion #278


def test_text_mode_does_not_crash_on_a_two_trade_family():
    """split halves and every DSR figure are None at n=2: the text printer must say so."""
    import io
    from contextlib import redirect_stdout
    argv = sys.argv
    sys.argv = ["family_report.py", "--family", TWO_TRADE_FAMILY, "--no-luck"]
    try:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = fr.main()
    finally:
        sys.argv = argv
    text = buf.getvalue()
    assert rc == 0
    assert "split halves 2x=None" in text


# --------------------------------------------------- 3. clustered 2x CI
def test_ci_widens_by_the_design_effect():
    vals = [1.0, -2.0, 3.0, 0.5, -1.0, 2.0, -3.0, 1.5]
    lo_i, hi_i = fr.ci_mean(vals)
    lo_c, hi_c = fr.ci_mean(vals, 4.0)
    m = sum(vals) / len(vals)
    assert (hi_c - lo_c) == pytest.approx(2.0 * (hi_i - lo_i))  # sqrt(4)
    assert ((lo_c + hi_c) / 2, (lo_i + hi_i) / 2) == pytest.approx((m, m))


def test_design_effect_below_one_never_narrows_the_interval():
    vals = [1.0, -2.0, 3.0, 0.5, -1.0, 2.0, -3.0, 1.5]
    assert fr.ci_mean(vals, 0.25) == fr.ci_mean(vals)


def test_report_ci_is_the_clustered_one(monkeypatch):
    rep = _report(FAMILY, monkeypatch)
    de = rep["pooled"]["design_effect_used"]
    assert de > 1.0
    iid = rep["pooled"]["ci95_2x_iid_bps"]
    cl = rep["pooled"]["ci95_2x_bps"]
    assert (cl[1] - cl[0]) == pytest.approx((iid[1] - iid[0]) * de ** 0.5)
    assert cl != iid


# --------------------------------------------------------- 4. KILLED
def test_killed_verdict_vocabulary():
    gates = {"a": False}
    assert fr.verdict_for(109, -258.7, -105.3, gates) == "KILLED"
    assert fr.verdict_for(29, -258.7, -105.3, gates) == "NOT PROVEN"  # below MIN_RESOLVED
    assert fr.verdict_for(109, -258.7, 5.0, gates) == "NOT PROVEN"   # CI touches zero
    assert fr.verdict_for(109, 20.0, -5.0, gates) == "NOT PROVEN"    # positive mean
    assert fr.verdict_for(109, 20.0, 30.0, {"a": True}) == "T2"
    assert fr.verdict_for(109, 20.0, 30.0, {"a": None}) == "NOT PROVEN"  # not satisfiable


def test_killed_family_is_reported_as_killed(monkeypatch):
    rep = _report(KILLED_FAMILY, monkeypatch)
    assert rep["pooled"]["n"] >= 30
    assert rep["pooled"]["mean_2x_bps"] < 0
    assert rep["pooled"]["ci95_2x_bps"][1] < 0
    assert rep["verdict"] == "KILLED"


# ------------------------------------------- ledgers and doc stay consistent
def test_committed_ledgers_are_up_to_date():
    """The ledgers must equal a rebuild from the definitions (tools/family_ledger.py)."""
    spec_l = importlib.util.spec_from_file_location(
        "family_ledger", os.path.join(ROOT, "tools", "family_ledger.py"))
    fl = importlib.util.module_from_spec(spec_l)
    spec_l.loader.exec_module(fl)
    from harness import scoring
    seasons = {s for _, s in fl.LEDGERS.values()}
    bars = {season: scoring.load_scored_bars(os.path.join(ROOT, "data"), season)
            for season in seasons}
    stale = []
    for name in fl.LEDGERS:
        path = os.path.join(ROOT, name)
        with open(path, encoding="utf-8", newline="") as fh:
            current = fh.read()
        text = json.dumps(fl.build_ledger(path, bars), indent=2, ensure_ascii=False) + "\n"
        # Committed ledgers are LF in git but CRLF on Windows; compare content only.
        if current.replace("\r\n", "\n") != text:
            stale.append(name)
    assert stale == [], "stale: %s - run python tools/family_ledger.py" % stale


def test_doc_negative_results_agree_with_ledger_verdicts():
    """Every family the doc lists as killed (or not) carries that verdict in its ledger."""
    ledgers = []
    for path in LEDGERS:
        with open(path, encoding="utf-8") as fh:
            ledgers += json.load(fh)["families"]
    rec = {f["family_id"]: f for f in ledgers}
    doc = open(os.path.join(ROOT, "research", "2026-12-26-family-level-attempt.md"),
               encoding="utf-8").read()
    registry = doc.split("## Negative results")[1].split("## Tool changes")[0]
    listed = [line for line in registry.splitlines()
              if line.startswith("| ") and ("KILLED" in line or "barstrength-cont" in line)]
    assert len(listed) == 8  # seven KILLED rows across the four batches, plus the not-killed one
    # explicit mapping: doc row label -> family_id
    pairs = {"relvol-spike-fade": "oms1-relvol-spike-fade-m5",
             "failed-breakdown-low": "oms1-failed-breakdown-low-m5",
             "funding-extreme-squeeze": "oms1-funding-extreme-squeeze-m5",
             "funding-carry-long": "oms1-funding-carry-long-m5",
             "breakout20-short": "oms1-breakout20-short-m5",
             "breakout14-short": "oms1-breakout14-short-m5",
             "relvol-spike3-fade": "oms1-relvol-spike3-fade-m5",
             "barstrength-cont": "oms1-barstrength-cont-m5"}
    for label, fid in pairs.items():
        row = [line for line in listed if line.split("|")[1].strip().startswith(label)][0]
        ci = rec[fid]["pooled"]["ci95_2x_bps"]
        assert ("[%.0f, %+.0f]" % (ci[0], ci[1])) in row, (label, row)
        if fid == "oms1-barstrength-cont-m5":
            assert ci[1] > 0 and rec[fid]["verdict"] == "NOT PROVEN"
        else:
            assert ci[1] < 0 and rec[fid]["verdict"] == "KILLED", (label, rec[fid]["verdict"])
