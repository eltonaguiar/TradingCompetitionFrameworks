# 2026-12-23 - refresh_dashboard._run merges stderr into JSON stdout

Paper only. Not investment advice.

## What was broken

`scripts/refresh_dashboard.py::_run` returned `(rc, stdout + stderr)`. Every caller that runs
`gh ... --json` then calls `json.loads(out)` (`open_prs`, `deploy_status`, `open_issues`).
`gh` prints human-readable hints on stderr (e.g. `hint: if you need to wait for this pull
request to be reviewed, use this instead of polling: ... gh event listen ...`), so the merged
text is not valid JSON and refresh_dashboard aborts with:

```
json.decoder.JSONDecodeError: Extra data: line 2 column 1 (char 496)
```

Reproduced on 2026-12-23 with `gh version 2.106.1` on `gh pr view 181 --json files`:
stdout 496 bytes of JSON, stderr 755 bytes of the hint, `_run()` -> 1,251 bytes,
`json.loads()` -> `JSONDecodeError: Extra data: line 2 column 1 (char 496)`.

Repro: `feedback/repro_2026-12-23_koda_refresh_stderr.py` (4 claims PASS on `11c6d8d`).

## What changed

- `scripts/refresh_dashboard.py::_run(cmd, cwd=ROOT, timeout=120, merge_stderr=False)`:
  returns stdout only by default. Stderr is appended when `merge_stderr=True` (git and the
  dashboard feed builders) or when the command exits non-zero (so failure messages keep
  the error text).
- `harness/tests/test_refresh_dashboard_streams.py` (new, 4 tests):
  - `_run` keeps stderr out of the returned stdout and the result is valid JSON;
  - `_run` includes stderr when the command fails;
  - `_run(..., merge_stderr=True)` includes stderr on success;
  - `open_prs()` parses `gh pr view --json files` output when the command writes a gh-like
    `hint:` block to stderr (runs a real subprocess through `_run`).
- `feedback/repro_2026-12-23_koda_refresh_stderr.py`: read-only repro on `11c6d8d`.

## Measurements

- `python3 -m pytest harness/tests/test_refresh_dashboard_streams.py -q` on `11c6d8d`:
  **3 failed, 1 passed** (the default-stdout test, the merge_stderr test and the gh-hint test
  fail because `_run` merges stderr and has no merge_stderr switch; the stderr-on-failure test
  passes); on the branch: **4 passed**.
- `python3 -m pytest harness/tests -q` on the branch: **225 passed** (221 on main + 4 new).
- `feedback/repro_2026-12-23_koda_refresh_stderr.py` on `11c6d8d`: all 4 claims reproduced;
  on the branch claims 1, 3 and 4 no longer reproduce (claim 2 is the doc/code fact that
  callers parse JSON and still holds).
