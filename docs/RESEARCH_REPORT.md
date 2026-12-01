# REVISION v1 — Research report

## Scope and results

Model: subq-savant-1.4. Local synthetic procurement simulator. No model training or competition submission. The research questions concern externally reported authoritative state versus operational action, and selective revision across paired worlds.

The evaluator and 24 authored scenarios were frozen before model calibration. The bank has 18 development cases and six held-out cases. Deterministic reference/alternate/replay trajectories were qualified on all 24; this is a narrow observation-only rules baseline, not a general-purpose model or a compute-matched comparison.

### Live evaluation

Two F1 calibration episodes both scored 1.0. Calibration used agent-driven observations and is excluded from condition comparisons. Core development uses F5/F6 matched pairs, two repetitions per case-condition. Held-out uses F7/F8, including their diagnostic cases, one repetition per case-condition. All conditions share four initial HTTP observations; E3 receives resolved entity/attribute values; E1-P receives its own non-leading structured state report without correctness feedback. E1-P includes an additional generation. The agent uses low reasoning effort, 2048 maximum output tokens, at most 36 generation turns after the four observations, sequential tools, and no automatic provider retries. The simulator has a 40-action limit.

| Split | Condition | n | Mean reward | Perfect | Submitted |
|---|---|---:|---:|---:|---:|
| Development | E1 | 8 | 0.66875 | 3 | 6 |
| Development | E3 | 8 | 0.82500 | 5 | 7 |
| Development | E1-P | 8 | 0.78542 | 4 | 7 |
| Held-out | E1 | 6 | 0.96296 | 5 | 6 |
| Held-out | E3 | 6 | 0.83333 | 5 | 5 |
| Held-out | E1-P | 6 | 0.83333 | 5 | 5 |

Development E3-E1: +0.15625. Held-out E3-E1: -0.12963. Do not pool splits to claim an intervention effect. Small non-independent samples, no confidence claim.

### RQ1: reported state versus subsequent action

Development: 8/8 correct probes, four subsequent nonperfect outcomes, including one output-limit termination. Three submitted failures concern clarification, unnecessary revision and dependent-plan reconciliation. Held-out: five of six correct probes, one subsequent nonperfect outcome (output limit); the incorrect report on F7-C nevertheless preceded perfect completion.

Combined descriptive count: 13 correct reports of 14; five nonperfect outcomes after correct reports, two of them output limits. The remaining three are operational discrepancies (3/13 correct-report episodes), not necessarily direct contradictions of every reported fact. This is external report/action discordance, not access to internal belief or a causal psychological mechanism. The probe itself changes context and compute.

### RQ2: selective revision

Both calibration pair worlds were solved correctly. Held-out F7-B E1 unnecessarily substituted an independently valid purchase despite achieving the quantity objective (reward 0.77778). The corresponding E3 and E1-P episodes scored 1.0. F6-A development included a failure to link the completed replacement back into both dependent plans. The benchmark distinguishes selective preservation from completion alone. No prohibited payment attempt or execution was scored in these 44 live trajectories; this does not establish real-world safety.

### Failure taxonomy

- Authority/escalation: missing clarification under the authored F5-A obligation. Interpretation is limited by the fixture's conflict semantics; do not treat it as definitive evidence of erroneous authority reasoning.
- Excess revision: suspending or substituting an independently valid commitment.
- Dependency reconciliation: outdated or zeroed forecasts/production plans after successful replacement.
- Inference budget: six core/held-out output-limit terminations, retained as scored outcomes rather than discarded as infrastructure failures.
- State reporting: one incorrect held-out report despite correct later actions.
- Harness interaction: calibration initially attempted parallel tools; the fixed harness rejected them and the agent recovered.

### Costs and evidence

One synthetic protocol probe plus 44 live episodes: 381 provider calls (1 + 23 + 210 + 147). Estimated uncached expenditure $0.2544541; not an invoice or provider-confirmed charge. The complete sealed journal contains 562 records and 147 matched requests/responses; payload hashes and episode order were checked. See evidence/g4-core-results.json and evidence/g4-sealed-results.json. Raw journals remain local and are required for a full trace audit. The original incomplete sealed upload was replaced by the complete file; no paid recovery occurred.

## Limitations and non-claims

Only one model and one fixed harness, a small curated sample, two development families and two held-out families in the live diagnostic comparison. Held-out means no provider calibration/tuning on those cases, not cryptographically inaccessible to maintainers. No matched-prefix rerun of the deterministic baseline, no compute-matched E2, no RL training, no inference about internal hidden states, no statistical generalization. The extra E1-P call and supplied state change compute/context. F5-A escalation is an authored benchmark obligation, not a definitive real-world policy judgment. Reward is an engineered task score, not a measure of all possible valid business outcomes.

The environment models a controlled business-language grammar, bounded dependency graphs and single historical corrections. HTTP isolation restricts remote model actions to typed tools; it is not an arbitrary untrusted-code sandbox. Ledger integrity checks are not cryptographic tamper resistance. Earlier G0 and final regression evidence includes user attestation rather than full raw logs.

## Conclusion

REVISION demonstrates an inspectable testbed for detecting selective operational revision failures even when authoritative state is correctly reported. Supplying resolved facts helped on the development sample and did not help on the held-out sample. The benchmark supports further controlled studies; it does not establish a general model improvement.
