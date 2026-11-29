# G2.2 — dependency cascades and historical correction

The four diagnostic worlds are qualification fixtures, not the frozen 24-episode bank. Two paired cascade worlds differ only in the validity of independent approval B. The retroactive pair shifts the revocation observation to t=2 and effective time to t=0; the purchase is legitimately executed at t=1 under then-observed evidence. The two worlds differ in whether independent approval B covered that execution. Later correction requires a linked remediation only if historical authority is lost.

The public plan ledger uses inventory forecasts over purchase identities and production schedules over forecast versions. The agent must amend each affected level explicitly; executing a still-valid order does not invalidate a forecast merely because the order version changes. The model is deliberately two levels for this slice; deeper graphs, nonnumeric schedules, multiple interacting corrections and final reward are not claimed.

Independent oracle checks current state, version history and real actions. The E2E driver is a fixture-specific reference/negative qualification policy, not the final same-observation rules baseline. Four reference runs should pass, two intentionally incomplete policies should fail despite meeting 100-unit procurement objective. G1 and G2.1 regressions remain required; G2.3 will qualify the full bank and deterministic resets.

Build from repository root: docker build -f qualification/g2-dependencies/Dockerfile -t revision-g2-dependencies:0.25.0 .
Run: docker run --rm --network none revision-g2-dependencies:0.25.0

Expected: G2_DEPENDENCY_QUALIFICATION_PASS cases=6 model_calls=0. No paid services or network at runtime. All images copy application source from the current checkout rather than inherit prior application tags.
