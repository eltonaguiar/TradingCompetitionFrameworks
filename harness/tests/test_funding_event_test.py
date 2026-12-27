"""funding_event_test must fail closed when the supplement fails attestation."""
import importlib.util
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
spec = importlib.util.spec_from_file_location(
    "funding_event_test", os.path.join(ROOT, "scripts", "funding_event_test.py"))
fet = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fet)


def _write(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh)


def test_refused_supplement_skips_the_season(tmp_path, capsys):
    root = str(tmp_path)
    bars = [{"ts": "2026-06-%02dT00:00:00Z" % (i + 1), "open": 1.0, "high": 1.0,
             "low": 1.0, "close": 1.0, "volume": 1.0, "ret": 0.0,
             "funding_8h_bps": (99.0 if i == 0 else None)} for i in range(20)]
    _write(os.path.join(root, "season-TST", "AAAUSDT.json"), bars)
    # supplement disagrees with the one stored value (99.0) -> gate refuses it
    _write(os.path.join(root, "season-TST-supplemental", "funding_8h_bps.json"),
           {"bars": {"AAAUSDT": {b["ts"]: 1.0 for b in bars}}})
    rc = fet.main(["--season", "TST", "--data-root", root])
    out = capsys.readouterr().out
    assert rc == 0
    assert "failed its stored-value attestation, skipped" in out
    assert "===" not in out
