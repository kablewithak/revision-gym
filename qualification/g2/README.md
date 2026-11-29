# G2 slice 1 — engine invariants

G1 qualified six local trajectories; PR #2 records the supplied runner summary and last negative result. G2 adds append-only action/evidence/version/request tables, exact idempotent mutation response replay, conflict handling, terminal immutability, cancellation, clarification requests, scoped vendor observations, UTC/scenario integrity, deterministic evidence ordering, a bounded episode deadline and prevention of excess completion.

## Build provenance correction

The 29 November 2026 G2 run reported `REPLAY_RESPONSE_MISMATCH`: the retry advanced simulated time from 00:00:02 to 00:00:03. Its runner reported `world-a reference` and `G1_QUALIFICATION_FAILURE`, consistent with stale G1 code despite the G2 test being present. The current GitHub engine already includes exact cached response replay. The G2 Dockerfile now derives from the generic qualified G0 runtime and copies the engine, private fixtures and shared runner from the current checkout; it no longer inherits the mutable G1 application image. A build-time policy version assertion prevents an older engine from silently qualifying. A distinct tag identifies the corrected packaging. Root cause is inferred from the supplied trace and source inspection; local revalidation is required.

```powershell
docker build -f qualification/g1/Dockerfile -t revision-g1:0.25.0-g2-regression .
docker run --rm --network none revision-g1:0.25.0-g2-regression
docker build -f qualification/g2/Dockerfile -t revision-g2-engine:0.25.0-r2 .
docker run --rm --network none revision-g2-engine:0.25.0-r2 python test_authority.py
docker run --rm --network none revision-g2-engine:0.25.0-r2
```

Expected on current source: existing G1 six cases pass; build prints the current engine policy version; six pure authority checks pass; two G2 engine trajectories pass with eight audit actions each, four request entries, four commitment versions, all eight append-only guards; final G2_ENGINE_QUALIFICATION_PASS cases=2 model_calls=0. A retry with identical request ID returns the original response without an additional action/time increment; a changed payload conflicts and is logged without mutation. Replays remain available after submit; other tools close. The runner retains fresh databases per case. G2 does not claim private isolation, cryptographic tamper resistance or replay equivalence yet; later qualification covers these. SQLite triggers protect normal DML, not a privileged database administrator. Full scenario bank, dependencies, retroactive remediation, independent reference/alternate policies and G3 reward remain open.
