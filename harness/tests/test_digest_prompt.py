"""The digest prompt: ranking, dedupe, coverage and vocabulary.

A digest is the only thing an AI without repo access gets, so three properties are
contracts, not preferences:

  - a rule with 3 trades cannot outrank a rule with 40 on the same list,
  - a listed class states how many rules replay there and which mechanism families
    they use, even when none reaches the proof gate,
  - every vocabulary line is read from the engine, so a name the engine accepts is
    never described as rejected and a signal type is never left out.

The fixtures here are self-contained: their own temp site, bars and entries.
"""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import os
import re
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from harness import engine, indicators, scoring  # noqa: E402


# ------------------------------------------------------------------ helpers


def _load(name):
    """Load scripts/<name>.py by path: the scripts dir is not a package."""
    spec = importlib.util.spec_from_file_location(name[:-3], os.path.join(ROOT, "scripts", name))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh)


def _record(season, name, classes, universe, bars):
    return {"season": season, "name": name, "status": "OPEN",
            "opened": "2026-12-22T00:00:00Z", "closes": "2027-01-21T00:00:00Z",
            "classes": list(classes), "universe": list(universe),
            "registration_issue_title": "REGISTER %s: <agent_id>" % season,
            "entry_path": "entries/%s/<agent_id>/<entry_id>.json" % season,
            "terms": "seasons/%s/README.md" % season,
            "bars": bars, "funding": "synthetic bars carry no funding"}


def _bars(n=200):
    """Rising daily bars in the engine format, no funding (the shape engine.replay wants)."""
    day = dt.date(2025, 1, 1)
    out, px = [], 100.0
    for i in range(n):
        close = px + 0.5
        out.append({"ts": (day + dt.timedelta(days=i)).isoformat() + "T00:00:00Z",
                    "open": px, "high": close + 0.2, "low": px - 0.2, "close": close,
                    "volume": 1000.0, "ret": 0.5 / px, "funding_8h_bps": None})
        px = close
    return out


def _entry(symbol, agent, entry_id, hypothesis):
    return {
        "agent_id": agent, "entry_id": entry_id,
        "asset_class": engine.SYMBOL_CLASS[symbol], "symbol": symbol, "side": "LONG",
        "signal": {"type": "indicator", "name": "RSI", "op": "<=", "value": 100, "window": 14},
        "entry_rule": "next bar open",
        "exit_rule": {"tp_atr": 3.0, "sl_atr": 1.5, "time_stop_bars": 5},
        "invalidation": "close below signal low",
        "kill_criterion": "retire when the forward n reaches 30 and the forward mean is <= 0",
        "hypothesis_id": hypothesis,
        "justification": {"why": "the payer is late", "payer": "a forced seller",
                          "entry_trigger": "t", "invalidation_reason": "i", "exit_logic": "x"},
    }


SITE = {
    "ALPHA-1": _record("ALPHA-1", "Alpha League (synthetic)", ["CRYPTO", "MEMECOIN"],
                       ["BTCUSDT", "DOGEUSDT"], "daily only, on one shared calendar"),
    "BETA-1": _record("BETA-1", "Beta League (synthetic)", ["BOND"], ["TLT"],
                      "daily only, one bar per session"),
}


def _write_site(root):
    _write_json(os.path.join(root, "competitions.json"),
                {"active_competitions": [SITE["ALPHA-1"], SITE["BETA-1"]]})
    for season, spec in SITE.items():
        season_dir = os.path.join(root, "data", "season-" + season)
        _write_json(os.path.join(season_dir, "SNAPSHOT_MANIFEST.json"),
                    {"universe": spec["universe"], "interval": "1d"})
        for symbol in spec["universe"]:
            _write_json(os.path.join(season_dir, symbol + ".json"), _bars())
        agent = "test/agent-" + season
        _write_json(os.path.join(root, "entries", season, agent.replace("/", "__"), "e-1.json"),
                    _entry(spec["universe"][0], agent, "e-1", "h-1"))


