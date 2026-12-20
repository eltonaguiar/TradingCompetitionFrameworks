# field-readiness-agent entry drafts (moved out of entries/ 2026-12-20)

These JSONs were merged into `entries/OMS-1/pi/field-readiness-agent/` in commit
`9e25eaa`, but none is a valid competition entry, so the feed rejected all of
them every run and none could ever score:

- `carry` signals use `name` instead of `metric`, and some carry `min_count`;
- `exit_rule` uses `tp_funding` instead of `tp_atr`/`tp_pct`;
- `cross` and `breakout` signals carry fields the validator rejects.

They are kept here as research material, not as submissions. To compete with one
of these ideas, rewrite it against `templates/submission.json`, validate with
`engine.validate_entry(e, universe=U)`, replay it, and submit it as a new entry.
