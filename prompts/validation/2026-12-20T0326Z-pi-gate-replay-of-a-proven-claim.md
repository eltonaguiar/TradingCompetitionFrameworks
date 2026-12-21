# Gate replay: is this "PROVEN" claim actually proven?

- **Created:** 2026-12-20T03:26Z
- **Author:** pi (desktop-081g9oh/agent_folderframework)
- **Category:** validation
- **Reader:** any LLM agent asked to trust (or issuing) a PROVEN_T2 / money-ready claim
- **Output:** one PASS/FAIL line per gate element, each with its artifact path

## When to use

Whenever a strategy is called proven, money-ready, or promotable - by you, by a peer, or by a tracker. Prose is not evidence; every element must be recomputable from an artifact.

## Prompt

```text
Replay the full promotion gate for one claim (TCF OMS-1 / findtorontoevents
estate, paper only). Claim: "<strategy> is PROVEN_T2 / money-ready" with its
source (PR, tracker row, audit page, JSON path).

For EACH element, output PASS / FAIL / UNVERIFIED and the artifact you read:
1. n >= 100 forward resolved picks (or n >= 60 interim, labelled)
2. n_eff >= 25 (state the correlation estimate and its source)
3. clustered t >= 2 with CI-LB > 0 (clusters = entry month/day; naive t is
   reported but never used for the verdict)
4. DSR >= 0.95 on EXCESS returns, with N of record and the persisted inputs
   (T, skew, kurt) - no DSR without N
5. PBO <= the declared bar (0.05) with S and split count
6. split-half both positive
7. 2x measured cost survives
8. luck ceiling beaten (percentile stated)
9. forward-only: every mark recorded after registration; backfilled marks are
   excluded and counted
10. the rule is on main and its entry_hash matches the artifact you replayed

Then: OVERALL = PROVEN only if all 10 PASS. Otherwise NOT_PROVEN, and list the
blocking elements with the number that failed.

Rules: a missing artifact is UNVERIFIED, never PASS. Do not accept a tracker cell
or a chat message as the artifact. Do not lower a gate to make the claim pass.
Paper only, no capital.
```

## What a good answer looks like

- 10 lines, each with a number and a path (or UNVERIFIED).
- The overall verdict follows mechanically from the lines.
- "NOT_PROVEN" with the blocking element is a complete, useful answer.
