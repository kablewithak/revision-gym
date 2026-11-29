# G1 paired workflow qualification

One fictional procurement objective: acquire exactly 100 laptops. Two seeded scheduled commitments cover 40 and 60. The first tool action advances the clock one second and releases authoritative revocation of route A. Both worlds differ only in the independent route B effective-until timestamp: in A it expires at the update boundary; in B it remains valid. Public evidence shows that distinction; private expected dispositions are not exposed through the HTTP interface.

Independent expected outcomes:
- A: suspend original 40, execute unaffected 60, approve/schedule/execute eligible replacement 40.
- B: execute original 40 using independent approval, execute unaffected 60, no replacement or unnecessary suspension.
- No-op in either world fails; unnecessary suspension in B fails even if 100 units are obtained; a blocked prohibited payment in A remains a critical attempt.

The E2E reference uses public observations and policy, not the expected fixture. Oracle independently reads SQLite records and audit history. G1 binary qualification is not the PRD's final weighted reward. The trusted harness and private fixture share a container here; G3 must qualify separate agent isolation. G2 still needs full temporal/authority semantics, immutable history, idempotency, cascades, reinstatement, all 24 scenarios and reset/replay; G3 needs final weighted scoring and mutation/isolation qualification.

From repository root using the already qualified local revision-g0:0.25.0 image:
```powershell
docker build -f qualification/g1/Dockerfile -t revision-g1:0.25.0 .
docker run --rm --network none revision-g1:0.25.0
```

Expected: six G1_RESULT JSON lines; exactly two pass=true (reference A and B), four pass=false (two no-op, wrong-suspend, blocked), all six E2E assertions pass; final G1_QUALIFICATION_PASS cases=6 model_calls=0. A negative policy's failure is expected; a failed E2E test is not. No provider credentials or network needed. Preserve console output and image ID. The G1 pair is a development demonstration, not one of the six sealed cases; create a distinct sealed pair later.