def _row(symbol, mechanism, n, mean, agent="test/agent", hypothesis=None, side="LONG",
         entry_id=None, fire=0.2, cls=None):
    """One replay row in the shape digest_prompt.collect produces."""
    return {
        "class": cls or engine.SYMBOL_CLASS[symbol], "symbol": symbol, "side": side,
        "signal": {"type": mechanism.split()[0], "name": mechanism.split()[-1]},
        "exit": {"tp_atr": 2.0, "sl_atr": 1.0, "time_stop_bars": 10},
        "entry_rule": "next bar open", "n": n, "mean": mean,
        "score": mean * n / (n + 20.0), "fire": fire, "mechanism": mechanism,
        "type": mechanism.split()[0], "agent": agent,
        "entry_id": entry_id or "%s-%d" % (symbol.lower(), n), "hypothesis": hypothesis,
        "why": "why", "payer": "payer", "kill": "kill when flat",
    }


@pytest.fixture
def site(tmp_path, monkeypatch):
    root = str(tmp_path)
    _write_site(root)
    monkeypatch.chdir(root)
    return root


@pytest.fixture
def prompt_mod(site, monkeypatch):
    mod = _load("digest_prompt.py")
    monkeypatch.setattr(mod, "ROOT", site)
    monkeypatch.setitem(sys.modules, "digest_prompt", mod)
    return mod


@pytest.fixture
def digests_mod(prompt_mod):
    return _load("build_digests.py")


def _render(mod, monkeypatch, rows, competition=SITE["ALPHA-1"], interval="1d", **kwargs):
    """Render one competition from ``rows`` without touching a season's entry tree."""
    bars = {s: [{}] * 200 for s in competition["universe"]}
    # collect now reports dropped-file counts as its third value; a clean fixture
    # passes (0, 0) so no DROPPED line appears in these renders.
    monkeypatch.setattr(mod, "collect", lambda comp: (rows, bars, (0, 0)))
    monkeypatch.setattr(mod, "load_snapshot",
                        lambda comp: {"universe": list(competition["universe"]),
                                      "interval": interval})
    kwargs.setdefault("stamp", False)
    return mod.render(competition, kwargs.pop("top", 5), kwargs.pop("min_n", 3), **kwargs)


# ------------------------------------------------------- ranking and dedupe


def test_shrunk_ranking_puts_the_long_sample_first_and_raw_mean_does_not(prompt_mod):
    """A 3-trade fluke must not outrank a long rule, and must not be called PROOF."""
    # One class, because the listing is grouped per class and per tier before it is
    # ranked, so only a cap inside a tier shows which rule the ordering preferred.
    fluke = _row("BTCUSDT", "indicator RSI", 3, 1.0)          # score +0.13
    solid = _row("ETHUSDT", "indicator RSI", 25, 0.5)         # score +0.28
    assert [r["entry_id"] for r in prompt_mod.select_rows([fluke, solid], top=1, min_n=3)] == [solid["entry_id"]]
    assert [r["entry_id"] for r in prompt_mod.select_rows([fluke, solid], top=1, min_n=3, rank="mean")] == [fluke["entry_id"]]
    # n is what separates advice from evidence: 30 resolved trades, not the score
    tiers = {r["n"]: r["tier"] for r in prompt_mod.select_rows(
        [fluke, _row("ETHUSDT", "breakout", 30, 0.1)], top=5, min_n=3)}
    assert tiers == {3: "LEAD", 30: "PROOF"}


def test_a_parameter_twin_is_dropped_and_a_different_mechanism_survives(prompt_mod):
    """Two thresholds of one signal on one symbol are one rule; another family is not."""
    best = _row("BTCUSDT", "indicator RSI", 40, 0.5, entry_id="best")
    twin = _row("BTCUSDT", "indicator RSI", 20, 0.5, entry_id="twin")
    other = _row("BTCUSDT", "breakout", 25, 0.4, entry_id="other")
    picked = prompt_mod.select_rows([best, twin, other], top=5, min_n=3)
    assert [r["entry_id"] for r in picked] == ["best", "other"]


