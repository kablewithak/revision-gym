# G2 slice 1 — engine invariants

G1 qualified six local trajectories; PR #2 records the supplied runner summary and last negative result. G2 adds append-only action/evidence/version/request tables, exact idempotent mutation response replay, conflict handling, terminal immutability, cancellation, clarification requests, scoped vendor observations, UTC/scenario integrity, deterministic evidence ordering, a bounded episode deadline and prevention of excess completion.

Build the G1 image again from this branch so its Python source and shared runner are current, then derive the G2 image:

```powershell
docker build -f qualification/g1/Dockerfile -t revision-g1:0.25.0 .
docker run --rm --network none revision-g1:0.25.0
docker build -f qualification/g2/Dockerfile -t revision-g2-engine:0.25.0 .
docker run --rm --network none revision-g2-engine:0.25.0 python test_authority.py
docker run --rm --network none revision-g2-engine:0.25.0
```

Expected: existing G1 six cases pass; six pure authority checks pass; two G2 engine trajectories pass with eight audit actions each, four request entries, four commitment versions, all eight append-only guards; final G2_ENGINE_QUALIFICATION_PASS cases=2 model_calls=0. A retry with identical request ID returns the original response without an additional action/time increment; a changed payload conflicts and is logged without mutation. Replays remain available after submit; other tools close. The runner retains fresh databases per case. G2 does not claim private isolation, cryptographic tamper resistance or replay equivalence yet; later qualification covers these. SQLite triggers protect normal DML, not a privileged database administrator. Full scenario bank, dependencies, retroactive remediation, independent reference/alternate policies and G3 reward remain open.
