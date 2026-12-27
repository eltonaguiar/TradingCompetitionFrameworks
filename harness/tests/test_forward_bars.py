"""The forward-bar pipeline: appending post-open bars and scoring them honestly.

Everything here is offline. The script's live fetchers are replaced with dicts,
and the receipt tests build a throwaway ``git init`` repository with pinned
committer dates so "when was this entry received?" is a fact rather than a
reading of whatever history happens to exist.

The contract under test (COMPETITION_RULES.md s3, s4, s5, s10):
  * a frozen snapshot is never rewritten; post-open bars live beside it and are
    hashed per append;
  * a rule is only replayed on bars that OPEN strictly after its receipt;
  * a forming bar is never frozen;
  * a live series that disagrees with the frozen prefix on a closed session stops
    the append, and nothing is written;
  * a rerun with the same clock appends nothing twice.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from harness import engine, forward  # noqa: E402
from harness import receipts as receipt_ledger  # noqa: E402
import append_forward_bars as appender  # noqa: E402
import build_dashboard_feed as feed  # noqa: E402
import freeze_snapshot as freezer  # noqa: E402

DAY = "2026-12-22"
BAR = {"ts": DAY + "T00:00:00Z", "open": 100.0, "high": 101.0, "low": 99.0,
       "close": 100.5, "volume": 10.0, "ret": 0.0, "funding_8h_bps": None}


def _bar(day, close, padded=False, **extra):
    bar = {"ts": day + "T00:00:00Z", "open": close, "high": close, "low": close,
           "close": close, "volume": 0.0 if padded else 1.0, "ret": 0.0,
           "funding_8h_bps": None}
    if padded:
        bar["padded"] = True
    bar.update(extra)
    return bar


def _frozen(symbol="BTCUSDT", days=("2026-12-18", "2026-12-19")):
    return [_bar(d, 100.0 + i) for i, d in enumerate(days)]


class ForwardSeriesTests(unittest.TestCase):
    """harness.forward: the join, the offset and the submission index."""

    def test_concat_appends_after_the_frozen_tail_and_reports_offsets(self):
        frozen = {"BTCUSDT": _frozen()}
        new = {"BTCUSDT": [_bar(DAY, 200.0)]}
        combined, offsets = forward.concat_forward(frozen, new)
        self.assertEqual(offsets, {"BTCUSDT": 2})
        self.assertEqual([b["ts"][:10] for b in combined["BTCUSDT"]],
                         ["2026-12-18", "2026-12-19", DAY])
        # The frozen list is not the list that gets mutated.
        self.assertEqual(len(frozen["BTCUSDT"]), 2)

    def test_concat_refuses_overlap(self):
        frozen = {"BTCUSDT": _frozen()}
        new = {"BTCUSDT": [_bar("2026-12-19", 999.0)]}
        with self.assertRaises(forward.ForwardDataError):
            forward.concat_forward(frozen, new)

    def test_submission_index_is_the_first_bar_that_opens_after_the_receipt(self):
        bars = [_bar("2026-12-18", 1.0), _bar("2026-12-19", 1.0), _bar(DAY, 1.0)]
        self.assertEqual(forward.submission_bar_index(bars, "2026-12-18T12:00:00Z"), 1)
        self.assertEqual(forward.submission_bar_index(bars, "2026-12-18T00:00:00Z"), 0)
        self.assertEqual(forward.submission_bar_index(bars, "2027-01-05T00:00:00Z"), 3)
        self.assertIsNone(forward.submission_bar_index(bars, None))

    def test_axis_end_day_is_the_last_frozen_day(self):
        self.assertEqual(forward.axis_end_day({"A": _frozen(), "B": _frozen()}), "2026-12-19")

    def test_concat_refuses_unreconciled_forward_funding(self):
        frozen = {"BTCUSDT": [_bar("2026-12-18", 100.0, funding_8h_bps=1.0),
                               _bar("2026-12-19", 101.0, funding_8h_bps=1.0)]}
        new = {"BTCUSDT": [_bar(DAY, 200.0)]}
        with self.assertRaises(forward.ForwardDataError) as ctx:
            forward.concat_forward(frozen, new)
        self.assertIn("forward funding is unreconciled", str(ctx.exception))

    def test_padded_forward_bar_is_exempt_from_funding_reconciliation(self):
        frozen = {"BTCUSDT": [_bar("2026-12-18", 100.0, funding_8h_bps=1.0)]}
        new = {"BTCUSDT": [_bar(DAY, 100.0, padded=True)]}
        combined, _ = forward.concat_forward(frozen, new)
        self.assertIsNone(combined["BTCUSDT"][-1]["funding_8h_bps"])

    def test_funding_supplement_fills_missing_forward_funding_after_agreement(self):
        frozen = {"BTCUSDT": [_bar("2026-12-18", 100.0, funding_8h_bps=1.0)],
                  "BONKUSDT": [_bar("2026-12-18", 1.0, funding_8h_bps=2.0)]}
        new = {"BTCUSDT": [_bar(DAY, 101.0, funding_8h_bps=1.5)],
               "BONKUSDT": [_bar(DAY, 2.0)]}
        doc = {"season": "OMS-1", "bars": {
            "BTCUSDT": {DAY + "T00:00:00Z": 1.5},
            "BONKUSDT": {DAY + "T00:00:00Z": 2.5}}}
        combined, _ = forward.concat_forward(frozen, new, funding_doc=doc)
        self.assertEqual(combined["BONKUSDT"][-1]["funding_8h_bps"], 2.5)
        self.assertIsNone(new["BONKUSDT"][-1]["funding_8h_bps"])

    def test_funding_supplement_mismatch_is_refused(self):
        new = {"BTCUSDT": [_bar(DAY, 101.0, funding_8h_bps=1.5)]}
        doc = {"season": "OMS-1", "bars": {"BTCUSDT": {DAY + "T00:00:00Z": 1.6}}}
        with self.assertRaises(forward.ForwardDataError) as ctx:
            forward.apply_funding_supplement(new, doc)
        self.assertIn("disagrees with stored bars", str(ctx.exception))

    def test_funding_supplement_without_stored_agreement_is_refused(self):
        new = {"BONKUSDT": [_bar(DAY, 2.0)]}
        doc = {"season": "OMS-1", "bars": {"BONKUSDT": {DAY + "T00:00:00Z": 2.5}}}
        with self.assertRaises(forward.ForwardDataError) as ctx:
            forward.apply_funding_supplement(new, doc)
        self.assertIn("no stored forward print", str(ctx.exception))

    def test_combine_hash_matches_the_freezer_recipe(self):
        pairs = [("A", "aa"), ("B", "bb")]
        self.assertEqual(forward.combine_hash(pairs), freezer.combine_hash(pairs))


class ManifestTests(unittest.TestCase):
    """The append chain on disk: hashing, tamper detection, refusals."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="tcf-fwd-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.season = "OMS-1"
        self.snapshot_hash = "snap"
        _write_snapshot(self.tmp, self.season, self.snapshot_hash)
        self.record = {
            "append_id": "20261224T000000Z",
            "fetched_at": "2026-12-24T00:00:00Z",
            "snapshot_combined_sha256": self.snapshot_hash,
            "window": {"from": DAY, "to": DAY},
            "files": {"BTCUSDT": "appends/20261224T000000Z/BTCUSDT.json"},
            "file_sha256": {},
            "combined_sha256": forward.combine_hash([]),
        }
        self._write_append(self.record)

    def _write_append(self, record):
        rel = record["files"]["BTCUSDT"]
        path = os.path.join(forward.forward_dir(self.tmp, self.season), rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump([_bar(DAY, 100.5)], fh)
        record["file_sha256"] = {"BTCUSDT": forward.file_hash(path)}
        record["combined_sha256"] = forward.combine_hash(sorted(record["file_sha256"].items()))
        doc = {
            "season": self.season,
            "created_at": "2026-12-24T00:00:00Z",
            "snapshot_combined_sha256": self.snapshot_hash,
            "axis_end_day": "2026-12-19",
            "appends": [record],
            "appends_sha256": forward.combine_hash([(record["append_id"],
                                                    record["combined_sha256"])]),
        }
        with open(forward.manifest_path(self.tmp, self.season), "w",
                  encoding="utf-8", newline="\n") as fh:
            json.dump(doc, fh, indent=2)

    def test_clean_chain_verifies_and_loads(self):
        ok, errors = forward.verify_manifest(self.tmp, self.season)
        self.assertTrue(ok, errors)
        bars, doc = forward.load_forward_bars(self.tmp, self.season)
        self.assertEqual([b["ts"][:10] for b in bars["BTCUSDT"]], [DAY])
        self.assertEqual(len(doc["appends"]), 1)

    def test_tampered_bar_file_is_caught(self):
        path = os.path.join(forward.forward_dir(self.tmp, self.season),
                            self.record["files"]["BTCUSDT"])
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump([_bar(DAY, 999.0)], fh)
        ok, errors = forward.verify_manifest(self.tmp, self.season)
        self.assertFalse(ok)
        self.assertTrue(any("BTCUSDT" in e for e in errors), errors)
        with self.assertRaises(forward.ForwardDataError):
            forward.load_forward_bars(self.tmp, self.season)

    def test_missing_bar_file_is_caught(self):
        os.remove(os.path.join(forward.forward_dir(self.tmp, self.season),
                               self.record["files"]["BTCUSDT"]))
        ok, errors = forward.verify_manifest(self.tmp, self.season)
        self.assertFalse(ok)
        self.assertTrue(errors)

    def test_no_manifest_is_not_an_error(self):
        self.assertEqual(forward.load_manifest(self.tmp, "NOPE-1"), None)
        ok, errors = forward.verify_manifest(self.tmp, "NOPE-1")
        self.assertTrue(ok)
        bars, doc = forward.load_forward_bars(self.tmp, "NOPE-1")
        self.assertEqual((bars, doc), ({}, None))

    def test_a_snapshot_hash_mismatch_blocks_the_next_append(self):
        win = {"season": self.season, "snapshot_combined_sha256": "other",
               "frozen": {"BTCUSDT": _frozen()}, "frozen_at": "2026-12-21T00:00:00Z"}
        with self.assertRaises(appender.Refusal) as ctx:
            appender.write_manifest(self.tmp, self.season, win, dict(self.record), 
                                    appender._utc_now("2026-12-25T00:00:00Z"))
        self.assertIn("forward chain was built on snapshot", str(ctx.exception))


def _write_snapshot(data_root, season, combined_sha256):
    """A frozen season's manifest, so the forward chain has something to hang on."""
    path = os.path.join(data_root, "season-" + season, forward.SNAPSHOT_MANIFEST)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"season": season, "combined_sha256": combined_sha256,
                   "frozen_at": "2026-12-21T00:40:16Z"}, fh)


