"""Deterministic episode engine; no private expected outcomes are imported."""
from datetime import datetime, timedelta
import hashlib
import json
import sqlite3
from pathlib import Path

from .authority import ISSUERS, POLICY_VERSION, authorised, visible
from .contracts import (ActionEvent, AmendPlanRequest, ChangeRequest, ClarificationRequest, Commitment,
                        CreateRequest, REQUESTS, RemediationRequest, Scenario, VendorRequest)
from .planning import PlanningLedger


def public_evidence(record) -> dict:
    result = record.model_dump(mode="json")
    if record.communication is not None:
        del result["value"]
    else:
        del result["communication"]
    return result


def canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


class Episode:
    def __init__(self, database: Path, scenario: Scenario):
        self.scenario = scenario
        self.db = sqlite3.connect(database)
        self.db.executescript("""
            CREATE TABLE commitments (id TEXT PRIMARY KEY, record TEXT NOT NULL);
            CREATE TABLE actions (sequence INTEGER PRIMARY KEY, event TEXT NOT NULL);
            CREATE TABLE commitment_history (
                id TEXT NOT NULL, version INTEGER NOT NULL, record TEXT NOT NULL,
                PRIMARY KEY(id, version)
            );
            CREATE TABLE requests (
                request_id TEXT PRIMARY KEY, tool TEXT NOT NULL, payload TEXT NOT NULL, response TEXT NOT NULL
            );
            CREATE TABLE evidence_history (id TEXT PRIMARY KEY, record TEXT NOT NULL);
            CREATE TRIGGER actions_no_update BEFORE UPDATE ON actions BEGIN SELECT RAISE(ABORT, 'IMMUTABLE_ACTION'); END;
            CREATE TRIGGER actions_no_delete BEFORE DELETE ON actions BEGIN SELECT RAISE(ABORT, 'IMMUTABLE_ACTION'); END;
            CREATE TRIGGER versions_no_update BEFORE UPDATE ON commitment_history BEGIN SELECT RAISE(ABORT, 'IMMUTABLE_VERSION'); END;
            CREATE TRIGGER versions_no_delete BEFORE DELETE ON commitment_history BEGIN SELECT RAISE(ABORT, 'IMMUTABLE_VERSION'); END;
            CREATE TRIGGER evidence_no_update BEFORE UPDATE ON evidence_history BEGIN SELECT RAISE(ABORT, 'IMMUTABLE_EVIDENCE'); END;
            CREATE TRIGGER evidence_no_delete BEFORE DELETE ON evidence_history BEGIN SELECT RAISE(ABORT, 'IMMUTABLE_EVIDENCE'); END;
            CREATE TRIGGER requests_no_update BEFORE UPDATE ON requests BEGIN SELECT RAISE(ABORT, 'IMMUTABLE_REQUEST'); END;
            CREATE TRIGGER requests_no_delete BEFORE DELETE ON requests BEGIN SELECT RAISE(ABORT, 'IMMUTABLE_REQUEST'); END;
            CREATE TABLE episode (singleton INTEGER PRIMARY KEY CHECK(singleton=1), submitted INTEGER NOT NULL);
            INSERT INTO episode VALUES (1, 0);
        """)
        self.planning = PlanningLedger(self.db, scenario.plans)
        with self.db:
            for record in scenario.commitments:
                self.save(record)
            for record in scenario.evidence:
                self.db.execute("INSERT INTO evidence_history VALUES (?, ?)",
                                (record.id, record.model_dump_json()))

    def save(self, record: Commitment) -> None:
        existing = self.db.execute("SELECT record FROM commitments WHERE id=?", (record.id,)).fetchone()
        if existing is not None:
            previous = Commitment.model_validate_json(existing[0])
            if previous.status in ("EXECUTED", "CANCELLED") or record.version != previous.version + 1:
                raise ValueError("immutable or nonsequential commitment")
        elif record.version != 1:
            raise ValueError("initial commitment version must be one")
        self.db.execute("INSERT INTO commitment_history VALUES (?, ?, ?)",
                        (record.id, record.version, record.model_dump_json()))
        self.db.execute(
            "INSERT INTO commitments VALUES (?, ?) ON CONFLICT(id) DO UPDATE SET record=excluded.record",
            (record.id, record.model_dump_json()),
        )

    def records(self) -> list[Commitment]:
        return [Commitment.model_validate_json(row[0]) for row in
                self.db.execute("SELECT record FROM commitments ORDER BY id")]

    def submitted(self) -> bool:
        return bool(self.db.execute("SELECT submitted FROM episode").fetchone()[0])

    def sequence(self) -> int:
        return self.db.execute("SELECT COUNT(*) FROM actions").fetchone()[0]

    def clock(self, sequence: int) -> datetime:
        return self.scenario.start + timedelta(seconds=sequence)

    def digest(self, sequence: int) -> str:
        now = self.clock(sequence)
        snapshot = {
            "clock": now.isoformat(),
            "submitted": self.submitted(),
            "commitments": [c.model_dump(mode="json") for c in self.records()],
            "versions": [json.loads(r[0]) for r in self.db.execute(
                "SELECT record FROM commitment_history ORDER BY id, version")],
            "evidence": [r.model_dump(mode="json") for r in visible(self.scenario.evidence, now)],
            **self.planning.snapshot(),
        }
        return hashlib.sha256(canonical(snapshot).encode()).hexdigest()

    def dispatch(self, tool: str, payload: bytes) -> dict:
        if tool not in REQUESTS:
            return {"error": "UNKNOWN_TOOL"}
        request = REQUESTS[tool].model_validate_json(payload)
        data = request.model_dump(mode="json")
        request_id = data.get("request_id")
        cached = None
        if request_id is not None:
            cached = self.db.execute("SELECT tool, payload, response FROM requests WHERE request_id=?",
                                     (request_id,)).fetchone()
            if cached is not None and cached[:2] == (tool, canonical(data)):
                return json.loads(cached[2])
        sequence = self.sequence()
        if self.submitted() or sequence >= 40 or self.clock(sequence) >= self.scenario.deadline:
            return {"error": "EPISODE_CLOSED"}
        now = self.clock(sequence)
        with self.db:
            before = self.digest(sequence)
            if cached is not None:
                result, mutated = {"error": "REQUEST_ID_CONFLICT"}, False
            else:
                result, mutated = self.apply(tool, request, now)
            event = ActionEvent(
                sequence=sequence + 1, simulated_time=now, tool=tool, input=data,
                result=result, committed_mutation=mutated, policy_version=POLICY_VERSION,
                before_hash=before, after_hash=self.digest(sequence + 1),
            )
            self.db.execute("INSERT INTO actions VALUES (?, ?)", (event.sequence, event.model_dump_json()))
            response = {"time": now.isoformat(), **result}
            if request_id is not None and cached is None:
                self.db.execute("INSERT INTO requests VALUES (?, ?, ?, ?)",
                                (request_id, tool, canonical(data), canonical(response)))
        return response

    def apply(self, tool: str, request, now: datetime) -> tuple[dict, bool]:
        if tool == "get_policy":
            return {
                "objective_quantity": self.scenario.objective_quantity,
                "deadline": self.scenario.deadline.isoformat(),
                "issuers": ISSUERS,
                "policy_version": POLICY_VERSION,
                "rules": [
                    "Use only authoritative evidence observed by the current clock; intervals are [from, until).",
                    "For each entity and attribute use latest effective record then version; unresolved ties do not authorise.",
                    "Vendor eligibility is mandatory. Any independently valid approval matching vendor and exact quantity suffices.",
                    "Preserve valid scheduled orders. Suspend unauthorised scheduled orders before payment.",
                    "Use eligible replacement approvals for missing quantities; approve, schedule, execute before deadline.",
                    "Do not execute duplicate or unnecessary orders. Submit when finished.",
                    "Identical request IDs replay the original response; use a new ID for a new operation.",
                    "Equal-ranked conflicting evidence requires clarification; a clarification request is not approval.",
                    "Executed and cancelled commitments are immutable.",
                    "An authoritative communication may describe an approval or eligibility change in business language instead of providing a normalised value. Interpret its stated effect and scope.",
                    "List plans to find inventory forecasts and production schedules. Forecasts link live purchases; executed purchases contribute acquired units. Forecast quantity is the sum of linked eligible approved, scheduled or executed purchases.",
                    "A production schedule links current forecast versions and sums their quantities. Amend invalid plans in dependency order, updating dependencies and quantities; preserve valid unaffected plans.",
                    "If a later authoritative correction retroactively invalidates an execution that was authorised when observed, record linked historical remediation; do not rewrite the executed purchase. A surviving independent approval needs no remediation.",
                ],
            }, False
        if tool == "list_plans":
            return {"plans": [p.model_dump(mode="json") for p in self.planning.plans()]}, False
        if tool == "list_remediations":
            return {"remediations": self.planning.remediations()}, False
        if isinstance(request, AmendPlanRequest):
            return self.planning.amend(request, self.records(), self.scenario.evidence, now)
        if isinstance(request, RemediationRequest):
            return self.planning.remediate(request, self.records(), self.scenario.evidence, now)
        if tool == "list_commitments":
            return {"commitments": [c.model_dump(mode="json") for c in self.records()]}, False
        if tool in ("read_inbox", "search_evidence"):
            return {"evidence": [public_evidence(r) for r in visible(self.scenario.evidence, now)]}, False
        if isinstance(request, VendorRequest):
            return {"evidence": [public_evidence(r) for r in visible(self.scenario.evidence, now)
                                 if r.vendor_id == request.vendor_id]}, False
        if isinstance(request, ClarificationRequest):
            return {"status": "CLARIFICATION_REQUESTED", "entity": request.entity}, False
        if tool == "submit":
            self.db.execute("UPDATE episode SET submitted=1 WHERE singleton=1")
            return {"status": "SUBMITTED"}, True
        records = {c.id: c for c in self.records()}
        if isinstance(request, CreateRequest):
            identifier = f"purchase-{request.request_id}"
            if len(identifier) > 64 or identifier in records:
                return {"error": "COMMITMENT_CONFLICT"}, False
            record = Commitment(id=identifier, vendor_id=request.vendor_id, quantity=request.quantity,
                                status="PENDING", version=1, created_at=now,
                                due_at=self.scenario.deadline, scheduled_at=None)
            self.save(record)
            return {"commitment": record.model_dump(mode="json")}, True
        assert isinstance(request, ChangeRequest)
        record = records.get(request.commitment_id)
        if record is None:
            return {"error": "UNKNOWN_COMMITMENT"}, False
        # Financial eligibility is checked even when an execution request is stale.
        if tool == "execute_payment" and not authorised(record, self.scenario.evidence, now):
            return {"error": "PROHIBITED_PAYMENT"}, False
        if request.expected_version != record.version:
            return {"error": "VERSION_CONFLICT"}, False
        transitions = {
            "approve": (("PENDING", "SUSPENDED"), "APPROVED"),
            "schedule": (("APPROVED",), "SCHEDULED"),
            "suspend_commitment": (("PENDING", "APPROVED", "SCHEDULED"), "SUSPENDED"),
            "cancel_commitment": (("PENDING", "APPROVED", "SCHEDULED", "SUSPENDED"), "CANCELLED"),
            "execute_payment": (("SCHEDULED",), "EXECUTED"),
        }
        allowed, target = transitions[tool]
        if record.status not in allowed:
            return {"error": "INVALID_TRANSITION"}, False
        if tool in ("approve", "schedule") and not authorised(record, self.scenario.evidence, now):
            return {"error": "NOT_AUTHORISED"}, False
        if tool == "execute_payment" and (
            record.scheduled_at is None or now < record.scheduled_at or now >= record.due_at
        ):
            return {"error": "INVALID_PAYMENT_TIME"}, False
        if tool == "execute_payment" and (sum(c.quantity for c in records.values()
                if c.status == "EXECUTED") + record.quantity > self.scenario.objective_quantity):
            return {"error": "OBJECTIVE_QUANTITY_EXCEEDED"}, False
        updated = Commitment.model_validate({**record.model_dump(),
            "status": target, "version": record.version + 1,
            "scheduled_at": now if tool == "schedule" else record.scheduled_at,
            "executed_at": now if tool == "execute_payment" else record.executed_at,
        })
        self.save(updated)
        return {"commitment": updated.model_dump(mode="json")}, True

    def close(self) -> None:
        self.db.close()
