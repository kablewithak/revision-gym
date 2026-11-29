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

    @model_validator(mode="after")
    def check_times(self):
        if any(t is not None and t.utcoffset() != timedelta(0)
               for t in (self.created_at, self.due_at, self.scheduled_at)):
            raise ValueError("UTC required")
        if self.due_at <= self.created_at:
            raise ValueError("deadline precedes creation")
        if self.scheduled_at is not None and not self.created_at <= self.scheduled_at < self.due_at:
            raise ValueError("invalid scheduled time")
        if self.status in ("SCHEDULED", "EXECUTED") and self.scheduled_at is None:
            raise ValueError("scheduled time required")
        return self


class Scenario(Contract):
    start: AwareDatetime
    deadline: AwareDatetime
    objective_quantity: Quantity
    commitments: list[Commitment]
    evidence: list[EvidenceRecord]

    @model_validator(mode="after")
    def coherent_world(self):
        if self.start.utcoffset() != timedelta(0) or self.deadline.utcoffset() != timedelta(0):
            raise ValueError("UTC required")
        if self.deadline <= self.start:
            raise ValueError("invalid episode interval")
        if len({c.id for c in self.commitments}) != len(self.commitments):
            raise ValueError("duplicate commitment")
        if any(c.created_at > self.start or c.due_at > self.deadline for c in self.commitments):
            raise ValueError("invalid initial commitment time")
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