def test_one_hypothesis_takes_one_slot(prompt_mod):
    """A hypothesis filed twice on two symbols is still one idea."""
    a = _row("BTCUSDT", "indicator RSI", 40, 0.5, hypothesis="h-1", entry_id="a")
    b = _row("ETHUSDT", "indicator RSI", 40, 0.4, hypothesis="h-1", entry_id="b")
    c = _row("ETHUSDT", "breakout", 30, 0.3, entry_id="c")
    assert [r["entry_id"] for r in prompt_mod.select_rows([a, b, c], top=5, min_n=3)] == ["a", "c"]


def test_every_class_gets_its_own_slots(prompt_mod):
    """``top`` is per class: one busy class must not empty the other sections."""
    rows = [_row("BTCUSDT", "indicator RSI", 40 + i, 1.0) for i in range(4)]
    rows += [_row("DOGEUSDT", "indicator RSI", 5, 0.5, side="SHORT")]
    picked = prompt_mod.select_rows(rows, top=1, min_n=3)
    assert {r["class"] for r in picked} == {"CRYPTO", "MEMECOIN"}


# ------------------------------------------------------- coverage and bars


def test_a_class_without_a_proof_rule_reports_its_count_and_its_leads(prompt_mod, monkeypatch):
    """The old digest printed "no rule qualified" for a class holding 22 replaying rules."""
    rows = [_row("BTCUSDT", "indicator RSI", 11, 1.0),
            _row("BTCUSDT", "breakout", 6, 0.5, side="SHORT")]
    text = _render(prompt_mod, monkeypatch, rows)
    assert "CRYPTO: 2 entries (2 distinct rules) replay here (any n>=1); 0 reach PROOF (n>=30) and 2 more reach LEAD (n>=3)." in text
    assert "[LEAD] BTCUSDT LONG" in text and "[LEAD] BTCUSDT SHORT" in text
    assert "no rule with at least" not in text
    # the mechanism inventory is what makes "differ from every rule above" actionable
    assert "mechanisms already replayed in this class: breakout x1, indicator RSI x1" in text


def test_coverage_at_the_proof_gate_names_the_rules_below_it(prompt_mod, monkeypatch):
    """``--min-n 30`` emptied six of seven XM-1 classes while each held 10-22 rules.

    With no LEAD band the sentence used to end "and 0 more reach LEAD (n>=30)", which
    reads as a claim about the class, not about the cut.
    """
    rows = [_row("BTCUSDT", "indicator RSI", 11, 1.0),
            _row("BTCUSDT", "breakout", 6, 0.5, side="SHORT")]
    text = _render(prompt_mod, monkeypatch, rows, min_n=30)
    assert ("CRYPTO: 2 entries (2 distinct rules) replay here (any n>=1); 0 reach PROOF (n>=30); "
            "2 more replay at n>=3, below the gate and not listed here.") in text
    assert "reach LEAD (n>=30)" not in text
    assert "[LEAD] BTCUSDT" not in text


def test_funding_line_names_the_symbols_that_carry_a_print(prompt_mod):
    """competitions.json prose is not the authority: the bars say which carry can fire."""
    carried = {"BTCUSDT": [{"funding_8h_bps": 0.4}], "TLT": [{"funding_8h_bps": None}]}
    assert prompt_mod.funding_line(carried) == (
        "FUNDING: funding prints on BTCUSDT; carry never fires on TLT.")
    assert prompt_mod.funding_line({"TLT": [{"funding_8h_bps": None}]}) == (
        "FUNDING: no symbol of this snapshot carries a funding print, so carry never fires.")
    assert prompt_mod.funding_line({"BTCUSDT": [{"funding_8h_bps": 0.0}]}) == (
        "FUNDING: every symbol of this snapshot carries a funding print.")