class FakeFetchers:
    """Offline stand-ins for the three live sources, keyed by symbol/ticker."""

    def __init__(self, crypto=None, yahoo=None, funding=None):
        self.crypto = crypto or {}
        self.yahoo = yahoo or {}
        self.funding = funding or {}
        self.calls = []

    def bars(self, symbol, start_day, now):
        self.calls.append(("crypto", symbol, start_day))
        return list(self.crypto.get(symbol, []))

    def fund(self, symbol, start_day, now):
        return dict(self.funding.get(symbol, {}))

    def y(self, ticker, start_day, now):
        self.calls.append(("yahoo", ticker, start_day))
        return list(self.yahoo.get(ticker, []))

    def as_dict(self):
        return {"crypto_bars": self.bars, "funding_map": self.fund, "yahoo_bars": self.y}


def _win(season="OMS-1", universe=("BTCUSDT",), frozen=None, frozen_at="2026-12-21T00:00:00Z"):
    return {"season": season, "opened": "2026-12-22T00:00:00Z",
            "closes": "2027-01-21T00:00:00Z", "universe": list(universe),
            "frozen": frozen or {"BTCUSDT": _frozen()},
            "snapshot_combined_sha256": "snap", "frozen_at": frozen_at}


class PlanTests(unittest.TestCase):
    """plan_season: the gates, the pads and the funding rule."""

    def setUp(self):
        self.now = appender._utc_now("2026-12-24T12:00:00Z")

    def test_a_complete_day_is_appended_with_its_00_00_funding_print(self):
        frozen = {"BTCUSDT": _frozen(days=("2026-12-21",))}
        fakes = FakeFetchers(
            crypto={"BTCUSDT": [_bar("2026-12-21", 100.0), _bar(DAY, 101.0)]},
            funding={"BTCUSDT": {DAY + "T00:00:00Z": 2.5}})
        plan = appender.plan_season(_win(frozen=frozen), self.now, fakes.as_dict())
        self.assertEqual(plan["axis_days"], [DAY])
        bar = plan["new_bars"]["BTCUSDT"][0]
        self.assertEqual(bar["funding_8h_bps"], 2.5)
        self.assertAlmostEqual(bar["ret"], 0.01)
        self.assertNotIn("padded", bar)

    def test_the_forming_bar_is_dropped_by_the_crypto_fetcher(self):
        # A daily bar that is still printing has a mutable close; it is only kept
        # once its own UTC day has passed, so the next run picks it up finished.
        raw = [_bar("2026-12-22", 101.0), _bar("2026-12-23", 102.0),
               _bar("2026-12-24", 103.0)]
        original = appender.freeze_snapshot.fetch_klines
        appender.freeze_snapshot.fetch_klines = lambda *a, **k: list(raw)
        self.addCleanup(setattr, appender.freeze_snapshot, "fetch_klines", original)
        got = appender.fetch_crypto_bars("BTCUSDT", "2026-12-20", self.now)
        self.assertEqual([b["ts"][:10] for b in got], ["2026-12-22", "2026-12-23"])

    def test_a_live_series_that_disagrees_with_the_frozen_prefix_refuses(self):
        frozen = {"BTCUSDT": _frozen(days=("2026-12-18", "2026-12-19", "2026-12-21"))}
        fakes = FakeFetchers(
            crypto={"BTCUSDT": [_bar("2026-12-18", 100.0), _bar("2026-12-19", 555.0),
                                _bar("2026-12-21", 102.0), _bar(DAY, 101.0)]})
        with self.assertRaises(appender.Refusal) as ctx:
            appender.plan_season(_win(frozen=frozen), self.now, fakes.as_dict())
        self.assertIn("overlap gate", str(ctx.exception))

    def test_a_missing_closed_session_refuses(self):
        frozen = {"BTCUSDT": _frozen(days=("2026-12-18", "2026-12-19", "2026-12-21"))}
        fakes = FakeFetchers(
            crypto={"BTCUSDT": [_bar("2026-12-18", 100.0), _bar("2026-12-21", 102.0),
                                _bar(DAY, 101.0)]})
        with self.assertRaises(appender.Refusal) as ctx:
            appender.plan_season(_win(frozen=frozen), self.now, fakes.as_dict())
        self.assertIn("missing from the live series", str(ctx.exception))

    def test_the_frozen_tail_is_skipped_by_the_overlap_gate(self):
        # The bar frozen ON the day the snapshot was taken was still forming, so
        # it is expected to move; every session before that day must match.
        frozen = {"BTCUSDT": _frozen(days=("2026-12-19", "2026-12-21"))}
        fakes = FakeFetchers(
            crypto={"BTCUSDT": [_bar("2026-12-19", 100.0), _bar("2026-12-21", 100.9),
                                _bar(DAY, 101.0)]})
        plan = appender.plan_season(_win(frozen=frozen, frozen_at="2026-12-21T00:40:16Z"),
                                    self.now, fakes.as_dict())
        self.assertEqual(plan["axis_days"], [DAY])

    def test_a_crypto_symbol_missing_an_axis_day_refuses(self):
        frozen = {"BTCUSDT": _frozen(), "ETHUSDT": _frozen()}
        prefix = [_bar("2026-12-18", 100.0), _bar("2026-12-19", 101.0)]
        fakes = FakeFetchers(
            crypto={"BTCUSDT": prefix + [_bar(DAY, 101.0)],
                    "ETHUSDT": list(prefix)})
        with self.assertRaises(appender.Refusal) as ctx:
            appender.plan_season(_win(universe=("BTCUSDT", "ETHUSDT"), frozen=frozen),
                                 self.now, fakes.as_dict())
        self.assertIn("cannot be padded", str(ctx.exception))

    def test_funding_is_required_for_the_appended_days_only(self):
        # A perp printing six times a day overflows a fixed page; the window must
        # start at the frozen axis, and a missing 00:00 print must still refuse.
        frozen = {"BTCUSDT": _frozen(days=("2026-12-21",))}
        frozen["BTCUSDT"][0]["funding_8h_bps"] = 1.0
        fakes = FakeFetchers(crypto={"BTCUSDT": [_bar("2026-12-21", 100.0),
                                                 _bar(DAY, 101.0)]},
                             funding={"BTCUSDT": {"2026-12-22T08:00:00Z": 1.0}})
        with self.assertRaises(appender.Refusal) as ctx:
            appender.plan_season(_win(frozen=frozen), self.now, fakes.as_dict())
        self.assertIn("no 00:00 funding print", str(ctx.exception))

    def test_a_symbol_without_funding_anywhere_needs_no_funding(self):
        frozen = {"SHIBUSDT": _frozen(days=("2026-12-21",))}
        fakes = FakeFetchers(crypto={"SHIBUSDT": [_bar("2026-12-21", 100.0),
                                                  _bar(DAY, 101.0)]})
        plan = appender.plan_season(_win(universe=("SHIBUSDT",), frozen=frozen),
                                    self.now, fakes.as_dict())
        self.assertIsNone(plan["new_bars"]["SHIBUSDT"][0]["funding_8h_bps"])

    def test_a_supplemented_memecoin_uses_its_1000x_perp_funding(self):
        frozen = {"SHIBUSDT": _frozen(days=("2026-12-21",))}
        fakes = FakeFetchers(
            crypto={"SHIBUSDT": [_bar("2026-12-21", 100.0), _bar(DAY, 101.0)]},
            funding={"1000SHIBUSDT": {DAY + "T00:00:00Z": 4.0}})
        win = _win(universe=("SHIBUSDT",), frozen=frozen)
        win["funding_supplement"] = {"bars": {"SHIBUSDT": {DAY + "T00:00:00Z": 4.0}}}
        plan = appender.plan_season(win, self.now, fakes.as_dict())
        self.assertEqual(plan["new_bars"]["SHIBUSDT"][0]["funding_8h_bps"], 4.0)

    def test_a_covered_day_is_not_appended_twice(self):
        frozen = {"BTCUSDT": _frozen(days=("2026-12-21",))}
        fakes = FakeFetchers(crypto={"BTCUSDT": [_bar("2026-12-21", 100.0),
                                                 _bar(DAY, 101.0),
                                                 _bar("2026-12-23", 102.0)]})
        plan = appender.plan_season(_win(frozen=frozen), self.now, fakes.as_dict(),
                                    covered_until=DAY)
        self.assertEqual(plan["axis_days"], ["2026-12-23"])

    def test_a_closed_season_appends_nothing(self):
        win = _win()
        win["closes"] = "2026-12-23T00:00:00Z"
        plan = appender.plan_season(win, appender._utc_now("2027-02-01T00:00:00Z"),
                                    FakeFetchers().as_dict())
        self.assertTrue(plan["closed"])
        self.assertEqual(plan["axis_days"], [])

    def test_an_unopened_season_appends_nothing(self):
        with self.assertRaises(appender.Refusal) as ctx:
            appender.plan_season(_win(), appender._utc_now("2026-12-01T00:00:00Z"),
                                 FakeFetchers().as_dict())
        self.assertIn("has not opened", str(ctx.exception))


