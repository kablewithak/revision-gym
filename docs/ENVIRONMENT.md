# Environment card — REVISION v1

Purpose: measure operational revision after changes in observed authoritative evidence. Synthetic procurement only; no live financial transactions, user data or external business tools.

## World and interface

A fresh episode uses a private versioned JSON fixture and transactional SQLite database. Public HTTP binds to loopback and accepts only the 17 named Pydantic request contracts in src/revision/contracts.py. The policy, evidence, commitments, plans and remediation are read through public tools. Each accepted new action consumes one simulated second, starting at the fixture clock; a replay of an identical mutation request returns the cached response. The episode closes at submission, 40 actions or the deadline. No agent-provided rewards or private fixture endpoints.

Authority is scoped by entity, attribute, issuer, effective interval, observation time, version, vendor and exact quantity. Latest effective time then version wins; ties fail closed. Vendor eligibility is mandatory. A surviving independent approval can preserve an order. Executed and cancelled records are immutable. Historical corrections append remediation rather than rewriting execution. Inventory forecasts link purchases; production schedules bind forecast versions.

## Bank

24 cases, eight families (direct supersession, implicit communications, retroactive correction, future-effective change, authority conflict, cascade, selective alternative, reinstatement). F1–F6 development, F7–F8 held-out. Each family has a pair and diagnostic. The manifest and fixture/obligation hashes are in private/bank. The model sees public observations only, not scenario names, expected obligations, scorer or future evidence. Maintainers can inspect held-out files; this is experimental separation, not cryptographic secrecy.

## Boundary and limits

The model chooses typed actions; the trusted harness handles HTTP, provider requests, reset and grading. No model shell, arbitrary code, network tools or filesystem access. The trusted harness and database live locally; this is not an arbitrary-code security sandbox. The provider receives synthetic public observations. The key is supplied via SUBQ_API_KEY and excluded from service subprocess environments; never commit keys or raw personal data.

The benchmark covers bounded two-level plans, controlled implicit phrases and single historical corrections, not general enterprise planning. Versions, request IDs, audit events and projections provide inspectable integrity, not cryptographic tamper resistance. See RESEARCH_REPORT.md for measured results and limitations.
