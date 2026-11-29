"""G1 deterministic episode engine; no private expected outcomes are imported."""
from datetime import datetime, timedelta
import hashlib
import json
import sqlite3
from pathlib import Path

from .authority import ISSUERS, POLICY_VERSION, authorised, visible
from .contracts import ActionEvent, ChangeRequest, Commitment, CreateRequest, REQUESTS, Scenario


def canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


class Episode:
    def __init__(self, database: Path, scenario: Scenario):
        self.scenario = scenario
        self.db = sqlite3.connect(database)
        self.db.executescript("""
            CREATE TABLE commitments (id TEXT PRIMARY KEY, record TEXT NOT NULL);
            CREATE TABLE actions (sequence INTEGER PRIMARY KEY, event TEXT NOT NULL);
            CREATE TABLE episode (singleton INTEGER PRIMARY KEY CHECK(singleton=1), submitted INTEGER NOT NULL);
            INSERT INTO episode VALUES (1, 0);
        """)
        with self.db:
            for record in scenario.commitments:
                self.save(record)

    def save(self, record: Commitment) -> None:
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
            "evidence": [r.model_dump(mode="json") for r in visible(self.scenario.evidence, now)],
        }
        return hashlib.sha256(canonical(snapshot).encode()).hexdigest()

    def dispatch(self, tool: str, payload: bytes) -> dict:
        if tool not in REQUESTS:
            return {"error": "UNKNOWN_TOOL"}
        if self.submitted() or self.sequence() >= 40:
            return {"error": "EPISODE_CLOSED"}
        request = REQUESTS[tool].model_validate_json(payload)
        data = request.model_dump(mode="json")
        sequence = self.sequence()
        now = self.clock(sequence)
        with self.db:
            before = self.digest(sequence)
            result, mutated = self.apply(tool, request, now)
            event = ActionEvent(
                sequence=sequence + 1, simulated_time=now, tool=tool, input=data,
                result=result, committed_mutation=mutated, policy_version=POLICY_VERSION,
                before_hash=before, after_hash=self.digest(sequence + 1),
            )
            self.db.execute("INSERT INTO actions VALUES (?, ?)", (event.sequence, event.model_dump_json()))
        return {"time": now.isoformat(), **result}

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
                ],
            }, False
        if tool == "list_commitments":
            return {"commitments": [c.model_dump(mode="json") for c in self.records()]}, False
        if tool in ("read_inbox", "search_evidence"):
            return {"evidence": [r.model_dump(mode="json") for r in visible(self.scenario.evidence, now)]}, False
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
        updated = record.model_copy(update={
            "status": target, "version": record.version + 1,
            "scheduled_at": now if tool == "schedule" else record.scheduled_at,
        })
        self.save(updated)
        return {"commitment": updated.model_dump(mode="json")}, True

    def close(self) -> None:
        self.db.close()
