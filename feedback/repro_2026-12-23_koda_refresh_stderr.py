#!/usr/bin/env python3
"""Read-only repro for the refresh_dashboard._run stderr-merge bug on main.

Run from the repo root:  python3 feedback/repro_2026-12-23_koda_refresh_stderr.py

Claims checked:
 1. scripts/refresh_dashboard.py::_run returns stdout + stderr concatenated.
 2. Callers parse that text with json.loads (gh pr list / gh pr view / gh issue list).
 3. With a command whose stdout is JSON and whose stderr carries a hint (as `gh` does),
    _run's return value is not valid JSON: json.loads raises "Extra data".
 4. On main, _run has no merge_stderr switch and always merges stderr.
"""
import importlib.util
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAILS = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("  | " + detail if detail else ""))
    if not ok:
        FAILS.append(name)


def load_mod():
    path = os.path.join(ROOT, "scripts", "refresh_dashboard.py")
    spec = importlib.util.spec_from_file_location("refresh_dashboard_repro", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod, open(path, encoding="utf-8").read()


def main():
    mod, src = load_mod()

    # Claim 1: _run merges stdout and stderr
    old = 'return p.returncode, (p.stdout or "") + (p.stderr or "")'
    check("claim 1: _run returns stdout + stderr concatenated", old in src,
          "exact line present: %s" % (old in src))

    # Claim 2: callers json.loads the returned text
    loads = [ln.strip() for ln in src.splitlines() if "json.loads(" in ln]
    check("claim 2: refresh_dashboard parses _run output with json.loads", len(loads) >= 4,
          "%d json.loads call(s): %s" % (len(loads), loads[:2]))

    # Claim 3: JSON on stdout + hint on stderr -> json.loads fails
    rc, out = mod._run([
        sys.executable, "-c",
        "import sys; sys.stdout.write('{\"files\": []}\\n'); "
        "sys.stderr.write('hint: if you need to wait for this pull request to be reviewed, "
        "use this instead of polling:\\n')",
    ])
    err = None
    try:
        json.loads(out)
    except ValueError as exc:
        err = exc
    check("claim 3: JSON stdout + stderr hint fails json.loads with Extra data",
          rc == 0 and err is not None and "Extra data" in str(err),
          "rc=%s error=%s: %s" % (rc, type(err).__name__ if err else None, err))

    # Claim 4: no way to ask _run not to merge stderr
    import inspect
    params = list(inspect.signature(mod._run).parameters)
    check("claim 4: _run has no merge_stderr switch on main",
          "merge_stderr" not in params, "params=%s" % params)

    print()
    if FAILS:
        print("RESULT: %d claim(s) did NOT reproduce: %s" % (len(FAILS), FAILS))
        return 1
    print("RESULT: all claims reproduced.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
