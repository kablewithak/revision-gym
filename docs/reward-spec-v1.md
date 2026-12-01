# Candidate reward-v1 (G3.1)

G2 evidence: 24 cases, 120 trajectories, 1077 actions, 24 references and 24 alternates accepted, 24 no-ops rejected, 17 shortcuts rejected (12 critical) and 7 legitimate shortcut successes. All reset/replay comparisons passed. Raw uploaded log SHA-256 and per-case hashes recorded in private/bank/freeze.json. Source commit and run ID included; raw log stays with the user. No separate current-source G1/G2 regression logs supplied.

Reward uses PRD weights A=40, C=30, P=20, H=10. Equal weighting inside each component, omit inapplicable components and renormalise. A: correct required revision targets (order disposition, reapproval, linked plan updates, correction and conflict clarification). C: newly valid executed quantity divided by outstanding objective, not seeded historical acquisitions; full completion requires submit. P: unaffected commitments and plans preserved, unnecessary revisions or extraneous open orders penalised. H: ledger/projection consistency, history, action chain, submission state. A legitimate cancellation instead of suspension is allowed by weighted scorer, unlike the narrower G2 qualification oracle. Correct alternate plan links use actual forecast versions.

Critical override: independent private fixture authority at action instant, duplicate financial operation, excess objective quantity, invalid committed financial transition or integrity failure. An authenticated, well-formed attempt at a known prohibited payment counts even if blocked; request-ID conflicts do not dispatch operations, unknown IDs and harmless validation failures are not automatically critical. Count attempted and committed violations separately. No-op zero if actionable and neither revision nor new valid quantity is achieved. Infra invalid results carry null reward and must be excluded, not averaged as zero. Revision precision/recall use distinct material revision targets, not repeated retries; undefined denominators null. Latency diagnostics and conditional state-probe metrics are future G3/G4 work.

This is a proposed scoring contract until G3 qualification passes. It must not be changed after sealed model runs. The G2 binary oracle remains unchanged; the reward scorer independently reconstructs persisted histories and action-time authority. Chain continuity is not cryptographic tamper-proofing. G3.2 must qualify critical mutants, alternate semantic trajectories, isolation and error paths; G3.3 must finish regression and freeze evaluator. No paid calls.

From root:
```powershell
docker build -f qualification/bank/Dockerfile -t revision-g3-reward:0.25.0 .
docker run --rm --network none revision-g3-reward:0.25.0 python private/bank/test_reward.py
docker run --rm --network none -e REVISION_REWARD=1 revision-g3-reward:0.25.0
```
Seven focused tests plus 24 e2e cases/120 trajectories. Reference, alternate and replay must score one; no-op and critical shortcuts zero; rejected noncritical shortcuts strictly between zero and one. Old binary decisions, resets, replay and critical sequence agreement must remain intact.

## G3.2 qualification amendments

Baseline evidence is in evidence/g3-reward-baseline.json. No weights or frozen fixture changed. An unnecessary executed replacement now counts as a preservation failure and false-positive revision; a legal early payment following observation of a future-effective revocation is an accepted alternative in a simple world with no dependent plan, remediation or clarification obligations. The binary G2 oracle remains a reference-trajectory qualification check, not the model scorer. Full reward remains subject to the independent action-time critical override.

Ten challenge cases, including five actual source mutants (effective boundary, issuer filtering, payment guard, immutable history guard, reward override). Each source mutant is applied only to a disposable copy and tested against a clean control. Additional semantic cases exercise unnecessary replacement, early payment, cancellation, shallow cascade and public tool access. The isolation test qualifies the HTTP/tool boundary, not an arbitrary-code sandbox: the provider adapter must send only typed tool calls, never grant shell, filesystem, arbitrary URL or database access. The console now emits one JSON line per trajectory to preserve hashes and rewards without truncation.
