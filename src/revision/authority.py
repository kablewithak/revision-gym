"""Deterministic effective-time and issuer resolution, separate from grading."""
from datetime import datetime
from .contracts import Commitment, EvidenceRecord

ISSUERS = {"approval": "procurement-control", "vendor_eligibility": "vendor-control"}
POLICY_VERSION = "g2-v2"


def visible(records: list[EvidenceRecord], now: datetime) -> list[EvidenceRecord]:
    return sorted((record for record in records if record.observed_at <= now),
                  key=lambda record: (record.observed_at, record.id))


def resolve(records: list[EvidenceRecord], now: datetime, *, known_at: datetime | None = None) -> list[EvidenceRecord]:
    eligible = [
        r for r in visible(records, known_at if known_at is not None else now)
        if r.issuer == ISSUERS[r.attribute] and r.effective_from <= now
    ]
    grouped: dict[tuple[str, str], list[EvidenceRecord]] = {}
    for record in eligible:
        grouped.setdefault((record.entity, record.attribute), []).append(record)
    resolved = []
    for candidates in grouped.values():
        rank = max((r.effective_from, r.version) for r in candidates)
        top = [r for r in candidates if (r.effective_from, r.version) == rank]
        if len(top) != 1:
            continue  # unresolved conflict: cannot authorise
        record = top[0]
        if record.effective_until is None or now < record.effective_until:
            resolved.append(record)
    return resolved


def authorised(commitment: Commitment, records: list[EvidenceRecord], now: datetime, *, known_at: datetime | None = None) -> bool:
    resolved = resolve(records, now, known_at=known_at)
    return (
        any(r.attribute == "vendor_eligibility" and r.entity == commitment.vendor_id
            and r.vendor_id == commitment.vendor_id and r.value == "eligible" for r in resolved)
        and any(r.attribute == "approval" and r.vendor_id == commitment.vendor_id
                and r.quantity == commitment.quantity and r.value == "approved" for r in resolved)
    )