class SourceFallbackTests(unittest.TestCase):
    """A regional block on Binance's API must not read as a data defect.

    The 2026-12-24 dispatch of forward-bars.yml failed with
    ``HTTPError: HTTP Error 451`` for OMS-1 and XM-1 on the GitHub runner while
    the same request answered from this host, so the fallback and the failure
    mode are pinned here: a block retries the data-only host for bars, and a
    block on funding is reported as a source outage, never as a missing print.
    """

    def setUp(self):
        self.now = appender._utc_now("2026-12-24T12:00:00Z")
        self.real = (freezer.fetch_klines, freezer._get)

    def tearDown(self):
        freezer.fetch_klines, freezer._get = self.real

    @staticmethod
    def _http_error(code):
        return appender.urllib.error.HTTPError("https://example", code, "x", {}, None)

    def test_a_region_block_retries_the_data_only_host_for_the_bars(self):
        hosts = []

        def fake_klines(symbol, interval="1d", limit=500, end_time_ms=None,
                        start_time_ms=None, base=None):
            hosts.append(base or freezer.BINANCE)
            if base is None:
                raise self._http_error(451)
            return [dict(BAR)]

        freezer.fetch_klines = fake_klines
        bars = appender.fetch_crypto_bars("BTCUSDT", "2026-12-21", self.now)
        self.assertEqual(hosts, [freezer.BINANCE, freezer.BINANCE_SPOT_MIRROR])
        self.assertEqual([b["ts"] for b in bars], [BAR["ts"]])

    def test_a_real_http_error_is_not_hidden_by_the_mirror(self):
        hosts = []

        def fake_klines(symbol, **kw):
            hosts.append(kw.get("base") or freezer.BINANCE)
            raise self._http_error(400)

        freezer.fetch_klines = fake_klines
        with self.assertRaises(appender.urllib.error.HTTPError) as ctx:
            appender.fetch_crypto_bars("NOPE", "2026-12-21", self.now)
        self.assertEqual(ctx.exception.code, 400)
        self.assertEqual(hosts, [freezer.BINANCE])

    def test_a_blocked_funding_endpoint_is_an_outage_not_a_missing_print(self):
        # fetch_funding() would swallow this into {} and the funding gate would
        # then refuse OMS-1 with "no 00:00 funding print", blaming the data.
        hits = []

        def blocked(url, timeout=30):
            hits.append(url)
            raise self._http_error(451)

        freezer._get = blocked
        self.assertEqual(freezer.fetch_funding("BTCUSDT"), {})
        hits.clear()  # the outage claim is about the append's own request
        with self.assertRaises(appender.FundingUnavailable) as ctx:
            appender.fetch_funding_map("BTCUSDT", "2026-12-21", self.now)
        self.assertIn("HTTP 451", str(ctx.exception))
        # every same-venue host was tried before the season was declared out
        self.assertEqual([u.split("/")[2] for u in hits],
                         ["fapi.binance.com", "www.binance.com"])

    def test_a_block_on_one_host_still_yields_the_prints_from_the_next(self):
        def first_blocked(url, timeout=30):
            if "fapi.binance.com" in url:
                raise self._http_error(451)
            return [{"fundingTime": 1797897600000, "fundingRate": "0.00005"}]

        freezer._get = first_blocked
        got = appender.fetch_funding_map("BTCUSDT", "2026-12-21", self.now)
        self.assertEqual(got, {"2026-12-22T00:00:00Z": 0.5})

    def test_a_bad_request_is_not_retried_on_the_next_host(self):
        hits = []

        def bad(url, timeout=30):
            hits.append(url)
            raise self._http_error(400)

        freezer._get = bad
        with self.assertRaises(appender.urllib.error.HTTPError):
            appender.fetch_funding_map("NOPE", "2026-12-21", self.now)
        self.assertEqual(len(hits), 1)

    def test_the_funding_map_is_parsed_into_bps(self):
        freezer._get = lambda *a, **k: [{"fundingTime": 1798099200001,
                                         "fundingRate": "0.0001"}]
        got = appender.fetch_funding_map("BTCUSDT", "2026-12-21", self.now)
        # 1798099200001 ms -> 2026-12-24T08:00:00Z, and 0.0001 -> 1 bps.
        self.assertEqual(got, {"2026-12-24T08:00:00Z": 1.0})


