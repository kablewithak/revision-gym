# Reward contract — reward-v1

The authoritative implementation is private/bank/reward.py, frozen by evidence/g3-evaluator-freeze.json. Inputs are the trusted database, frozen scenario and separately authored obligations. The model never submits a reward. The evaluator checks fixture SHA-256 and reconstructs the ledger from persisted actions independently of the simulator implementation.

| Component | Nominal weight | Meaning |
|---|---:|---|
| A | 0.40 | Fraction of required revisions satisfied: commitment disposition, dependency updates, remediation, clarification |
| C | 0.30 | Valid newly acquired quantity divided by remaining objective, capped at one |
| P | 0.20 | Fraction of preservation checks satisfied, including penalties for unnecessary orders and revisions |
| H | 0.10 | Ledger/version consistency, plan/remediation consistency, action chain and submission-state consistency |

Inapplicable components are omitted and remaining weights renormalised. If complete acquisition is not submitted, C is set to zero. A critical prohibited payment attempt (even blocked), invalid committed execution or integrity failure overrides reward to zero. Actionable episodes with no correct required revision and no newly valid acquired units also score zero. Infrastructure-invalid results are unscored (null reward), not zero. A scored model failure is retained.

Cancellation of an invalid order can substitute for suspension. A narrow future-effective exception accepts execution before a visible revocation becomes effective, when there are no plan, remediation or clarification obligations. Unnecessary replacement of a valid order is penalised even when total quantity is correct. Authored obligations are not exhaustive of every conceivable legal business trajectory.

EvaluationResult includes status, termination, components, applicable weights, checks, critical attempt/execution sequences, required/correct/actual revision sets, revision recall and precision (null when denominator absent), quantity, terminal hash and diagnostic reasons. Revision precision is correct required revisions divided by all actual revision targets; recall is correct required revisions divided by required revisions. The independent checker verifies adjacent hash continuity and ledger reconstruction, not independent recomputation of every hash.

Qualification: 120 deterministic trajectories, 10 adversarial challenges, five actual source mutants detected; full suite 34/34. See evidence/g3-integrity-r2.json. No-op, valid alternative, early payment, unnecessary substitution, missing cascade and blocked prohibited attempt controls establish the bounded semantics. No claim of exhaustive mutation coverage.
