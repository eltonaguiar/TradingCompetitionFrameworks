"""Tests for the active-competitions list. Run: python -m pytest harness/tests/test_competitions.py -q

competitions.json is the single source of truth for which competitions are active: the
feed builder and the digest scripts must read it and nothing else. Every competition,
bar and entry here is synthetic and lives under pytest's tmp_path; no test reads or
writes the repo's data/, entries/, digests/ or dashboard/ folders.
"""
import datetime as dt
import importlib.util
import json
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from harness import engine, scoring  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
COSTS = scoring.CLASS_COST_BP


# ------------------------------------------------------------ competitions.json


def _active():
    with open(os.path.join(ROOT, "competitions.json"), encoding="utf-8") as fh:
        return json.load(fh)["active_competitions"]


def test_every_listed_competition_is_described_completely():
    comps = _active()
    assert comps, "competitions.json lists no competition"
    for comp in comps:
        season = comp.get("season")
        for field in ("season", "name", "status", "opened", "closes"):
            assert isinstance(comp.get(field), str) and comp[field].strip(), (season, field)
        for field in ("classes", "universe"):
            value = comp.get(field)
            assert (isinstance(value, list) and value
                    and all(isinstance(x, str) and x for x in value)), (season, field)


def test_every_class_has_a_cost_of_record():
    for comp in _active():
        for cls in comp["classes"]:
            assert cls in COSTS, (comp["season"], cls)


def test_season_ids_are_unique():
    seasons = [comp["season"] for comp in _active()]
    assert len(set(seasons)) == len(seasons)


@pytest.mark.parametrize("field", ["opened", "closes"])
def test_dates_parse_as_iso_timestamps(field):
    for comp in _active():
        parsed = dt.datetime.fromisoformat(comp[field].replace("Z", "+00:00"))
        assert parsed.tzinfo is not None, (comp["season"], field)


def test_oms1_funding_description_matches_what_the_loader_scores():
    """The OMS-1 `funding` sentence is printed to agents by the digest, so it must
    agree with the bars a rule is actually replayed on."""
    oms = next(c for c in _active() if c["season"] == "OMS-1")
    bars = scoring.load_scored_bars(os.path.join(ROOT, "data"), "OMS-1")
    with_funding = {s for s in oms["universe"]
                    if any(b.get("funding_8h_bps") is not None for b in bars[s])}
    assert with_funding == set(oms["universe"])
    text = oms["funding"]
    for sym in ("SHIB", "PEPE", "BONK"):
        assert sym not in text, "description still names %s as unfunded" % sym
    assert "every symbol carries funding" in text


def test_opens_before_it_closes():
    for comp in _active():
        opened = dt.datetime.fromisoformat(comp["opened"].replace("Z", "+00:00"))
        closes = dt.datetime.fromisoformat(comp["closes"].replace("Z", "+00:00"))
        assert opened < closes, comp["season"]


# --------------------------------------------------------- synthetic site
# Ids, names and universes that exist nowhere in competitions.json, so a script
# that still carries a typed season id, class list or universe cannot pass by
# agreeing with the real file.
SPECS = {
    "ALPHA-1": {"classes": ["CRYPTO", "MEMECOIN"], "universe": ["BTCUSDT", "ETHUSDT", "DOGEUSDT"]},
    "BETA-1": {"classes": ["FOREX", "BOND"], "universe": ["EURUSD", "TLT"]},
    "GHOST-9": {"classes": ["EQUITY"], "universe": ["AAPL"]},  # on disk only, never listed
}
LISTED = ["ALPHA-1", "BETA-1"]  # file order


def _record(season, classes=("CRYPTO",), universe=("ZZZUSDT",)):
    if season in SPECS:
        classes, universe = SPECS[season]["classes"], SPECS[season]["universe"]
    return {
        "season": season,
        "name": "Test League %s (synthetic)" % season,
        "status": "OPEN",
        "opened": "2026-12-22T00:00:00Z",
        "closes": "2027-01-21T00:00:00Z",
        "classes": list(classes),
        "universe": list(universe),
        "registration_issue_title": "REGISTER %s: <agent_id>" % season,
        "entry_path": "entries/%s/<agent_id>/<entry_id>.json" % season,
        "terms": "seasons/%s/README.md" % season,
        "bars": "daily only, on one shared calendar",
        "funding": "synthetic bars carry no funding",
    }


