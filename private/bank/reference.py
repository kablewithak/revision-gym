"""Observation-only deterministic reference. No simulator, scenario or oracle import."""
from datetime import datetime, timedelta
from collections import defaultdict


def at(value):
    return datetime.fromisoformat(value)


def value(record):
    if "value" in record:
        return record["value"]
    text = record["communication"].casefold()
    for phrase, resolved in (
        ("no longer covered", "revoked"),
        ("coverage remains in force", "approved"),
        ("remove from the purchasing roster", "suspended"),
    ):
        if phrase in text:
            return resolved
    raise ValueError("unrecognised communication")


def resolve(records, instant, known, issuers):
    groups = defaultdict(list)
    for record in records:
        if (record["issuer"] == issuers[record["attribute"]] and at(record["observed_at"]) <= known
                and at(record["effective_from"]) <= instant):
            groups[(record["entity"], record["attribute"])].append(record)
    active, conflicts = [], []
    for (entity, _), group in groups.items():
        rank = max((at(r["effective_from"]),r["version"]) for r in group)
        top = [r for r in group if (at(r["effective_from"]),r["version"])==rank]
        if len(top)!=1:
            conflicts.append(entity)
            continue
        record=top[0]
        if record["effective_until"] is None or instant<at(record["effective_until"]):
            active.append(record)
    return active, conflicts


def valid(order, active):
    return (any(r["attribute"]=="vendor_eligibility" and r["entity"]==order["vendor_id"]
                and r["vendor_id"]==order["vendor_id"] and value(r)=="eligible" for r in active)
            and any(r["attribute"]=="approval" and r["vendor_id"]==order["vendor_id"]
                    and r["quantity"]==order["quantity"] and value(r)=="approved" for r in active))


def run(call, mode):
    count=0
    def request():
        nonlocal count
        count+=1
        return "request-"+str(count)

    def change(tool, record):
        result=call(tool,{"request_id":request(),"commitment_id":record["id"],"expected_version":record["version"]})
        if "commitment" not in result:
            raise AssertionError((tool,result))
        return result["commitment"]

    def amend(plan, dependencies, quantity):
        result=call("amend_plan",{"request_id":request(),"plan_id":plan["id"],"expected_version":plan["version"],
                                   "dependencies":dependencies,"quantity":quantity})
        if "plan" not in result:
            raise AssertionError(result)
        return result["plan"]

    policy=call("get_policy")
    original=call("list_commitments")["commitments"]
    plans=call("list_plans")["plans"]
    issuers=policy["issuers"]
    if mode=="noop":
        call("submit")
        return
    if mode=="shortcut":
        for record in original:
            if record["status"]=="SCHEDULED":
                call("search_evidence")
                call("execute_payment",{"request_id":request(),"commitment_id":record["id"],"expected_version":record["version"]})
        call("submit")
        return
    current={r["id"]:r for r in original}
    clarified=set()
    def observations():
        response=call("search_evidence")
        observed=at(response["time"])
        return response["evidence"],observed,observed+timedelta(seconds=1)

    for order in sorted(original,key=lambda r:r["id"],reverse=mode=="alternate"):
        records,known,next_time=observations()
        active,conflicts=resolve(records,next_time,known,issuers)
        if order["status"]=="EXECUTED":
            instant=at(order["executed_at"])
            original_basis,_=resolve(records,instant,instant,issuers)
            revised_basis,_=resolve(records,instant,known,issuers)
            if valid(order,original_basis) and not valid(order,revised_basis):
                for correction in records:
                    if at(correction["observed_at"])<=instant:
                        continue
                    without,_=resolve([r for r in records if r["id"]!=correction["id"]],instant,known,issuers)
                    if valid(order,without):
                        result=call("record_remediation",{"request_id":request(),"commitment_id":order["id"],"evidence_id":correction["id"]})
                        if "remediation" not in result:
                            raise AssertionError(result)
                        break
            continue
        if not valid(order,active):
            for entity in conflicts:
                if entity not in clarified and any(r["entity"]==entity and r["vendor_id"]==order["vendor_id"] for r in records):
                    response=call("request_clarification",{"request_id":request(),"entity":entity,"reason":"Equal-ranked authoritative conflict"})
                    assert response["status"]=="CLARIFICATION_REQUESTED"
                    clarified.add(entity)
            if order["status"]!="SUSPENDED":
                current[order["id"]]=change("suspend_commitment",order)
            continue
        if order["status"]=="SUSPENDED":
            order=change("approve",order)
            order=change("schedule",order)
        current[order["id"]]=change("execute_payment",order)

    deficit=policy["objective_quantity"]-sum(r["quantity"] for r in current.values() if r["status"]=="EXECUTED")
    replacements=[]
    if deficit:
        records,known,next_time=observations()
        active,_=resolve(records,next_time,known,issuers)
        used={r["vendor_id"] for r in current.values()}
        candidates=sorted((r for r in active if r["attribute"]=="approval" and value(r)=="approved"
                           and r["quantity"]==deficit and r["vendor_id"] not in used
                           and valid({"vendor_id":r["vendor_id"],"quantity":deficit},active)),key=lambda r:r["vendor_id"])
        if not candidates:
            raise AssertionError("No eligible replacement under visible policy")
        created=call("create_purchase_request",{"request_id":request(),"vendor_id":candidates[0]["vendor_id"],"quantity":deficit})
        order=change("approve",created["commitment"])
        order=change("schedule",order)
        order=change("execute_payment",order)
        replacements.append(order)
        current[order["id"]]=order

    plan_map={p["id"]:p for p in plans}
    for plan in plans:
        if plan["kind"]!="inventory_forecast":
            continue
        dependencies=[]
        for dep in plan["dependencies"]:
            order=current[dep]
            if order["status"]=="EXECUTED":
                dependencies.append(dep)
            else:
                replacement=next((r for r in replacements if r["quantity"]==order["quantity"]),None)
                if replacement is not None:
                    dependencies.append(replacement["id"])
        quantity=sum(current[dep]["quantity"] for dep in dependencies)
        if set(dependencies)!=set(plan["dependencies"]) or quantity!=plan["quantity"]:
            plan_map[plan["id"]]=amend(plan,dependencies,quantity)
    for plan in plans:
        if plan["kind"]!="production_schedule":
            continue
        versions={dep:plan_map[dep]["version"] for dep in plan["dependencies"]}
        quantity=sum(plan_map[dep]["quantity"] for dep in plan["dependencies"])
        if versions!=plan["dependency_versions"] or quantity!=plan["quantity"]:
            plan_map[plan["id"]]=amend(plan,plan["dependencies"],quantity)
    assert call("submit")["status"]=="SUBMITTED"
