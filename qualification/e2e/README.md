# G0: typed transport and persisted-outcome qualification

This is a deliberately bounded qualification spike, not the G1 domain implementation. The existing generic E2E 0.25.0 image from the SWE-Futures runtime qualification supplies the Node executable and installed dependencies; no application code is shared. The Python stage uses 3.12.10 and pinned Pydantic dependencies. The derivative image is not qualified until the commands below pass on the local Docker daemon.

From the REVISION repository root in PowerShell:

```powershell
docker image inspect e2e-qualification:0.25.0 --format '{{.Id}}'
docker build -t revision-g0:0.25.0 qualification/e2e
docker run --rm --network none revision-g0:0.25.0 ./node_modules/.bin/e2e list
docker run --rm --network none revision-g0:0.25.0
docker run --rm --network none -e MUTANT=1 revision-g0:0.25.0
```

Expected evidence: discovery lists exactly one test. Healthy execution exits 0 and reports one pass; the public API receipt and independently queried SQLite row both contain quantity 40. The same test against the mutant exits 1 with `PERSISTENCE_CONTRACT_MISMATCH` and persisted quantity 41. The receipt is unchanged. Both runs reject a boolean quantity. An infrastructure, discovery, validation, startup or unrelated failure is not an accepted mutant kill.

Each run starts a real loopback HTTP service and creates a fresh SQLite database. The test queries the persisted state through a read-only inspector, not through the service response. Runtime networking is disabled; no external models, credentials or paid dependencies. Image build requires network for the Python base and system/Python dependencies. Record the source and derived image IDs, versions, test output and exit codes in the qualification receipt. The Docker base tag and system dependencies are not digest-locked yet; capture the observed image ID. The prior E2E dependencies are reused from the installed local image, not re-resolved.

Out of scope: full temporal semantics, policy authority, idempotency, private evaluator isolation and reward. G1–G3 qualify those contracts separately.