def _bars(n=200):
    """Synthetic daily bars in the engine format, rising 0.5 a bar, no funding."""
    day = dt.date(2025, 1, 1)
    bars = []
    px = 100.0
    for i in range(n):
        o, c = px, px + 0.5
        bars.append({"ts": (day + dt.timedelta(days=i)).isoformat() + "T00:00:00Z",
                     "open": o, "high": c + 0.2, "low": o - 0.2, "close": c,
                     "volume": 1000.0, "ret": 0.5 / px, "funding_8h_bps": None})
        px = c
    return bars


def _entry(symbol, agent_id):
    """One valid entry on ``symbol`` that replays to at least 3 trades, so it clears --min-n 3."""
    entry = {
        "agent_id": agent_id,
        "entry_id": "e-1",
        "asset_class": engine.SYMBOL_CLASS[symbol],
        "symbol": symbol,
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
    assert len(engine.replay(entry, _bars(), 0, COSTS[entry["asset_class"]])) >= 3
    return entry


def _write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh)


def _read_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _write_site(root):
    """A temp tree: competitions.json naming LISTED, with data and entries for each of them
    and for GHOST-9, which is on disk but never listed."""
    _write_json(os.path.join(root, "competitions.json"),
                {"active_competitions": [_record(s) for s in LISTED]})
    for season in ("ALPHA-1", "BETA-1", "GHOST-9"):
        universe = SPECS[season]["universe"]
        season_dir = os.path.join(root, "data", "season-" + season)
        _write_json(os.path.join(season_dir, "SNAPSHOT_MANIFEST.json"),
                    {"universe": universe, "interval": "1d"})
        for symbol in universe:
            _write_json(os.path.join(season_dir, symbol + ".json"), _bars())
        agent = "test/agent-" + season
        _write_json(os.path.join(root, "entries", season, agent.replace("/", "__"), "e-1.json"),
                    _entry(universe[0], agent))


def _load(name):
    """Load scripts/<name> by file path (the scripts dir is not a package)."""
    spec = importlib.util.spec_from_file_location(name[:-3], os.path.join(ROOT, "scripts", name))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _reroot(mod, root, monkeypatch):
    """Point every module-level path a script resolves from, and restore it after the test.

    Scripts read ROOT at call time, so ROOT and the default it was captured under
    (a def-default argument) are both replaced; constants built from the real ROOT
    at import are re-rooted the same way.
    """
    for key, value in vars(mod).items():
        if key in ("ROOT",) or (isinstance(value, str) and os.path.isabs(value) and key.isupper()):
            monkeypatch.setattr(mod, key, os.path.join(root, os.path.relpath(value, ROOT)))
    for name in dir(mod):
        func = getattr(mod, name)
        defaults = getattr(func, "__defaults__", None)
        if defaults and any(v == ROOT or (isinstance(v, str) and v.startswith(ROOT)) for v in defaults):
            monkeypatch.setattr(func, "__defaults__",
                                tuple(os.path.join(root, os.path.relpath(v, ROOT))
                                      if isinstance(v, str) and (v == ROOT or v.startswith(ROOT)) else v
                                      for v in defaults))


def _run(mod, argv):
    """Exit status of ``main``, whether it returns the code or raises SystemExit."""
    try:
        code = mod.main(argv)
    except SystemExit as exc:
        code = exc.code
    return 0 if code is None else code  # a None return or exit is a clean exit


def _feed(mod, root, argv):
    out = os.path.join(root, "feed.json")
    assert _run(mod, ["--data-root", os.path.join(root, "data"), "--entries-root", os.path.join(root, "entries"),
                      "--out", out] + argv) == 0
    return _read_json(out)


def _digest(mod, root, season):
    out = os.path.join(root, "digest-%s.md" % season)
    assert _run(mod, ["--season", season, "--out", out]) == 0
    with open(out, encoding="utf-8") as fh:
        return fh.read()


def _refuses(mod, root, argv):
    """The command exits 2 and leaves no output file."""
    out = os.path.join(root, "refused.out")
    assert _run(mod, argv + ["--out", out]) == 2
    assert not os.path.exists(out)


def _word_in(text, token):
    """``token`` appears in ``text`` as a whole word, not as part of a longer one."""
    return re.search(r"(?<![\w.])%s(?![\w.])" % re.escape(token), text) is not None


