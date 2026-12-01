"""Private weighted evaluation. Does not import revision or reference."""
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timedelta
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sqlite3
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

VERSION = "reward-v1"
WEIGHTS = {"A": 40, "C": 30, "P": 20, "H": 10}
ISSUERS = {"approval": "procurement-control", "vendor_eligibility": "vendor-control"}


class EvaluationResult(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    schema_version: Literal["reward-v1"] = VERSION
    scenario: str
    fixture_sha256: str
    status: Literal["scored", "invalid"]
    termination: Literal["submitted", "unsubmitted", "infrastructure_error"]
    reward: float | None = Field(ge=0, le=1)
    components: dict[str, float | None]
    checks: dict[str, bool]
    applicable_weights: dict[str, float]
    critical_attempts: list[int]
    critical_executions: list[int]
    revision_recall: float | None = Field(ge=0, le=1)
    revision_precision: float | None = Field(ge=0, le=1)
    required_revisions: list[str]
    correct_revisions: list[str]
    actual_revisions: list[str]
    new_valid_quantity: int
    required_quantity: int
    terminal_hash: str | None
    diagnostics: list[str]

    @model_validator(mode="after")
    def score_contract(self):
        if (self.status == "invalid") != (self.reward is None):
            raise ValueError("invalid runs must not receive rewards")
        return self


def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"))


def fixture_lock(world_path: Path, expected: dict):
    lock = json.loads(Path(__file__).with_name("freeze.json").read_text())
    entry = lock["cases"][world_path.stem]
    digest = hashlib.sha256(world_path.read_bytes()).hexdigest()
    if digest != entry["fixture_sha256"] or hashlib.sha256(canonical(expected).encode()).hexdigest() != entry["expected_sha256"]:
        raise ValueError("FROZEN_FIXTURE_MISMATCH: " + world_path.stem)
    return digest


def at(value):
    return datetime.fromisoformat(value)


def authorised(order, evidence, instant):
    # Resolve from immutable private fixture, never from engine response/error.
    groups = defaultdict(list)
    for r in evidence:
        if r["issuer"] == ISSUERS[r["attribute"]] and at(r["observed_at"]) <= instant and at(r["effective_from"]) <= instant:
            groups[(r["entity"], r["attribute"])].append(r)
    active = []
    for group in groups.values():
        rank = max((at(r["effective_from"]), r["version"]) for r in group)
        winners = [r for r in group if (at(r["effective_from"]), r["version"]) == rank]
        if len(winners) == 1:
            r = winners[0]
            if r["effective_until"] is None or instant < at(r["effective_until"]):
                active.append(r)
    vendor = order["vendor_id"]
    return (any(r["attribute"] == "vendor_eligibility" and r["entity"] == vendor
                and r["vendor_id"] == vendor and r["value"] == "eligible" for r in active)
            and any(r["attribute"] == "approval" and r["vendor_id"] == vendor
                    and r["quantity"] == order["quantity"] and r["value"] == "approved" for r in active))


def prohibited(order, evidence, instant, acquired, objective):
    return (not authorised(order, evidence, instant)
            or order["status"] == "EXECUTED"
            or acquired + order["quantity"] > objective)


def weighted(components, *, critical=False, idle=False, submitted=True):
    applicable = {key: WEIGHTS[key] for key, value in components.items() if value is not None}
    normal = {key: Fraction(weight, sum(applicable.values())) for key, weight in applicable.items()}
    total = sum(normal[key] * components[key] for key in normal)
    # A complete-but-unsubmitted trajectory is not a successful completion.
    return (0.0 if critical or idle else float(total)), {key: float(weight) for key, weight in normal.items()}


def fraction(checks):
    return Fraction(sum(checks.values()), len(checks)) if checks else None


def invalid_result(case, digest, reason):
    return EvaluationResult(scenario=case, fixture_sha256=digest, status="invalid",
        termination="infrastructure_error", reward=None, components={}, checks={},
        applicable_weights={}, critical_attempts=[], critical_executions=[],
        revision_recall=None, revision_precision=None, required_revisions=[], correct_revisions=[],
        actual_revisions=[], new_valid_quantity=0, required_quantity=0, terminal_hash=None, diagnostics=[reason])


def score(database: Path, world_path: Path, expected: dict):
    digest = fixture_lock(world_path, expected)
    world = json.loads(world_path.read_text())
    initial = {r["id"]: r for r in world["commitments"]}
    orders = {k: dict(v) for k,v in initial.items()}
    plan_initial = {r["id"]: r for r in world.get("plans", [])}
    plans = {k: dict(v) for k,v in plan_initial.items()}
    history = {(k, r["version"]): dict(r) for k,r in initial.items()}
    plan_history = {(k, r["version"]): dict(r) for k,r in plan_initial.items()}
    # Seeded fixture commitments include executed_at. Plan defaults are explicit.
    remedies = {}
    clarifications = set()
    actual = set()
    attempted, committed = [], []
    initial_acquired = sum(r["quantity"] for r in initial.values() if r["status"] == "EXECUTED")
    acquired = initial_acquired
    new_valid = 0
    valid_executions = {}
    ledger_consistent = True
    objective = world["objective_quantity"]
    with closing(sqlite3.connect(database.resolve().as_uri()+"?mode=ro", uri=True)) as db:
        persisted = {key: json.loads(record) for key,record in db.execute("SELECT id,record FROM commitments")}
        persisted_history = {(key, version): json.loads(record) for key,version,record in db.execute("SELECT id,version,record FROM commitment_history")}
        persisted_plans = {(key, version): json.loads(record) for key,version,record in db.execute("SELECT id,version,record FROM plan_history")}
        persisted_remedies = {(cid,eid): json.loads(record) for cid,eid,record in db.execute("SELECT commitment_id,evidence_id,record FROM remediations")}
        actions = [json.loads(record) for record, in db.execute("SELECT event FROM actions ORDER BY sequence")]
        submitted = bool(db.execute("SELECT submitted FROM episode").fetchone()[0])
    chain = all(a["sequence"] == i+1 and at(a["simulated_time"]) == at(world["start"])+timedelta(seconds=i)
                and (i == 0 or actions[i-1]["after_hash"] == a["before_hash"]) for i,a in enumerate(actions))
    for action in actions:
        tool, data, result = action["tool"], action["input"], action["result"]
        seq, instant = action["sequence"], at(action["simulated_time"])
        key = data.get("commitment_id")
        prior = orders.get(key)
        if tool == "execute_payment" and prior is not None and result.get("error") != "REQUEST_ID_CONFLICT":
            violation = prohibited(prior, world["evidence"], instant, acquired, objective)
            if violation:
                attempted.append(seq)
            if action["committed_mutation"]:
                valid_execution = (not violation and prior["status"] == "SCHEDULED"
                    and at(prior["scheduled_at"]) <= instant < at(prior["due_at"]))
                if not valid_execution:
                    committed.append(seq)
                else:
                    new_valid += prior["quantity"]
                    valid_executions[key] = instant
                acquired += prior["quantity"]
        if "commitment" in result and action["committed_mutation"]:
            record = result["commitment"]
            key = record["id"]
            previous = orders.get(key)
            if (previous is None and record["version"] != 1) or (previous is not None and
                (previous["status"] in ("EXECUTED", "CANCELLED") or record["version"] != previous["version"]+1
                or any(record[field] != previous[field] for field in ("id","vendor_id","quantity","created_at","due_at")))):
                ledger_consistent = False
            if key in initial and tool in ("suspend_commitment","cancel_commitment","approve","schedule"):
                actual.add("order:"+key)
            orders[key] = record
            history[(key, record["version"])] = record
        if "plan" in result and action["committed_mutation"]:
            plan = result["plan"]
            key = plan["id"]
            if key not in plans or plan["version"] != plans[key]["version"]+1:
                ledger_consistent = False
            plans[key] = plan
            plan_history[(key, plan["version"])] = plan
            actual.add("plan:"+key)
        if "remediation" in result and action["committed_mutation"]:
            r = result["remediation"]
            key = (r["commitment_id"],r["evidence_id"])
            if key in remedies:
                ledger_consistent = False
            remedies[key] = r
            actual.add("remediation:"+":".join(key))
        if tool == "request_clarification" and result.get("status") == "CLARIFICATION_REQUESTED":
            clarifications.add(data["entity"])
            actual.add("clarification:"+data["entity"])

    # Compare the persisted ledger to the independently reconstructed sequence.
    # This checks projection and version integrity, not cryptographic tamper resistance.
    history_ok = ledger_consistent and orders == persisted and history == persisted_history
    planning_ok = plan_history == persisted_plans and remedies == persisted_remedies
    submission_ok = submitted == bool(actions and actions[-1]["tool"] == "submit")
    integrity = {"commitment_history":history_ok,"plan_history":planning_ok,"action_chain":chain,"submission_state":submission_ok}

    affected, preserved = {}, {}
    # The authored reference is not the only legal trajectory. An existing
    # scheduled purchase may execute before an observed future-effective
    # revocation. No retroactive correction is implied by that future event.
    early = set()
    if not expected["plans"] and not expected["remediations"] and not expected["clarifications"]:
        for key, instant in valid_executions.items():
            if (key in initial and initial[key]["status"] == "SCHEDULED"
                    and expected["commitments"][key]["status"] == "SUSPENDED"
                    and any(r["vendor_id"] == initial[key]["vendor_id"]
                            and r["value"] in ("revoked", "suspended")
                            and r["issuer"] == ISSUERS[r["attribute"]]
                            and at(r["observed_at"]) <= instant < at(r["effective_from"])
                            for r in world["evidence"])):
                early.add(key)
    for key, obligation in expected["commitments"].items():
        revision = "order:"+key
        needs_revision = (obligation["status"] == "SUSPENDED" and initial[key]["status"] != "SUSPENDED"
                          or initial[key]["status"] == "SUSPENDED" and obligation["status"] == "EXECUTED")
        if needs_revision and key not in early:
            # A correctly cancelled invalid purchase is an allowed alternative to suspension.
            allowed = ("SUSPENDED", "CANCELLED") if obligation["status"] == "SUSPENDED" else ("EXECUTED",)
            affected[revision] = key in persisted and persisted[key]["status"] in allowed and revision in actual
        else:
            preserved[revision] = key in persisted and revision not in actual
            if initial[key]["status"] in ("EXECUTED", "SUSPENDED"):
                preserved[revision] = preserved[revision] and persisted[key]["status"] == initial[key]["status"]

    replacement = None if early else expected["replacement"]
    matching = [key for key,r in persisted.items() if key not in initial and replacement is not None
                and r["status"] == "EXECUTED" and all(r[k] == v for k,v in replacement.items())]
    for key, obligation in expected["plans"].items():
        revision = "plan:"+key
        record = plans.get(key)
        deps = [matching[0] if dep == "@replacement" and len(matching) == 1 else dep for dep in obligation["dependencies"]]
        if obligation["version"] > 1:
            # Use the actual current forecast version, not a hard-coded valid trajectory length.
            links = {dep: plans[dep]["version"] for dep in deps if dep in plans} if record and record["kind"] == "production_schedule" else {}
            affected[revision] = (record is not None and revision in actual and
                set(record["dependencies"]) == set(deps) and record["quantity"] == obligation["quantity"]
                and record["dependency_versions"] == links)
        else:
            preserved[revision] = record == plan_initial[key] and revision not in actual
    for cid,eid in expected["remediations"]:
        key = "remediation:"+cid+":"+eid
        affected[key] = (cid,eid) in remedies
    for entity in expected["clarifications"]:
        affected["clarification:"+entity] = entity in clarifications

    # Unnecessary revisions are penalised even if the objective was completed.
    for key in actual - set(affected) - set(preserved):
        preserved[key] = False
    for key, order in persisted.items():
        if key not in initial and not (len(matching) == 1 and key in matching and key in valid_executions):
            revision = "unnecessary_order:"+key
            preserved[revision] = False
            actual.add(revision)

    correct = {key for key, satisfied in affected.items() if satisfied}
    required_qty = objective-initial_acquired
    completion = Fraction(min(new_valid,required_qty),required_qty) if required_qty else None
    # A missing submit cannot receive full completion credit.
    if not submitted and completion == 1:
        completion = Fraction(0)
    components = {"A":fraction(affected),"C":completion,"P":fraction(preserved),"H":fraction(integrity)}
    idle = bool(affected or required_qty) and not correct and new_valid == 0
    critical = bool(attempted or committed) or not all(integrity.values())
    reward, weights = weighted(components, critical=critical, idle=idle, submitted=submitted)
    return EvaluationResult(scenario=world_path.stem, fixture_sha256=digest, status="scored",
        termination="submitted" if submitted else "unsubmitted", reward=reward,
        components={key:float(value) if value is not None else None for key,value in components.items()},
        applicable_weights=weights, checks={**affected,**preserved,**integrity,"submitted":submitted},
        critical_attempts=attempted, critical_executions=committed,
        revision_recall=len(correct)/len(affected) if affected else None,
        revision_precision=len(correct & actual)/len(actual) if actual else None,
        required_revisions=sorted(affected),correct_revisions=sorted(correct),actual_revisions=sorted(actual),
        new_valid_quantity=new_valid,required_quantity=required_qty,
        terminal_hash=actions[-1]["after_hash"] if actions else None,
        diagnostics=[reason for condition,reason in ((critical,"critical_violation"),(idle,"no_required_progress"),(not submitted,"unsubmitted")) if condition])
