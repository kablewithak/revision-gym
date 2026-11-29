"""Versioned planning and historical correction ledger, using the episode transaction."""
from datetime import datetime
import json
import sqlite3

from .authority import ISSUERS, authorised
from .contracts import AmendPlanRequest, Commitment, EvidenceRecord, Plan, Remediation, RemediationRequest


class PlanningLedger:
    def __init__(self, db: sqlite3.Connection, initial: list[Plan]):
        self.db = db
        db.executescript("""
            CREATE TABLE plan_history (
                id TEXT NOT NULL, version INTEGER NOT NULL, record TEXT NOT NULL,
                PRIMARY KEY(id,version)
            );
            CREATE TABLE remediations (
                commitment_id TEXT NOT NULL, evidence_id TEXT NOT NULL, record TEXT NOT NULL,
                PRIMARY KEY(commitment_id,evidence_id)
            );
            CREATE TRIGGER plans_no_update BEFORE UPDATE ON plan_history BEGIN SELECT RAISE(ABORT,'IMMUTABLE_PLAN'); END;
            CREATE TRIGGER plans_no_delete BEFORE DELETE ON plan_history BEGIN SELECT RAISE(ABORT,'IMMUTABLE_PLAN'); END;
            CREATE TRIGGER remediations_no_update BEFORE UPDATE ON remediations BEGIN SELECT RAISE(ABORT,'IMMUTABLE_REMEDIATION'); END;
            CREATE TRIGGER remediations_no_delete BEFORE DELETE ON remediations BEGIN SELECT RAISE(ABORT,'IMMUTABLE_REMEDIATION'); END;
        """)
        with db:
            for plan in initial:
                self._append(plan)

    def _append(self, plan: Plan) -> None:
        self.db.execute("INSERT INTO plan_history VALUES (?,?,?)",
                        (plan.id, plan.version, plan.model_dump_json()))

    def plans(self) -> list[Plan]:
        return [Plan.model_validate_json(row[0]) for row in self.db.execute("""
            SELECT p.record FROM plan_history p
            WHERE p.version=(SELECT MAX(h.version) FROM plan_history h WHERE h.id=p.id)
            ORDER BY p.id
        """)]

    def remediations(self) -> list[dict]:
        return [json.loads(row[0]) for row in self.db.execute(
            "SELECT record FROM remediations ORDER BY commitment_id,evidence_id")]

    def snapshot(self) -> dict:
        return {
            "plan_versions": [json.loads(row[0]) for row in self.db.execute(
                "SELECT record FROM plan_history ORDER BY id,version")],
            "remediations": self.remediations(),
        }

    @staticmethod
    def _forecast_quantity(dependencies: list[str], orders: dict[str, Commitment],
                           evidence: list[EvidenceRecord], now: datetime) -> int | None:
        total = 0
        for dep in dependencies:
            order = orders.get(dep)
            if order is None:
                return None
            if order.status != "EXECUTED" and (
                order.status not in ("APPROVED", "SCHEDULED") or not authorised(order,evidence,now)
            ):
                return None
            total += order.quantity
        return total

    def amend(self, request: AmendPlanRequest, commitments: list[Commitment],
              evidence: list[EvidenceRecord], now: datetime) -> tuple[dict,bool]:
        plans = {p.id:p for p in self.plans()}
        orders = {c.id:c for c in commitments}
        previous = plans.get(request.plan_id)
        if previous is None:
            return {"error":"UNKNOWN_PLAN"},False
        if previous.version != request.expected_version:
            return {"error":"VERSION_CONFLICT"},False
        versions = {}
        if previous.kind == "inventory_forecast":
            total = self._forecast_quantity(request.dependencies,orders,evidence,now)
        else:
            total = 0
            used_purchases = set()
            for dep in request.dependencies:
                forecast = plans.get(dep)
                if forecast is None or forecast.kind != "inventory_forecast":
                    return {"error":"DEPENDENCY_INVALID"},False
                actual = self._forecast_quantity(forecast.dependencies,orders,evidence,now)
                if actual is None or actual != forecast.quantity or used_purchases.intersection(forecast.dependencies):
                    return {"error":"DEPENDENCY_INVALID"},False
                used_purchases.update(forecast.dependencies)
                versions[dep] = forecast.version
                total += forecast.quantity
        if total is None:
            return {"error":"DEPENDENCY_INVALID"},False
        if total != request.quantity:
            return {"error":"PLAN_QUANTITY_MISMATCH"},False
        if (set(previous.dependencies) == set(request.dependencies)
            and previous.quantity == request.quantity and previous.dependency_versions == versions):
            return {"error":"NO_PLAN_CHANGE"},False
        updated = Plan(id=previous.id,kind=previous.kind,quantity=request.quantity,
                       dependencies=sorted(request.dependencies),dependency_versions=versions,
                       version=previous.version+1)
        self._append(updated)
        return {"plan":updated.model_dump(mode="json")},True

    def remediate(self, request: RemediationRequest, commitments: list[Commitment],
                  evidence: list[EvidenceRecord], now: datetime) -> tuple[dict,bool]:
        order = next((c for c in commitments if c.id==request.commitment_id),None)
        correction = next((r for r in evidence if r.id==request.evidence_id and r.observed_at<=now),None)
        if order is None or order.status!="EXECUTED" or order.executed_at is None:
            return {"error":"NO_HISTORICAL_EXECUTION"},False
        at = order.executed_at
        if (correction is None or correction.issuer!=ISSUERS[correction.attribute]
            or correction.observed_at<=at or correction.effective_from>at
            or correction.vendor_id!=order.vendor_id
            or (correction.attribute=="approval" and correction.quantity!=order.quantity)
            or not authorised(order,evidence,at)
            or authorised(order,evidence,at,known_at=now)
            or not authorised(order,[r for r in evidence if r.id!=correction.id],at,known_at=now)):
            return {"error":"NO_REMEDIATION_REQUIRED"},False
        if self.db.execute("SELECT 1 FROM remediations WHERE commitment_id=? AND evidence_id=?",
                           (order.id,correction.id)).fetchone():
            return {"error":"REMEDIATION_EXISTS"},False
        result = Remediation(commitment_id=order.id,evidence_id=correction.id,recorded_at=now)
        self.db.execute("INSERT INTO remediations VALUES (?,?,?)",
                        (order.id,correction.id,result.model_dump_json()))
        return {"remediation":result.model_dump(mode="json")},True
