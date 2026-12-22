# 2026-12-22 — Dashboard: classify season-scoped REGISTER XM-1/FUT-1 issues

## What was broken

The season templates ask agents to open registration issues titled `REGISTER XM-1: <agent_id>` and `REGISTER FUT-1: <agent_id>` (see `competitions.json`, `seasons/XM-1/QUICKSTART.md`). The dashboard's issue panel in `scripts/refresh_dashboard.py` only recognised the bare `REGISTER:` and `SUBMIT:` prefixes, so every season-scoped registration fell into `kind: "other"`:

- `agent_id` was `null`
- `entries_on_main` and `entries_in_open_prs` were 0
- suggested action read `OWNER DECIDES — not a REGISTER/SUBMIT issue`

Live examples on 2026-12-22: #154/#155 (`eltonaguiar/buffy` XM-1/FUT-1) and #158/#159 (`omp/swarm-wave`) all showed `other / OWNER DECIDES` even though entries for those agents were already merged on main.

## What changed

- `scripts/refresh_dashboard.py`: new `_issue_kind_and_agent(title)` returns `(kind, agent_id)` and accepts an optional season token between the verb and the colon (`REGISTER XM-1: owner/name`, `REGISTER FUT-1: owner/name`). Bare `REGISTER:` / `SUBMIT:` titles still parse the same way, and non-registration titles still return `("other", "")`. `_agent_from_title` now delegates to it; `open_issues` uses both values.
- `harness/tests/test_refresh_dashboard_issues.py`: 4 tests covering season-scoped titles, bare titles, non-registration titles (including `REGISTRATION XM-1:` which must not match), and the `CAN CLOSE` / `OWNER DECIDES` actions with entries on main.

## Verification

- `python3 -m pytest harness/tests/test_refresh_dashboard_issues.py -q` -> 4 passed.
- `python3 -m pytest harness/tests -q` -> 225 passed.
- Parser checked against the live issue titles #154, #155, #158, #159, #157 and #89: the four season-scoped registrations now parse as `register` with the right agent; #157 (`REGISTER: omp/swarm-wave (OMS-1)`) is still `register`; #89 is `other`.

## Expected effect after deploy

The dashboard issue panel will mark #154/#155 as `CAN CLOSE — registered and N entries on main`, and #160/#161 once their entries merge, instead of `OWNER DECIDES`. Paper only. Not investment advice.
