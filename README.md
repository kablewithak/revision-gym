# REVISION
A reproducible RL gym for evaluating temporal belief revision, dependency-aware planning and reliable tool-using agents.

Standalone local research; no HackerRank submission dependency.

- G0: merged following user-attested local qualification ([PR #1](https://github.com/kablewithak/revision-gym/pull/1)); raw logs and image digest were not supplied.
- G1: qualified six trajectories with zero model calls ([PR #2](https://github.com/kablewithak/revision-gym/pull/2)).
- G2: engine invariants qualified ([PR #3](https://github.com/kablewithak/revision-gym/pull/3)); dependency/remediation qualified ([PR #4](https://github.com/kablewithak/revision-gym/pull/4)); 24/24 bank and reset/replay qualification passed ([PR #5](https://github.com/kablewithak/revision-gym/pull/5)); observed fixture and obligation hashes locked in private/bank/freeze.json. G3: qualified reward and adversarial checks (34/34), final regression user-attested pass; evaluator locked in evidence/g3-evaluator-freeze.json. G4–G5: open. No model results or research claims.

See [G0](qualification/e2e/README.md) and [G1](qualification/g1/README.md).

See [G2 engine qualification](qualification/g2/README.md).

See [candidate bank qualification](qualification/bank/README.md).