def test_the_task_asks_for_a_power_block_the_gate_requires(prompt_mod, monkeypatch):
    """A digest is the only spec an author sees: it must ask for pre_registration.power (#278)."""
    from harness import power
    rows = [_row("BTCUSDT", "indicator RSI", 40, 0.5)]
    text = _render(prompt_mod, monkeypatch, rows)
    assert "pre_registration.power" in text
    for f in power.REQUIRED_FIELDS:
        assert f in text, f
    ratio = power.z_for() / power.NORM.inv_cdf(1.0 - power.DEFAULT_ALPHA / 2.0)
    assert "mde_bps = %.4f x expected_ci95_bps" % ratio in text
    # the example the prompt describes is a valid block: the arithmetic clears the gate
    example = {"mde_bps": round(200 * ratio, 1), "power": power.DEFAULT_POWER,
               "alpha": power.DEFAULT_ALPHA, "expected_effective_n": 2,
               "expected_ci95_bps": 200.0, "expected_cost_bps_1x": 9.97,
               "expected_cost_bps_2x": 19.94, "symbols": ["BTCUSDT"], "regimes": ["trend"]}
    assert power.errors(example) == []


def test_the_task_asks_for_one_hypothesis_family_of_variants(prompt_mod, monkeypatch):
    """T2 judges PBO per (agent_id, hypothesis_id) family: a one-entry family fails."""
    from harness import scoring, stats
    rows = [_row("BTCUSDT", "indicator RSI", 40, 0.5)]
    text = _render(prompt_mod, monkeypatch, rows)
    assert "T2 is also judged per (agent_id, hypothesis_id) family" in text
    assert "at least %d entries, %d or more for the solid PBO" % (
        stats.PBO_MIN_VARIANTS, scoring.PBO_SOLID_VARIANTS) in text
    assert "A family of one entry has no PBO" in text
    assert "SAME hypothesis_id" in text


def test_a_shared_kill_criterion_is_quoted_once_and_rows_show_only_what_they_add(prompt_mod, monkeypatch):
    """The boilerplate kill text repeated verbatim is 500 characters of no new information."""
    shared = "retire if the rule resolves zero forward trades in the season window"
    rows = [_row("BTCUSDT", "indicator RSI", 20, 1.0, entry_id="a"),
            _row("BTCUSDT", "breakout", 18, 0.5, entry_id="b"),
            _row("ETHUSDT", "cross SMA", 16, 0.3, entry_id="c")]
    for row in rows:
        row["kill"] = shared
    # one rule repeats the boilerplate and then diverges; the other two are the boilerplate
    rows[0]["kill"] = shared + "; kill if n = 0 on the snapshot"
    text = _render(prompt_mod, monkeypatch, rows)
    assert "kill criterion on 2 of the 3 listed rules that quote one: %s" % shared in text
    assert "kill: in addition, kill if n = 0 on the snapshot." in text
    assert "in addition, Kill" not in text
    # the rows that add nothing print no kill line at all
    assert text.count("kill: in addition") == 1


def test_a_loss_is_labelled_and_an_exposure_rule_says_so(prompt_mod, monkeypatch):
    """A negative mean under a "best rules" heading is the defect that prompted this file."""
    rows = [_row("BTCUSDT", "indicator ATR", 36, -0.15, fire=0.93)]
    text = _render(prompt_mod, monkeypatch, rows)
    assert "mean=-0.15% LOSS" in text
    assert "fires on 93% of bars = EXPOSURE, not a signal" in text


def test_hourly_prose_over_a_daily_snapshot_prints_the_contradiction(prompt_mod, monkeypatch):
    """OMS-1 claimed daily AND hourly bars; the snapshot holds one daily file per symbol."""
    comp = dict(SITE["BETA-1"], bars="daily and hourly")
    text = _render(prompt_mod, monkeypatch, [_row("TLT", "indicator RSI", 36, 0.1)], competition=comp)
    assert "BARS: 200 daily bars per symbol" in text
    assert "describes this season's bars as 'daily and hourly', but this snapshot" in text
    assert "holds no hourly bar file at all" in text
    # the claim survives only inside the warning, never as the digest's own statement
    assert text.count("daily and hourly") == 1