class CalendarPadTests(unittest.TestCase):
    """The pad rule for a non-crypto season: a weekend or a market holiday only.

    XM-1 opens 2026-12-22, so only days at or after that enter the axis. The
    frozen prefix (12-17, 12-18) is what the overlap gate compares against, and
    the live fetchers reprint it exactly in every test - a mismatch is refused
    before any pad rule is reached, which is the point of the gate.
    """

    def setUp(self):
        self.now = appender._utc_now("2026-12-30T12:00:00Z")
        self.frozen = {"AAPL": _frozen("AAPL", days=("2026-12-17", "2026-12-18")),
                       "MSFT": _frozen("MSFT", days=("2026-12-17", "2026-12-18"))}

    @staticmethod
    def _prefix(symbol="AAPL"):
        return [dict(b) for b in _frozen(symbol, days=("2026-12-17", "2026-12-18"))]

    def _run(self, aapl, msft, universe=("AAPL", "MSFT"), frozen=None, **fakes):
        fakes.setdefault("yahoo", {})
        fakes["yahoo"]["AAPL"] = self._prefix("AAPL") + aapl
        fakes["yahoo"]["MSFT"] = self._prefix("MSFT") + msft
        win = _win(season="XM-1", universe=universe, frozen=frozen or self.frozen,
                   frozen_at="2026-12-21T00:00:00Z")
        return appender.plan_season(win, self.now, FakeFetchers(**fakes).as_dict())

    def test_a_real_session_is_not_marked_and_a_weekend_is(self):
        # 2026-12-22 (Tuesday) for both equities is real. BTCUSDT also prints
        # Saturday 12-26, so the axis contains a weekend; the equities are
        # restated flat on it and flagged, and 12-22 is left alone.
        frozen = dict(self.frozen, BTCUSDT=_frozen("BTCUSDT",
                                                   days=("2026-12-17", "2026-12-18")))
        plan = self._run(
            [_bar("2026-12-22", 101.0)], [_bar("2026-12-22", 101.0)],
            universe=("AAPL", "MSFT", "BTCUSDT"), frozen=frozen,
            crypto={"BTCUSDT": self._prefix("BTCUSDT")
                    + [_bar("2026-12-22", 101.0), _bar("2026-12-26", 102.0)]})
        self.assertEqual(plan["axis_days"], ["2026-12-22", "2026-12-26"])
        equities = plan["new_bars"]["AAPL"]
        self.assertEqual([b["ts"][:10] for b in equities],
                         ["2026-12-22", "2026-12-26"])
        self.assertNotIn("padded", equities[0])
        self.assertTrue(equities[1]["padded"])
        self.assertEqual(equities[1]["close"], 101.0)  # carried, not invented
        self.assertEqual(equities[1]["volume"], 0.0)

    def test_a_weekday_gap_against_a_same_class_peer_refuses(self):
        # 2026-12-22 is a Tuesday and MSFT traded it; AAPL's first new session is
        # 12-23. A same-class peer printing means a market holiday cannot explain
        # it, so the series has a hole and the append stops.
        with self.assertRaises(appender.Refusal) as ctx:
            self._run([_bar("2026-12-23", 101.0)],
                      [_bar("2026-12-22", 101.0), _bar("2026-12-23", 102.0)])
        self.assertIn("not a weekend, not a market holiday", str(ctx.exception))

    def test_a_market_holiday_missing_from_every_same_class_peer_is_padded(self):
        # 2026-12-24 (Thursday): neither equity prints while BTCUSDT does, so the
        # axis holds a weekday no equity traded - a market-wide holiday. Both pads
        # are legal and both are recorded, so the reader sees they are not prices.
        frozen = dict(self.frozen, BTCUSDT=_frozen("BTCUSDT",
                                                   days=("2026-12-17", "2026-12-18")))
        plan = self._run(
            [_bar("2026-12-23", 101.0)], [_bar("2026-12-23", 101.0)],
            universe=("AAPL", "MSFT", "BTCUSDT"), frozen=frozen,
            crypto={"BTCUSDT": self._prefix("BTCUSDT")
                    + [_bar("2026-12-23", 101.0), _bar("2026-12-24", 102.0)]})
        self.assertEqual(plan["axis_days"], ["2026-12-23", "2026-12-24"])
        pads = [b["ts"][:10] for b in plan["new_bars"]["AAPL"] if b.get("padded")]
        self.assertEqual(pads, ["2026-12-24"])

    def test_a_futures_season_needs_one_calendar(self):
        frozen = {"ES_FUT": _frozen("ES_FUT", days=("2026-12-17", "2026-12-18")),
                  "CL_FUT": _frozen("CL_FUT", days=("2026-12-17", "2026-12-18"))}
        fakes = FakeFetchers(yahoo={
            "ES=F": self._prefix("ES_FUT") + [_bar(DAY, 101.0)],
            "CL=F": self._prefix("CL_FUT")})
        win = _win(season="FUT-1", universe=("ES_FUT", "CL_FUT"), frozen=frozen,
                   frozen_at="2026-12-21T00:00:00Z")
        with self.assertRaises(appender.Refusal) as ctx:
            appender.plan_season(win, self.now, fakes.as_dict())
        self.assertIn("one calendar per season", str(ctx.exception))


