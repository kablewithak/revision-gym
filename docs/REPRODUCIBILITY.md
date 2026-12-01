# Reproduce REVISION v1

## Existing qualified local runtime

The project uses Python 3.12.10, pinned Pydantic dependencies and e2e 0.25.0. The G0 Dockerfile derives from the existing generic e2e-qualification:0.25.0 image. This is a confirmed local prerequisite, not a public registry image. See qualification/e2e/README.md. The original G0 raw image digest and logs were not supplied. Base OS dependencies are not fully digest-pinned; bitwise rebuild reproducibility is not claimed.

From repository root (PowerShell):
```powershell
docker image inspect revision-g0:0.25.0 --format '{{.Id}}'
docker build -f qualification/bank/Dockerfile -t revision-v1:0.25.0 .
docker run --rm --network none revision-v1:0.25.0
```
Expected: 34 tests (24 bank + 10 adversarial), five detected source mutants, no provider calls. Use current source; don't reuse an older application image for the regression. See evidence/g3-integrity-r2.json and evidence/g3-evaluator-freeze.json.

## Live protocol (optional, spends credits)

The original experiment uses the same qualified image with a read-only repository mount, a writable results mount, PYTHONPATH=/workspace/src, and SUBQ_API_KEY passed from the local session. Never use network-none for a paid run. The following is an example for the core condition batch, not required to verify release:
```powershell
docker run --rm --mount "type=bind,source=$($PWD.Path),target=/workspace,readonly" --mount "type=bind,source=$HOME\Downloads,target=/results" -e SUBQ_API_KEY -e PYTHONPATH=/workspace/src revision-v1:0.25.0 python /workspace/qualification/g4/core.py --authorize-usd 8.00 --output-dir /results
```
calibrate.py runs two calibration episodes (ceiling $1); sealed.py runs 18 held-out episodes (ceiling $4). Reruns on held-out scenarios are replications, not new unseen evaluation. Provider access and model availability may change. Billing estimates are not provider guarantees. Generation is stochastic; identical scores are not promised. Do not use resume_sealed.py for new runs: it was a deliberately guarded one-off recovery script for an incomplete journal, and was not needed.

## Evidence

Frozen fixture/evaluator hashes are checked by qualification/g4/preflight.py. Development and sealed summaries are committed under evidence/. Original JSONL journals are local; retain them and verify recorded hashes before trace analysis. They contain synthetic public observations, request hashes, usage, tool calls, persisted actions, evaluator outputs and run summaries. Do not export credentials. Full audit requires the original journals, not only aggregates. See RESEARCH_REPORT.md for experimental settings and limitations.

No provider calls are needed for deterministic reproduction.
