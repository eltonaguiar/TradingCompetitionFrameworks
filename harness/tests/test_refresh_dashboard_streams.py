"""refresh_dashboard._run must not mix stderr into JSON stdout.

`gh` prints human-readable hints on stderr (e.g. "hint: if you need to wait for this
pull request to be reviewed..."), and refresh_dashboard parses stdout of `gh ... --json`
as JSON. Merging stderr made json.loads fail with "Extra data" on 2026-12-23.

Run: python -m pytest harness/tests/test_refresh_dashboard_streams.py -q
"""
import importlib.util
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _load(name):
    path = os.path.join(ROOT, "scripts", name)
    spec = importlib.util.spec_from_file_location(name[:-3], path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_run_keeps_stderr_out_of_returned_stdout():
    mod = _load("refresh_dashboard.py")
    rc, out = mod._run([sys.executable, "-c",
                         "import sys; print('{\"files\": []}'); sys.stderr.write('hint: noisy')"])
    assert rc == 0
    assert out.strip() == '{"files": []}'
    assert json.loads(out) == {"files": []}


def test_run_includes_stderr_on_failure():
    mod = _load("refresh_dashboard.py")
    rc, out = mod._run([sys.executable, "-c",
                         "import sys; sys.stderr.write('boom: bad thing'); sys.exit(2)"])
    assert rc == 2
    assert "boom: bad thing" in out


def test_run_can_merge_stderr_on_request():
    mod = _load("refresh_dashboard.py")
    rc, out = mod._run([sys.executable, "-c",
                         "import sys; print('out'); sys.stderr.write('err')"], merge_stderr=True)
    assert rc == 0
    assert "out" in out and "err" in out


def test_open_prs_parses_gh_json_when_gh_prints_a_hint_on_stderr(monkeypatch):
    mod = _load("refresh_dashboard.py")
    real_run = mod._run

    def fake_run(cmd, cwd=mod.ROOT, timeout=120, merge_stderr=False):
        if cmd[:3] == ["gh", "pr", "list"]:
            return 0, '[{"number": 1, "title": "t", "headRefName": "b", "url": "u"}]'
        if cmd[:3] == ["gh", "pr", "view"]:
            # stdout is JSON, stderr is the gh hint - must not leak into the parse
            code = ("import sys; sys.stdout.write('{\"files\": [{\"path\": \"entries/OMS-1/x__y/e.json\"}]}'); "
                    "sys.stderr.write('hint: if you need to wait for this pull request to be reviewed, "
                    "use this instead of polling:\\n')")
            return real_run([sys.executable, "-c", code], merge_stderr=merge_stderr)
        if cmd[:2] == ["gh", "api"]:
            return 0, '{"agent_id": "x/y", "entry_id": "e", "symbol": "BTCUSDT"}'
        return 0, ""

    monkeypatch.setattr(mod, "_run", fake_run)
    rows = mod.open_prs([])
    assert rows and rows[0]["number"] == 1
    assert rows[0]["entries"][0]["path"] == "entries/OMS-1/x__y/e.json"
