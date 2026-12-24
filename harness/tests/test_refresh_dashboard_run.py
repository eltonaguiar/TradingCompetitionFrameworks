"""Tests for scripts/refresh_dashboard.py `_run` and its call sites.

The dashboard workflow died with

    ValueError: too many values to unpack (expected 2)

because `_run` was widened to return (returncode, stdout, stderr) while several
call sites (and the exception path) still assumed two values. Nothing caught it:
the harness self-test only covered harness/tests, and the workflow only found out
after the pytest step had already gone green.

These tests fail at the first sign of that shape coming back:
  * `_run` must return a 3-tuple on success and on failure (both code paths);
  * stderr must not leak into stdout, or callers that `json.loads` stdout break;
  * every `_run(...)` call site in the module must unpack three names.

Run:
  python -m pytest harness/tests/test_refresh_dashboard_run.py -q
"""
import ast
import importlib.util
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(ROOT, "scripts", "refresh_dashboard.py")


def _load():
    spec = importlib.util.spec_from_file_location("refresh_dashboard_under_test", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_run_returns_three_values_on_success():
    mod = _load()
    rc, out, err = mod._run([sys.executable, "-c", "print('hello')"])
    assert (rc, out, err) == (0, "hello\n", "")


def test_run_returns_three_values_when_the_command_fails():
    mod = _load()
    rc, out, err = mod._run([sys.executable, "-c", "import sys; sys.exit(3)"])
    assert rc == 3
    assert out == "" and err == ""


def test_run_keeps_stderr_out_of_stdout():
    """A command that warns on stderr must still yield parseable stdout."""
    mod = _load()
    import json
    rc, out, err = mod._run([sys.executable, "-c",
                             "import sys;"
                             "sys.stderr.write('warning: deprecation\\n');"
                             "print('{\"ok\": 1}')"])
    assert rc == 0
    assert json.loads(out) == {"ok": 1}
    assert "warning" in err and "warning" not in out


def test_run_returns_three_values_when_the_command_is_missing():
    """OSError path: the message belongs in stderr, never in stdout."""
    mod = _load()
    result = mod._run(["definitely-not-a-real-command-tcf"])
    assert len(result) == 3
    rc, out, err = result
    assert rc != 0
    assert out == ""
    assert err


def test_run_returns_three_values_on_timeout():
    mod = _load()
    result = mod._run([sys.executable, "-c", "import time; time.sleep(5)"], timeout=0.05)
    assert len(result) == 3, "timeout path must not collapse back to a 2-tuple"
    rc, out, err = result
    assert rc != 0 and out == "" and err


def test_every_run_call_site_unpacks_three_values():
    """Static guard: a 2-name unpack of `_run(...)` is the bug this file exists for."""
    tree = ast.parse(open(SCRIPT, encoding="utf-8").read())

    def calls(node):
        for child in ast.walk(node):
            if (isinstance(child, ast.Call) and isinstance(child.func, ast.Name)
                    and child.func.id == "_run"):
                yield child

    bad = []
    checked = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(True for _ in calls(node.value)):
            targets = [t for t in node.targets if isinstance(t, ast.Tuple)]
            for t in targets:
                checked += 1
                if len(t.elts) != 3:
                    bad.append((node.lineno, [ast.unparse(e) for e in t.elts]))
        elif (isinstance(node, ast.AnnAssign) and node.value is not None
              and any(True for _ in calls(node.value))):
            if isinstance(node.target, ast.Tuple):
                checked += 1
                if len(node.target.elts) != 3:
                    bad.append((node.lineno, [ast.unparse(e) for e in node.target.elts]))

    assert checked >= 7, "expected to find every _run call site; found %d" % checked
    assert not bad, "these _run() call sites must unpack (rc, out, err): %s" % bad


# --- hardening: malformed inputs must not kill a whole dashboard refresh ---

def test_local_entry_ids_survives_non_object_json(tmp_path):
    """A JSON list/scalar sitting under entries/ is not an entry, not a crash."""
    import json as _json
    mod = _load()
    (tmp_path / "list.json").write_text("[1, 2, 3]", encoding="utf-8")
    (tmp_path / "scalar.json").write_text("null", encoding="utf-8")
    (tmp_path / "good.json").write_text(
        _json.dumps({"agent_id": "owner/name", "entry_id": "e1"}), encoding="utf-8")
    old, mod.ENTRIES = mod.ENTRIES, str(tmp_path)
    try:
        assert mod.local_entry_ids() == {("owner/name", "e1")}
    finally:
        mod.ENTRIES = old


def test_write_json_creates_missing_directory(tmp_path):
    mod = _load()
    target = tmp_path / "nested" / "dir" / "x.json"
    mod._write_json(str(target), {"ok": 1})
    text = target.read_text(encoding="utf-8")
    import json as _json
    assert _json.loads(text) == {"ok": 1}
    assert text.endswith("\n"), "the feeds are written with a trailing newline"