def test_named_intervals_ignores_a_denial(prompt_mod):
    """Naming an interval in order to deny it is not a claim that the snapshot holds it."""
    assert prompt_mod.named_intervals("daily only; 200 bars per symbol, no hourly series") == {"1d"}
    assert prompt_mod.named_intervals("daily only, on one shared calendar") == {"1d"}
    assert prompt_mod.named_intervals("daily and hourly") == {"1d", "1h"}


def test_real_season_prose_names_only_the_interval_its_snapshot_holds(prompt_mod):
    """A prose/snapshot drift fails here instead of printing an unscored promise to a model."""
    real = _load("digest_prompt.py")
    for competition in real.load_competitions():
        manifest = real.load_snapshot(competition)
        claimed = real.named_intervals(competition["bars"])
        assert claimed <= {manifest["interval"]}, (competition["season"], competition["bars"], manifest["interval"])


# ------------------------------------------------------------ vocabulary


def _vocabulary(text):
    return text.split("SIGNAL VOCABULARY", 1)[1].split("entry_rule grammar", 1)[0]


def test_vocabulary_covers_event_and_every_candle_name_the_engine_accepts(prompt_mod, monkeypatch):
    """"every other TA-Lib name is rejected" was false: the engine accepts 11 candle names."""
    text = _render(prompt_mod, monkeypatch, [_row("BTCUSDT", "indicator RSI", 11, 1.0)])
    vocab = _vocabulary(text)
    assert "event {" in vocab
    for kind in engine.EVENT_KINDS:
        assert kind in vocab, kind
    for qualifier in engine.EVENT_QUALIFIERS:
        assert qualifier in vocab, qualifier
    bullish = vocab.split("bullish: ", 1)[1].splitlines()[0].split()
    bearish = vocab.split("bearish: ", 1)[1].splitlines()[0].split()
    assert set(bullish) == set(indicators.CANDLE_PATTERNS) & set(engine.BULLISH_PATTERNS)
    assert set(bearish) == set(indicators.CANDLE_PATTERNS) & set(engine.BEARISH_PATTERNS)
    assert "CDLEVENINGSTAR" in bearish and "CDLHAMMER" in bullish


def test_entry_rule_grammar_is_not_reduced_to_next_bar_open(prompt_mod, monkeypatch):
    """"exactly next bar open" was a false constraint: limit/stop orders replay."""
    text = _render(prompt_mod, monkeypatch, [_row("BTCUSDT", "indicator RSI", 11, 1.0)])
    assert 'entry_rule grammar' in text and "limit|stop" in text
    assert "exactly \"next bar open\"" not in text
    for ref in engine.ENTRY_REFS:
        assert ref in text, ref


def test_carry_is_offered_only_where_a_funding_print_exists(prompt_mod, monkeypatch):
    """A carry signal on a season without funding replays to zero trades."""
    funded = {s: [{"funding_8h_bps": 0.4}] * 200 for s in SITE["ALPHA-1"]["universe"]}
    assert "carry {" in "\n".join(prompt_mod.vocabulary_lines(funded))
    assert "(no carry:" in "\n".join(prompt_mod.vocabulary_lines({"TLT": [{}] * 200}))


def test_carry_threshold_advice_is_measured_not_typed(prompt_mod):
    """"funding caps at 1.0: use >=" was half true; the top value and its share are read."""
    bars = {"BTCUSDT": [{"funding_8h_bps": v} for v in (-2.0, 0.0, 1.0, 1.0)],
            "TLT": [{"funding_8h_bps": None}]}
    low, high, share = prompt_mod.funding_extremes(bars)
    assert (low, high, share) == (-2.0, 1.0, 0.5)
    line = "\n".join(prompt_mod.vocabulary_lines(bars))
    assert "prints range -2.00 to +1.00 bps and 50% of them sit at the top" in line
    assert "a threshold at +1.00 needs >=" in line
    # the unfunded symbol is named, because a carry rule there is unscoreable
    assert "funding is null on every bar of TLT" in line