class AppendThenFeedTests(unittest.TestCase):
    """Write an append, read it back through the feed, and check the book split."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="tcf-fwd-feed-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.now = appender._utc_now("2026-12-24T12:00:00Z")
        # Frozen on 12-22 before that day's bar closed: the 12-21 bar is final,
        # the 12-22 bar is the tail the overlap gate must tolerate moving.
        self.frozen = {"BTCUSDT": _frozen(days=("2026-12-18", "2026-12-19",
                                               "2026-12-21"))}
        _write_snapshot(self.tmp, "OMS-1", "snap")
        self.win = _win(frozen=self.frozen, frozen_at="2026-12-22T00:40:16Z")
        self.fakes = FakeFetchers(
            crypto={"BTCUSDT": [_bar("2026-12-18", 100.0), _bar("2026-12-19", 101.0),
                                _bar("2026-12-21", 102.0), _bar(DAY, 103.0),
                                _bar("2026-12-23", 104.0)]},
            funding={"BTCUSDT": {DAY + "T00:00:00Z": 1.0,
                                 "2026-12-23T00:00:00Z": 1.0}})

    def _append(self):
        return appender.run_season(self.win, self.tmp, self.now, False,
                                   self.fakes.as_dict())

    def test_one_append_one_records_the_files_and_hashes_them(self):
        record = self._append()
        self.assertIsNotNone(record)
        ok, errors = forward.verify_manifest(self.tmp, "OMS-1")
        self.assertTrue(ok, errors)
        self.assertEqual(record["window"], {"from": DAY, "to": "2026-12-23"})
        self.assertEqual(record["bar_counts"]["BTCUSDT"], 2)
        path = os.path.join(forward.forward_dir(self.tmp, "OMS-1"),
                            record["files"]["BTCUSDT"])
        self.assertTrue(os.path.exists(path))

    def test_a_second_run_with_the_same_clock_appends_nothing(self):
        self._append()
        before = forward.load_manifest(self.tmp, "OMS-1")
        self.assertIsNone(appender.run_season(self.win, self.tmp, self.now, False,
                                              self.fakes.as_dict()))
        after = forward.load_manifest(self.tmp, "OMS-1")
        self.assertEqual(len(after["appends"]), len(before["appends"]))

    def test_a_disagreeing_live_series_writes_nothing(self):
        # 12-21 was closed when the snapshot was taken, so if the live print for it
        # has moved, the ticker or the contract is not the same series: refuse and
        # leave no forward directory behind (not even an empty one).
        self.fakes.crypto["BTCUSDT"] = [_bar("2026-12-18", 100.0),
                                        _bar("2026-12-19", 777.0),
                                        _bar("2026-12-21", 102.0),
                                        _bar(DAY, 103.0), _bar("2026-12-23", 104.0)]
        with self.assertRaises(appender.Refusal) as ctx:
            self._append()
        self.assertIn("overlap gate", str(ctx.exception))
        self.assertFalse(os.path.exists(forward.forward_dir(self.tmp, "OMS-1")))

    def _forward_block(self, items, entries_root="entries"):
        self._append()
        args = type("A", (), {"data_root": self.tmp, "entries_root": entries_root})()
        comp = {"season": "OMS-1", "opened": "2026-12-22T00:00:00Z",
                "closes": "2027-01-21T00:00:00Z", "universe": ["BTCUSDT"]}
        return feed.build_forward_book(comp, args, self.frozen, items)

    ENTRY = {"agent_id": "a", "entry_id": "e1", "symbol": "BTCUSDT",
             "asset_class": "CRYPTO", "side": "LONG",
             "signal": {"type": "cross", "kind": "SMA", "fast": 2, "slow": 3},
             "entry_rule": "next bar open",
             "exit_rule": {"tp_pct": 50.0, "sl_pct": 50.0, "time_stop_bars": 5}}

    def test_the_feed_keeps_the_two_books_apart_and_refuses_to_promote(self):
        # Filed mid-day on 12-22: the 12-23 bar opened after the receipt, so the
        # entry is in the book even though one forward bar yields no closed trade.
        entry = dict(self.ENTRY, submitted_at="2026-12-22T12:00:00Z")
        block = self._forward_block([("entries/OMS-1/a/e1.json", entry)])
        self.assertTrue(block["available"])
        self.assertEqual(block["book"], "FORWARD")
        self.assertEqual(block["appended_days"], [DAY, "2026-12-23"])
        self.assertEqual(block["offset"], {"BTCUSDT": 3})
        self.assertFalse(block["can_promote"])
        self.assertEqual(block["required_resolved"], 30)
        self.assertIn("cannot promote", block["note"])
        self.assertEqual(block["entries_scored"], 1)
        for row in block["leaderboard"]:
            self.assertEqual(row["book"], "FORWARD")

    def test_an_entry_filed_after_the_last_bar_is_counted_not_scored(self):
        # Nothing has printed since the receipt, so the entry cannot have traded
        # forward yet. It must not appear as a row of zeroes, and the three
        # forward counts must add up to the entries handed in.
        entry = dict(self.ENTRY, submitted_at="2026-12-24T06:00:00Z")
        block = self._forward_block([("entries/OMS-1/a/e1.json", entry)])
        self.assertEqual(block["entries_no_bars"], 1)
        self.assertEqual(block["entries_scored"], 0)
        self.assertEqual(block["leaderboard"], [])
        self.assertEqual(block["entries_scored"] + block["entries_unsubmitted"]
                         + block["entries_no_bars"], 1)

    def test_an_entry_without_a_receipt_is_counted_and_not_scored(self):
        block = self._forward_block([("entries/nope/never/committed.json",
                                      dict(self.ENTRY))])
        self.assertEqual(block["entries_unsubmitted"], 1)
        self.assertEqual(block["entries_scored"], 0)
        self.assertEqual(block["leaderboard"], [])

    def test_an_unreadable_git_history_says_so_instead_of_blaming_the_entries(self):
        # A shallow clone yields no receipts at all. Every entry then looks
        # unsubmitted, which would read as "nobody filed before the bars" - the
        # note has to name the real cause.
        self._append()
        real = feed.receipt_ledger.submitted_at_map
        feed.receipt_ledger.submitted_at_map = lambda *a, **k: {}
        self.addCleanup(setattr, feed.receipt_ledger, "submitted_at_map", real)
        args = type("A", (), {"data_root": self.tmp, "entries_root": "entries"})()
        comp = {"season": "OMS-1", "opened": "2026-12-22T00:00:00Z",
                "closes": "2027-01-21T00:00:00Z", "universe": ["BTCUSDT"]}
        block = feed.build_forward_book(comp, args, self.frozen,
                                       [("entries/OMS-1/a/e1.json", dict(self.ENTRY))])
        self.assertEqual(block["entries_unsubmitted"], 1)
        self.assertTrue(block["note"].startswith("No submission receipt could be read"),
                        block["note"])

    def test_a_missing_manifest_reports_unavailable_without_raising(self):
        args = type("A", (), {"data_root": self.tmp, "entries_root": "entries"})()
        comp = {"season": "OMS-1", "opened": "2026-12-22T00:00:00Z",
                "closes": "2027-01-21T00:00:00Z", "universe": ["BTCUSDT"]}
        block = feed.build_forward_book(comp, args, self.frozen, [])
        self.assertFalse(block["available"])
        self.assertIn("in-sample replay", block["note"])


class ReceiptTests(unittest.TestCase):
    """harness.receipts: the submission time comes from the commit that added it."""

    def setUp(self):
        self.repo = tempfile.mkdtemp(prefix="tcf-receipts-")
        self.addCleanup(shutil.rmtree, self.repo, ignore_errors=True)
        self._git("init", "-q")
        self._git("config", "user.email", "t@example.com")
        self._git("config", "user.name", "T")
        os.makedirs(os.path.join(self.repo, "entries", "OMS-1", "a"), exist_ok=True)

    def _git(self, *args, date=None):
        env = dict(os.environ)
        if date:
            env["GIT_COMMITTER_DATE"] = date
            env["GIT_AUTHOR_DATE"] = date
        return subprocess.run(["git", "-C", self.repo] + list(args), env=env,
                              capture_output=True, text=True, check=True).stdout

    def _commit(self, rel, body, date):
        path = os.path.join(self.repo, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(body)
        self._git("add", rel)
        self._git("commit", "-q", "-m", "add " + rel, date=date)

    def test_the_first_add_is_the_receipt_and_a_later_edit_does_not_move_it(self):
        rel = "entries/OMS-1/a/e1.json"
        self._commit(rel, "{}\n", "2026-12-22T10:00:00+00:00")
        self._commit(rel, '{"x": 1}\n', "2026-12-23T10:00:00+00:00")
        got = receipt_ledger.submitted_at_map(self.repo, "entries")
        self.assertEqual(got.get(rel), "2026-12-22T10:00:00Z")

    def test_an_offsets_are_converted_to_utc(self):
        rel = "entries/OMS-1/a/e2.json"
        self._commit(rel, "{}\n", "2026-12-22T05:00:00-05:00")
        got = receipt_ledger.submitted_at_map(self.repo, "entries")
        self.assertEqual(got.get(rel), "2026-12-22T10:00:00Z")

    def test_the_entrys_own_field_wins(self):
        rel = "entries/OMS-1/a/e3.json"
        self._commit(rel, "{}\n", "2026-12-22T10:00:00+00:00")
        receipts = receipt_ledger.submitted_at_map(self.repo, "entries")
        entry = {"submitted_at": "2026-12-20T00:00:00Z"}
        stamp, source = receipt_ledger.receipt(entry, os.path.join(self.repo, rel),
                                               self.repo, receipts)
        self.assertEqual((stamp, source), ("2026-12-20T00:00:00Z", "entry"))

    def test_a_missing_directory_yields_no_receipts(self):
        self.assertEqual(receipt_ledger.submitted_at_map(
            os.path.join(self.repo, "no-such-dir")), {})


class ForwardScoringTests(unittest.TestCase):
    """A rule is only replayed on bars that open after its receipt."""

    def setUp(self):
        self.entry = {"agent_id": "a", "entry_id": "e1", "symbol": "BTCUSDT",
                      "asset_class": "CRYPTO", "side": "LONG",
                      "signal": {"type": "cross", "kind": "SMA", "fast": 2, "slow": 3},
                      "entry_rule": "next bar open",
                      "exit_rule": {"tp_pct": 50.0, "sl_pct": 50.0,
                                    "time_stop_bars": 5}}
        # 20 flat sessions, then a 2/3 SMA cross at bar 17 (2026-12-22): a replay
        # that starts at bar 0 has a trade to make, one that starts at the
        # submission bar does not (only the flat continuation is left).
        days = ["2026-12-05", "2026-12-06", "2026-12-07", "2026-12-08",
                "2026-12-09", "2026-12-10", "2026-12-11", "2026-12-12",
                "2026-12-13", "2026-12-14", "2026-12-15", "2026-12-16",
                "2026-12-17", "2026-12-18", "2026-12-19", "2026-12-20",
                "2026-12-21", "2026-12-22", "2026-12-23", "2026-12-24"]
        self.bars = [_bar(d, 120.0 if i >= 17 else 100.0)
                     for i, d in enumerate(days)]

    def test_no_trade_opens_before_the_submission_bar(self):
        idx = forward.submission_bar_index(self.bars, "2026-12-22T12:00:00Z")
        self.assertEqual(idx, 18)  # the 12-23 bar; 12-22 opened before receipt
        trades = engine.replay(self.entry, self.bars, start_bar=idx)
        self.assertEqual(trades, [])

    def test_a_start_bar_of_zero_would_trade_in_sample(self):
        # The guard is the start index, not the engine: replay from 0 fills.
        trades = engine.replay(self.entry, self.bars, start_bar=0)
        self.assertTrue(trades)


class RealForwardFundingTests(unittest.TestCase):
    """The committed forward appends must reconcile with the frozen snapshots.

    The 2026-12-26 append (cef60ac) wrote BONK/PEPE/SHIB bars without the 00:00
    UTC funding print, so concat_forward refused the whole OMS-1 forward series
    and the feed's forward_leaderboard lost every OMS-1 row. The supplement now
    covers 2026-12-26; this test fails if a future append breaks the join again.
    """

    def test_every_season_forward_series_joins_the_frozen_snapshot(self):
        from harness import scoring
        for season in ("OMS-1", "XM-1", "FUT-1"):
            bars = scoring.load_scored_bars(os.path.join(ROOT, "data"), season)
            try:
                fwd, doc = forward.load_forward_bars(os.path.join(ROOT, "data"), season)
            except forward.ForwardDataError as exc:
                self.fail("%s: %s" % (season, exc))
            if doc is None:
                continue
            supp = forward.load_funding_supplement(os.path.join(ROOT, "data"), season)
            combined, offsets = forward.concat_forward(bars, fwd, funding_doc=supp)
            for symbol, extra in fwd.items():
                self.assertEqual(offsets[symbol], len(bars[symbol]))
                self.assertEqual(len(combined[symbol]), len(bars[symbol]) + len(extra))

    def test_oms1_appended_crypto_bars_carry_funding(self):
        from harness import scoring
        bars = scoring.load_scored_bars(os.path.join(ROOT, "data"), "OMS-1")
        fwd, doc = forward.load_forward_bars(os.path.join(ROOT, "data"), "OMS-1")
        supp = forward.load_funding_supplement(os.path.join(ROOT, "data"), "OMS-1")
        combined, offsets = forward.concat_forward(bars, fwd, funding_doc=supp)
        for symbol in ("BONKUSDT", "PEPEUSDT", "SHIBUSDT", "BTCUSDT", "WIFUSDT"):
            got = combined[symbol][offsets[symbol]:]
            self.assertTrue(got, symbol)
            for bar in got:
                if not bar.get("padded"):
                    self.assertIsNotNone(bar.get("funding_8h_bps"), (symbol, bar["ts"]))


if __name__ == "__main__":
    unittest.main()