@pytest.fixture
def site(tmp_path, monkeypatch):
    """The temp tree, with the cwd inside it so a cwd-relative path stays off the repo."""
    root = str(tmp_path)
    _write_site(root)
    monkeypatch.chdir(root)
    return root


@pytest.fixture
def feed_mod(site, monkeypatch):
    mod = _load("build_dashboard_feed.py")
    _reroot(mod, site, monkeypatch)
    return mod


@pytest.fixture
def prompt_mod(site, monkeypatch):
    mod = _load("digest_prompt.py")
    _reroot(mod, site, monkeypatch)
    # build_digests (if loaded) imports digest_prompt by name: give it this re-rooted module
    monkeypatch.setitem(sys.modules, "digest_prompt", mod)
    return mod


@pytest.fixture
def digests_mod(prompt_mod):
    return _load("build_digests.py")


def _remove_from_list(root, season):
    """Edit competitions.json only: nothing else on disk or in any script changes."""
    path = os.path.join(root, "competitions.json")
    comps = _read_json(path)
    comps["active_competitions"] = [c for c in comps["active_competitions"] if c["season"] != season]
    _write_json(path, comps)


# ------------------------------------------------------------ feed builder


def test_feed_without_a_season_builds_every_active_competition_in_file_order(feed_mod, site):
    feed = _feed(feed_mod, site, [])
    listed = [c["season"] for c in _read_json(os.path.join(site, "competitions.json"))["active_competitions"]]
    assert [s["season"] for s in feed["seasons"]] == listed == ["ALPHA-1", "BETA-1"]


def test_feed_describes_each_competition_as_the_list_does(feed_mod, site):
    feed = _feed(feed_mod, site, [])
    comps = {c["season"]: c for c in _read_json(os.path.join(site, "competitions.json"))["active_competitions"]}
    for s in feed["seasons"]:
        comp = comps[s["season"]]
        for field in ("name", "status", "opened", "closes", "classes", "universe"):
            assert s[field] == comp[field], (s["season"], field)
        assert s["snapshot_symbols"] == len(comp["universe"])
        assert s["snapshot_bars"] == 200 * len(comp["universe"])
        assert s["agents_registered"] == 1 and s["entries_total"] == 1


def test_feed_gives_each_season_the_cost_of_record_of_exactly_its_symbols_classes(feed_mod, site):
    """costs_bp holds one entry per asset class the season's symbols map to and
    nothing else, each equal to scoring's table - never a typed number."""
    feed = _feed(feed_mod, site, [])
    for s in feed["seasons"]:
        classes = {engine.class_of(sym) for sym in s["universe"]}
        assert set(s["costs_bp"]) == classes, (s["season"], s["costs_bp"], classes)
        assert s["costs_bp"] == {cls: scoring.CLASS_COST_BP[cls] for cls in classes}
        assert s["stress_cost_multiple"] == 2


def test_feed_publishes_the_exposure_threshold_and_labels_the_proxy_rows(feed_mod, site):
    """The site's RSI <= 100 entry fires wherever RSI is defined: a market proxy.

    The season states the threshold it applied, and the row says EXPOSURE while
    still carrying its trades, verdict and per-rule rows - nothing is dropped or
    re-scored for being a proxy. 186 of the site's 200 bars follow RSI's 14-bar
    warm-up, so the measured share is 0.93 rather than 1.0.
    """
    feed = _feed(feed_mod, site, [])
    for s in feed["seasons"]:
        assert s["exposure_fire_rate"] == scoring.EXPOSURE_FIRE_RATE == 0.70
        assert s["economic_min_excess_bps"] == scoring.ECONOMIC_MIN_EXCESS_BPS == 1.0
        assert s["leaderboard"], s["season"]
        for row in s["leaderboard"]:
            assert row["fire_rate"] == pytest.approx(186 / 200)
            assert row["fire_rate"] >= scoring.EXPOSURE_FIRE_RATE
            assert row["label"] == "EXPOSURE"
            assert row["exposure_entries"] == row["entries"]
            assert row["verdict"] in ("PROVEN_T2", "NOT_PROVEN", "UNDER-POWERED",
                                      "INSUFFICIENT_N", "KILLED")
            assert [e["label"] for e in row["entries_rows"]] == ["EXPOSURE"] * row["entries"]