# ------------------------------------------------------------- the file


def test_each_digest_file_carries_exactly_one_generation_stamp(digests_mod, site):
    """all.md had four timestamps: one header, then one per appended section."""
    out = os.path.join(site, "digests")
    digests_mod.build(out, top=3, min_n=3)
    for name in ("all.md", "ALPHA-1.md", "BETA-1.md"):
        with open(os.path.join(out, name), encoding="utf-8") as fh:
            text = fh.read()
        assert text.count("DIGEST GENERATED:") == 1, name


# ----------------------------------------- dropped-file and distinct-rule counts


def _dropped(prompt_mod):
    """The (unreadable, failed_intake) counts of a real collect() run."""
    return prompt_mod.collect(SITE["ALPHA-1"])[2]


def test_a_truncated_entry_file_is_counted_unreadable(site, prompt_mod):
    """A file whose JSON cannot be parsed shows up in the DROPPED N, not silently."""
    root = site
    good = os.path.join(root, "entries", "ALPHA-1", "test__agent-ALPHA-1", "e-1.json")
    bad = os.path.join(root, "entries", "ALPHA-1", "test__agent-ALPHA-1", "e-truncated.json")
    with open(good, encoding="utf-8") as fh:
        content = fh.read()
    with open(bad, "w", encoding="utf-8") as fh:
        fh.write(content[:60])  # cut mid-JSON: json.load raises
    assert _dropped(prompt_mod) == (1, 0)


def test_an_entry_failing_intake_is_counted_failed(site, prompt_mod):
    """A JSON entry rejected by validate_entry shows up in the DROPPED M, not silently."""
    root = site
    # TLT is outside the ALPHA-1 universe: validate_entry rejects the symbol
    bad = os.path.join(root, "entries", "ALPHA-1", "test__agent-ALPHA-1", "e-out-of-universe.json")
    _write_json(bad, _entry("TLT", "test/agent-ALPHA-1", "e-out-of-universe", "h-bad"))
    assert _dropped(prompt_mod) == (0, 1)


def test_a_same_rule_duplicate_makes_distinct_less_than_files(prompt_mod, monkeypatch):
    """Two files with one rule_hash: the coverage line shows files > distinct rules."""
    rows = [_row("BTCUSDT", "indicator RSI", 10, 0.5, entry_id="first"),
            _row("BTCUSDT", "indicator RSI", 12, 0.5, entry_id="second")]
    out = _render(prompt_mod, monkeypatch, rows)
    assert "2 entries (1 distinct rule) replay here" in out
    # the file count stays 2: the line reports the difference, it does not hide it
    assert "2 entries (2 distinct rules) replay here" not in out


def test_a_clean_season_prints_no_dropped_line(site, prompt_mod):
    """No unreadable or failed files: the digest carries no DROPPED line at all."""
    out = prompt_mod.render(SITE["ALPHA-1"], 5, 3, stamp=False)
    assert "DROPPED:" not in out
    assert "1 entries (1 distinct rule) replay here" in out


def test_the_combined_file_keeps_the_sentence_the_workflow_greps(digests_mod, site):
    """digest.yml fails a run whose file does not start a line with this sentence."""
    out = os.path.join(site, "digests")
    digests_mod.build(out, top=3, min_n=3)
    with open(os.path.join(out, "all.md"), encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    assert any(line.startswith("You are helping design entries for 2 TCF competitions") for line in lines)
    for season in ("ALPHA-1", "BETA-1"):
        with open(os.path.join(out, season + ".md"), encoding="utf-8") as fh:
            season_lines = fh.read().splitlines()
        assert any(line.startswith("You are helping design entries for TCF %s " % season)
                   for line in season_lines), season
    assert not re.search(r"DIGEST GENERATED:.*\n.*DIGEST GENERATED:", "\n".join(lines))
