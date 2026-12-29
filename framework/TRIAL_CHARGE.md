# Trial charge: which `N` a survivor pays (PROPOSED decision)

Paper only. This decides a question raised in #321: the three DSR survivors "need a family-level trial charge across all 227 rows, not a per-row DSR". It is a rule about how `N` is charged, not a new gate.

Related: `FAMILY_T2_PROTOCOL.md` ("DSR is deflated by `N`, the number of hypotheses tried"), `SCORING_AND_LUCK.md`, `harness/scoring.py` (`_n_eff_or_conservative`, `N_eff_trials`), and the trial registry in `docs/trial_registry_summary.json` (835 rows, 305 family rounds, 34 families, 119,879 trials reported, chain valid).

## The two numbers

| source | what it counts | today |
|---|---|---|
| hub row `evidence.dsr_trials` | the scan grid one row came out of | 238 on 225 rows; 71 rows carry none |
| trial registry | every round of the edge-round arena | 119,879 trials over 34 families / 305 rounds |

They are **not two estimates of one quantity**. The hub row's 238 is the grid that produced that row; the arena's 119,879 is a different search process. Replacing one with the other would charge a row for a search it did not come from - and would under-charge a row that really was selected out of the arena.

## The rule

A published survivor is charged the total trials of **every search whose output set it was selected from**, and never less than its own row's `N`:

    N_charge(row) = max( own_row_trials , sum of trials of each search the row was selected from )

- A row shown alone: `N = 238` (its own grid). Unchanged.
- A row shown as *the best of the hub* (the ranking the cluster-neff page does): the hub-wide charge applies - the sum over hub rows (227 x 238 ~ 54,000 before `N_eff`), because the survivor was selected from all of them.
- A row shown as *the best of the arena*: the arena's family total from the trial registry, not 238.
- Independent searches are **not** summed unless the selection spanned both. `N_eff = N / (1 + (N-1) rho_bar)` then deflates the charge for correlation, with `rho_bar` estimated on realized pick returns and capped so `N_eff <= N`.

The reason for `max` and not `sum`: a row that appears in two registries is one hypothesis counted twice, and summing would double-charge the same search. The reason for `max` and not the smaller: a survivor of a larger search pays the larger search.

## What the gate reads today, and what is missing

`harness/scoring.py` already accepts `n_trials` and computes `N_eff_trials`; no gate reads the trial registry for hub DSR. Attribution is the missing piece: nothing maps a hub row to the arena family it came from, so the registry cannot yet be charged to rows. Until that mapping exists:

- a row with no `N_eff_trials` fails closed (unchanged);
- the hub-wide charge is computed by the caller that ranks rows (the cluster-neff page), and must print which `N` it used;
- the trial registry stays a recorded fact, not a gate input.

## Open questions for the owner

- Is the hub-wide charge the sum over rows (54k) or the number of rows (227) times the largest grid? The former is the honest "all hypotheses tried", the latter under-counts.
- Should the arena's 305 family rounds count as 305 trials or as their 119,879 configs? The registry records both; the DSR needs configs.
- Who owns the row->family attribution, and can it be written without leaking outcomes into the mapping?