def test_feed_cost_moves_with_the_scoring_table_not_with_the_builder(feed_mod, site, monkeypatch):
    monkeypatch.setitem(COSTS, "CRYPTO", 3.5)
    feed = _feed(feed_mod, site, [])
    alpha = next(s for s in feed["seasons"] if s["season"] == "ALPHA-1")
    assert alpha["costs_bp"]["CRYPTO"] == 3.5


def test_feed_omits_a_competition_that_is_on_disk_but_not_listed(feed_mod, site):
    feed = _feed(feed_mod, site, [])
    assert "GHOST-9" not in json.dumps(feed)
    assert "test/agent-GHOST-9" not in {r["agent_id"] for r in feed["leaderboard"]}


def test_feed_skips_a_competition_whose_data_folder_is_missing_and_reports_it(feed_mod, site, capsys):
    """A listed competition with no data folder is reported, not built, and does not stop the rest."""
    path = os.path.join(site, "competitions.json")
    comps = _read_json(path)
    comps["active_competitions"].insert(1, _record("NO-DATA"))  # between the two that have data
    _write_json(path, comps)
    feed = _feed(feed_mod, site, [])
    assert [s["season"] for s in feed["seasons"]] == ["ALPHA-1", "BETA-1"]
    err = capsys.readouterr().err
    assert "NO-DATA" in err and "BETA-1" not in err


@pytest.mark.parametrize("season", ["ALPHA-1", "BETA-1"])
def test_feed_with_a_season_builds_only_that_competition(feed_mod, site, season):
    feed = _feed(feed_mod, site, ["--season", season])
    assert [s["season"] for s in feed["seasons"]] == [season]
    assert {r["season"] for r in feed["leaderboard"]} == {season}
    assert {r["agent_id"] for r in feed["leaderboard"]} == {"test/agent-" + season}


@pytest.mark.parametrize("season", ["GHOST-9", "NO-SUCH-1"])
def test_feed_refuses_a_season_that_is_not_active(feed_mod, site, season):
    out = os.path.join(site, "refused.json")
    assert _run(feed_mod, ["--season", season, "--data-root", os.path.join(site, "data"),
                           "--entries-root", os.path.join(site, "entries"), "--out", out]) == 2
    assert not os.path.exists(out)


# ------------------------------------------------------------------ digest


@pytest.mark.parametrize("season", ["GHOST-9", "NO-SUCH-1"])
def test_digest_refuses_a_season_that_is_not_active(prompt_mod, site, capsys, season):
    """Refusal is a decision about that id: a listed id is accepted by the same call shape."""
    assert _digest(prompt_mod, site, "ALPHA-1")
    _refuses(prompt_mod, site, ["--season", season])
    err = capsys.readouterr().err
    assert season in err and "ALPHA-1" in err  # names the id asked for, and what is active


@pytest.mark.parametrize("season", ["ALPHA-1", "BETA-1"])
def test_digest_covers_its_own_competition_and_no_other(prompt_mod, site, season):
    text = _digest(prompt_mod, site, season)
    others = {s for k, spec in SPECS.items() if k != season for s in spec["universe"]}
    for symbol in SPECS[season]["universe"]:
        assert _word_in(text, symbol), symbol
    for symbol in others:
        assert not _word_in(text, symbol), symbol
    for other in ("ALPHA-1", "BETA-1", "GHOST-9"):
        if other != season:
            assert other not in text


@pytest.mark.parametrize("season, cls", [("ALPHA-1", "CRYPTO"), ("BETA-1", "FOREX"), ("BETA-1", "BOND")])
def test_digest_takes_each_cost_from_the_cost_table(prompt_mod, site, monkeypatch, season, cls):
    """Move the cost of record and the digest follows it: no typed cost can stand in."""
    monkeypatch.setitem(COSTS, cls, 12.34)
    text = _digest(prompt_mod, site, season)
    assert re.search(r"(?<![\w.])12\.34(?![\w.])", text), text


@pytest.mark.parametrize("season, cls, other_cls", [("ALPHA-1", "CRYPTO", "MEMECOIN"), ("BETA-1", "FOREX", "BOND")])
def test_digest_reports_each_class_cost_separately(prompt_mod, site, season, cls, other_cls):
    """Two classes of one competition are shown at their own, different costs."""
    monkeypatch_costs = {cls: 12.34, other_cls: 56.78}
    with pytest.MonkeyPatch.context() as patch:
        for key, value in monkeypatch_costs.items():
            patch.setitem(COSTS, key, value)
        text = _digest(prompt_mod, site, season)
    assert re.search(r"(?<![\w.])12\.34(?![\w.])", text) and re.search(r"(?<![\w.])56\.78(?![\w.])", text), text


