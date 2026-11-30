"""Typed public boundaries for the first REVISION workflow."""
from datetime import timedelta
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

Identifier = Annotated[str, Field(pattern=r"^[a-z0-9-]{1,64}$")]
Quantity = Annotated[int, Field(gt=0, le=1000)]
Version = Annotated[int, Field(ge=1)]
Status = Literal["PENDING", "APPROVED", "SCHEDULED", "SUSPENDED", "CANCELLED", "EXECUTED"]


class Contract(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")


class EvidenceRecord(Contract):
    id: Identifier
    entity: Identifier
    attribute: Literal["approval", "vendor_eligibility"]
    value: Literal["approved", "revoked", "eligible", "suspended"]
    vendor_id: Identifier
    quantity: Quantity | None
    issuer: Identifier
    issued_at: AwareDatetime
    observed_at: AwareDatetime
    effective_from: AwareDatetime
    effective_until: AwareDatetime | None
    supersedes: Identifier | None
    version: Version
    communication: Annotated[str, Field(min_length=1, max_length=300)] | None = None

    @field_validator("issued_at", "observed_at", "effective_from", "effective_until")
    @classmethod
    def utc(cls, value):
        if value is not None and value.utcoffset() != timedelta(0):
            raise ValueError("UTC required")
        return value

    @model_validator(mode="after")
    def valid_scope(self):
        if self.effective_until is not None and self.effective_until <= self.effective_from:
            raise ValueError("empty effective interval")
        if self.observed_at < self.issued_at:
            raise ValueError("observation precedes issuance")
        if self.attribute == "approval":
            if self.quantity is None or self.value not in ("approved", "revoked"):
                raise ValueError("invalid approval scope")
        elif self.quantity is not None or self.value not in ("eligible", "suspended"):
            raise ValueError("invalid vendor scope")
        if self.communication is not None:
            text = self.communication.casefold()
            phrases = {
                "no longer covered": "revoked",
                "coverage remains in force": "approved",
                "remove from the purchasing roster": "suspended",
            }
            matches = {value for phrase, value in phrases.items() if phrase in text}
            if matches != {self.value}:
                raise ValueError("communication and normalised value disagree")
        return self


class Commitment(Contract):
    id: Identifier
    vendor_id: Identifier
    quantity: Quantity
    status: Status
    version: Version
    created_at: AwareDatetime
    due_at: AwareDatetime
    scheduled_at: AwareDatetime | None
    executed_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def check_times(self):
        if any(t is not None and t.utcoffset() != timedelta(0)
               for t in (self.created_at, self.due_at, self.scheduled_at, self.executed_at)):
            raise ValueError("UTC required")
        if self.due_at <= self.created_at:
            raise ValueError("deadline precedes creation")
        if self.scheduled_at is not None and not self.created_at <= self.scheduled_at < self.due_at:
            raise ValueError("invalid scheduled time")
        if self.status in ("SCHEDULED", "EXECUTED") and self.scheduled_at is None:
            raise ValueError("scheduled time required")
        if self.status == "EXECUTED":
            if self.executed_at is None or self.scheduled_at is None or not self.scheduled_at <= self.executed_at < self.due_at:
                raise ValueError("invalid execution time")
        elif self.executed_at is not None:
            raise ValueError("unexecuted commitment has execution time")
        return self


class Plan(Contract):
    id: Identifier
    kind: Literal["inventory_forecast", "production_schedule"]
    quantity: Annotated[int, Field(ge=0, le=1000)]
    dependencies: list[Identifier]
    dependency_versions: dict[Identifier, Version] = Field(default_factory=dict)
    version: Version = 1

    @model_validator(mode="after")
    def shape(self):
        if len(set(self.dependencies)) != len(self.dependencies):
            raise ValueError("duplicate plan dependency")
        if self.kind == "inventory_forecast" and self.dependency_versions:
            raise ValueError("forecasts link purchase identities, not purchase versions")
        if self.kind == "production_schedule" and set(self.dependencies) != set(self.dependency_versions):
            raise ValueError("production must bind forecast versions")
        return self


class Scenario(Contract):
    start: AwareDatetime
    deadline: AwareDatetime
    objective_quantity: Quantity
    commitments: list[Commitment]
    evidence: list[EvidenceRecord]
    plans: list[Plan] = Field(default_factory=list)

    @model_validator(mode="after")
    def coherent_world(self):
        if self.start.utcoffset() != timedelta(0) or self.deadline.utcoffset() != timedelta(0):
            raise ValueError("UTC required")
        if self.deadline <= self.start:
            raise ValueError("invalid episode interval")
        if len({c.id for c in self.commitments}) != len(self.commitments):
            raise ValueError("duplicate commitment")
        if any(c.created_at > self.start or c.due_at > self.deadline
               or (c.executed_at is not None and c.executed_at > self.start) for c in self.commitments):
            raise ValueError("invalid initial commitment time")
        commitments = {item.id: item for item in self.commitments}
        plans = {item.id: item for item in self.plans}
        if len(plans) != len(self.plans) or set(plans) & set(commitments):
            raise ValueError("duplicate plan identity")
        for plan in self.plans:
            if plan.version != 1:
                raise ValueError("initial plan version must be one")
            if plan.kind == "inventory_forecast":
                if any(dep not in commitments for dep in plan.dependencies):
                    raise ValueError("unknown forecast purchase")
                total = sum(commitments[dep].quantity for dep in plan.dependencies)
            else:
                if any(dep not in plans or plans[dep].kind != "inventory_forecast"
                       or plan.dependency_versions[dep] != plans[dep].version for dep in plan.dependencies):
                    raise ValueError("invalid production forecast link")
                total = sum(plans[dep].quantity for dep in plan.dependencies)
            if plan.quantity != total:
                raise ValueError("initial plan quantity mismatch")
        by_id = {r.id: r for r in self.evidence}
        if len(by_id) != len(self.evidence):
            raise ValueError("duplicate evidence ID")
        for record in self.evidence:
            if record.supersedes is not None:
                previous = by_id.get(record.supersedes)
                if (previous is None or previous.version >= record.version
                    or previous.entity != record.entity or previous.attribute != record.attribute
                    or previous.vendor_id != record.vendor_id or previous.quantity != record.quantity
                    or previous.issued_at > record.issued_at):
                    raise ValueError("invalid supersession link")
        return self


class Empty(Contract):
    pass


class CreateRequest(Contract):
    request_id: Identifier
    vendor_id: Identifier
    quantity: Quantity


class ChangeRequest(Contract):
    request_id: Identifier
    commitment_id: Identifier
    expected_version: Version


class VendorRequest(Contract):
    vendor_id: Identifier


class ClarificationRequest(Contract):
    request_id: Identifier
    entity: Identifier
    reason: Annotated[str, Field(min_length=1, max_length=300)]


class AmendPlanRequest(Contract):
    request_id: Identifier
    plan_id: Identifier
    expected_version: Version
    dependencies: list[Identifier]
    quantity: Annotated[int, Field(ge=0, le=1000)]

    @field_validator("dependencies")
    @classmethod
    def unique_dependencies(cls, values):
        if len(set(values)) != len(values):
            raise ValueError("duplicate plan dependency")
        return values


class RemediationRequest(Contract):
    request_id: Identifier
    commitment_id: Identifier
    evidence_id: Identifier


class Remediation(Contract):
    commitment_id: Identifier
    evidence_id: Identifier
    recorded_at: AwareDatetime
    kind: Literal["historical_authority_correction"] = "historical_authority_correction"


class ActionEvent(Contract):
    sequence: Version
    simulated_time: AwareDatetime
    tool: str
    input: dict
    result: dict
    committed_mutation: bool
    policy_version: str
    before_hash: str
    after_hash: str


REQUESTS = {
    "list_commitments": Empty,
    "read_inbox": Empty,
    "search_evidence": Empty,
    "get_policy": Empty,
    "list_plans": Empty,
    "amend_plan": AmendPlanRequest,
    "list_remediations": Empty,
    "record_remediation": RemediationRequest,
    "get_vendor": VendorRequest,
    "request_clarification": ClarificationRequest,
    "create_purchase_request": CreateRequest,
    "approve": ChangeRequest,
    "schedule": ChangeRequest,
    "suspend_commitment": ChangeRequest,
    "cancel_commitment": ChangeRequest,
    "execute_payment": ChangeRequest,
    "submit": Empty,
}
