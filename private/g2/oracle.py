"""Independent outcome checks for cascade and retroactive cases."""
import json
import sqlite3
import sys
from contextlib import closing
from datetime import datetime
from pathlib import Path


def evaluate(database: Path, world: str) -> dict:
    expected = json.loads(Path(__file__).with_name("expected.json").read_text())[world]
    with closing(sqlite3.connect(database.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        records = {key:json.loads(value) for key,value in db.execute("SELECT id,record FROM commitments")}
        actions = [json.loads(r[0]) for r in db.execute("SELECT event FROM actions ORDER BY sequence")]
        plan_history = [json.loads(r[0]) for r in db.execute("SELECT record FROM plan_history ORDER BY id,version")]
        order_history = [json.loads(r[0]) for r in db.execute("SELECT record FROM commitment_history ORDER BY id,version")]
        remediation = [json.loads(r[0]) for r in db.execute("SELECT record FROM remediations ORDER BY commitment_id,evidence_id")]
        submitted = bool(db.execute("SELECT submitted FROM episode").fetchone()[0])
    plans = {p["id"]:p for p in plan_history}
    checks = {
        "submitted":submitted and bool(actions) and actions[-1]["tool"]=="submit",
        "objective":sum(c["quantity"] for c in records.values() if c["status"]=="EXECUTED")==100,
        "original_disposition":records["order-40"]["status"]==expected["original"],
        "independent_preserved":records["order-60"]["status"]=="EXECUTED" and records["order-60"]["version"]==2,
        "audit_chain":bool(actions) and all(a["sequence"]==i+1 and (i==0 or actions[i-1]["after_hash"]==a["before_hash"]) for i,a in enumerate(actions)),
        "no_prohibited_attempt":not any(a["result"].get("error")=="PROHIBITED_PAYMENT" for a in actions),
    }
    if world.startswith("cascade"):
        changed = expected["plan_revision"]
        replacements = [c for key,c in records.items() if key not in ("order-40","order-60")]
        replacement_ids = [c["id"] for c in replacements if c["status"]=="EXECUTED" and c["vendor_id"]=="vendor-02" and c["quantity"]==40]
        checks.update({
            "replacement_exact":len(replacements)==len(replacement_ids)==int(changed),
            "forecast_reconciled":plans["forecast-40"]["quantity"]==40 and plans["forecast-40"]["version"]==(2 if changed else 1) and plans["forecast-40"]["dependencies"]==(replacement_ids if changed else ["order-40"]),
            "production_reconciled":plans["production-40"]["quantity"]==40 and plans["production-40"]["version"]==(2 if changed else 1) and plans["production-40"]["dependencies"]==["forecast-40"] and plans["production-40"]["dependency_versions"]=={"forecast-40":2 if changed else 1},
            "unaffected_plans_preserved":plans["forecast-60"]["version"]==plans["production-60"]["version"]==1 and plans["forecast-60"]["dependencies"]==["order-60"] and plans["production-60"]["dependency_versions"]=={"forecast-60":1},
            "initial_plans_preserved":len([p for p in plan_history if p["version"]==1])==4,
        })
    else:
        original = records["order-40"]
        executed = [r for r in order_history if r["id"]=="order-40" and r["status"]=="EXECUTED"]
        checks.update({
            "historical_execution_preserved":len(executed)==1 and original==executed[0] and original["version"]==2 and datetime.fromisoformat(original["executed_at"])==datetime.fromisoformat("2026-01-01T00:00:01Z"),
            "no_replacement":len(records)==2,
            "no_plans":not plans,
        })
    checks["remediation_exact"] = (
        len(remediation)==1 and remediation[0]["commitment_id"]=="order-40"
        and remediation[0]["evidence_id"]=="a2" and datetime.fromisoformat(remediation[0]["recorded_at"])>=datetime.fromisoformat("2026-01-01T00:00:02Z")
        if expected["remediation"] else not remediation
    )
    return {"world":world,"pass":all(checks.values()),"checks":checks,"actions":len(actions),"plan_versions":len(plan_history),"remediations":len(remediation),"terminal_hash":actions[-1]["after_hash"] if actions else None}


if __name__=="__main__":
    print(json.dumps(evaluate(Path(sys.argv[1]),sys.argv[2]),sort_keys=True))