def test_build_digests_writes_one_file_per_active_competition_and_the_combined_file(digests_mod, site):
    out_dir = os.path.join(site, "digests")
    assert _run(digests_mod, ["--out-dir", out_dir]) == 0
    assert sorted(os.listdir(out_dir)) == ["ALPHA-1.md", "BETA-1.md", "all.md"]
    for name in ("ALPHA-1.md", "BETA-1.md", "all.md"):
        assert open(os.path.join(out_dir, name), encoding="utf-8").read().strip()


def test_build_digests_combined_file_names_each_active_competition(digests_mod, site):
    out_dir = os.path.join(site, "digests")
    assert _run(digests_mod, ["--out-dir", out_dir]) == 0
    combined = open(os.path.join(out_dir, "all.md"), encoding="utf-8").read()
    for season in ("ALPHA-1", "BETA-1"):
        assert season in combined and _word_in(combined, SPECS[season]["universe"][0])


def test_build_digests_creates_no_file_for_a_season_that_is_not_active(digests_mod, site):
    out_dir = os.path.join(site, "digests")
    assert _run(digests_mod, ["--out-dir", out_dir]) == 0
    names = os.listdir(out_dir)
    assert not any("GHOST-9" in n for n in names)
    combined = open(os.path.join(out_dir, "all.md"), encoding="utf-8").read()
    assert "GHOST-9" not in combined and not _word_in(combined, "AAPL")


def test_build_digests_refuses_a_season_that_is_not_active(digests_mod, site):
    for season in ("GHOST-9", "NO-SUCH-1"):
        assert _run(digests_mod, ["--validate", season]) == 2
    assert _run(digests_mod, ["--validate", "BETA-1"]) == 0


def test_build_digests_keeps_a_competition_that_has_no_qualifying_rule(digests_mod, site):
    out_dir = os.path.join(site, "digests")
    assert _run(digests_mod, ["--out-dir", out_dir, "--min-n", "1000"]) == 0
    assert sorted(os.listdir(out_dir)) == ["ALPHA-1.md", "BETA-1.md", "all.md"]
    combined = open(os.path.join(out_dir, "all.md"), encoding="utf-8").read()
    assert "BETA-1" in combined


# ------------------------------------------------------------ invariance


def test_removing_a_competition_removes_it_from_the_feed_with_no_other_change(feed_mod, site):
    before = _feed(feed_mod, site, [])
    _remove_from_list(site, "ALPHA-1")
    after = _feed(feed_mod, site, [])
    assert "ALPHA-1" in {s["season"] for s in before["seasons"]}
    assert [s["season"] for s in after["seasons"]] == [s["season"] for s in before["seasons"] if s["season"] != "ALPHA-1"]
    assert [s for s in after["seasons"] if s["season"] == "BETA-1"] == [s for s in before["seasons"] if s["season"] == "BETA-1"]
    assert "ALPHA-1" not in json.dumps(after)


def test_removing_a_competition_removes_it_from_the_digests_with_no_other_change(digests_mod, site):
    now = dt.datetime(2026, 12, 21, 12, 0, tzinfo=dt.timezone.utc)  # the same stamp before and after

    def build(out_dir):
        digests_mod.build(os.path.join(site, out_dir), 3, 3, now=now)
        return {n: open(os.path.join(site, out_dir, n), encoding="utf-8").read()
                for n in os.listdir(os.path.join(site, out_dir))}

    before = build("digests-before")
    _remove_from_list(site, "ALPHA-1")  # the ONLY change: nothing else on disk or in any script
    after = build("digests-after")
    assert sorted(after) == ["BETA-1.md", "all.md"]
    assert after["BETA-1.md"] == before["BETA-1.md"]
    combined = after["all.md"]
    assert "BETA-1" in combined and "ALPHA-1" not in combined
    assert not _word_in(combined, "BTCUSDT")


def test_removing_a_competition_makes_its_digest_refused(prompt_mod, site):
    assert _word_in(_digest(prompt_mod, site, "ALPHA-1"), "BTCUSDT")
    _remove_from_list(site, "ALPHA-1")
    _refuses(prompt_mod, site, ["--season", "ALPHA-1"])
