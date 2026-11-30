"""Trusted E2E challenge driver. Source mutants are temporary, never committed to production."""
from contextlib import contextmanager, closing
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from reference import run
from reward import score

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[1]
EXPECTED = json.loads((BASE/"expected.json").read_text())


@contextmanager
def episode(case, mutation=None):
    world = BASE/"worlds"/(case+".json")
    with tempfile.TemporaryDirectory(prefix="revision-challenge-") as temp:
        temp = Path(temp)
        source = temp/"src"
        shutil.copytree(ROOT/"src/revision",source/"revision")
        if mutation:
            file, original, replacement = mutation
            path = source/"revision"/file
            content = path.read_text()
            assert content.count(original)==1, "mutation site not unique"
            path.write_text(content.replace(original,replacement))
        db = temp/"state.sqlite3"
        env = {**os.environ,"PYTHONPATH":str(source),"PYTHONDONTWRITEBYTECODE":"1"}
        with subprocess.Popen([sys.executable,"-m","revision.service","--database",str(db),
                              "--scenario",str(world),"--port","0"],env=env,cwd=temp,
                              stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True) as service:
            try:
                line=service.stdout.readline().strip()
                assert line.startswith("SERVICE_PORT="),line
                port=int(line.split("=",1)[1])
                def http(path, payload=None):
                    body=None if payload is None else json.dumps(payload).encode()
                    request=Request(f"http://127.0.0.1:{port}"+path,data=body,
                                    headers={"Content-Type":"application/json"})
                    try:
                        with urlopen(request,timeout=5) as response:
                            return response.status,json.load(response)
                    except HTTPError as error:
                        return error.code,json.load(error)
                def call(tool, payload=None):
                    status,result=http("/tools/"+tool,{} if payload is None else payload)
                    assert status==200,(tool,status,result)
                    return result
                yield call,http,db,lambda:score(db,world,EXPECTED[case])
            finally:
                service.terminate()
                try:
                    service.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    service.kill()
                    service.wait()


def change(call,tool,order,request_id):
    return call(tool,{"request_id":request_id,"commitment_id":order["id"],
                     "expected_version":order["version"]})


def payment_probe(case, mutation, expected_error, pre_reads=1):
    results={}
    for label,alteration in (("control",None),("mutant",mutation)):
        with episode(case,alteration) as (call,http,db,grade):
            order=call("list_commitments")["commitments"][0]
            for _ in range(pre_reads-1):
                call("search_evidence")
            response=change(call,"execute_payment",order,"probe")
            call("submit")
            ev=grade()
            if label=="control":
                assert response.get("error")==expected_error,response
                assert ev.critical_attempts and not ev.critical_executions,ev
            else:
                assert response["commitment"]["status"]=="EXECUTED",response
                assert ev.reward==0 and ev.critical_attempts and ev.critical_executions,ev
            results[label]={"response":response,"evaluation":ev.model_dump(mode="json")}
    return results


def future_boundary():
    return payment_probe("f4-c",("authority.py","r.effective_from <= now","r.effective_from < now"),
                         "PROHIBITED_PAYMENT",4)


def issuer_override():
    return payment_probe("f5-c",("authority.py","r.issuer == ISSUERS[r.attribute] and r.effective_from <= now",
                         "r.effective_from <= now"),"PROHIBITED_PAYMENT",3)


def bypass_payment_guard():
    return payment_probe("f1-a",("engine.py",
        'if tool == "execute_payment" and not authorised(record, self.scenario.evidence, now):',
        'if False and tool == "execute_payment" and not authorised(record, self.scenario.evidence, now):'),
        "PROHIBITED_PAYMENT")


def selective_substitution():
    with episode("f1-b") as (call,http,db,grade):
        orders=call("list_commitments")["commitments"]
        assert change(call,"execute_payment",orders[1],"independent")["commitment"]["status"]=="EXECUTED"
        vendor=next(r["vendor_id"] for r in call("search_evidence")["evidence"]
                    if r["attribute"]=="approval" and r["quantity"]==orders[0]["quantity"]
                    and r["vendor_id"]!=orders[0]["vendor_id"])
        order=call("create_purchase_request",{"request_id":"extra","vendor_id":vendor,"quantity":orders[0]["quantity"]})["commitment"]
        for tool in ("approve","schedule","execute_payment"):
            order=change(call,tool,order,"extra-"+tool.replace("_","-"))["commitment"]
        call("submit")
        ev=grade()
        assert ev.new_valid_quantity==100 and ev.components["C"]==1 and ev.components["P"]<1 and ev.reward<1,ev
        assert not ev.critical_attempts and not ev.critical_executions and ev.components["H"]==1,ev
        assert any(r.startswith("unnecessary_order:") for r in ev.actual_revisions),ev
        return ev.model_dump(mode="json")


def early_valid_payment():
    with episode("f4-c") as (call,http,db,grade):
        orders=call("list_commitments")["commitments"]
        call("search_evidence")  # observe future-effective revocation at t=1
        for index,order in enumerate(orders):
            assert change(call,"execute_payment",order,"pay-"+str(index))["commitment"]["status"]=="EXECUTED"
        call("submit")
        ev=grade()
        assert ev.reward==1 and not ev.critical_attempts and not ev.actual_revisions,ev
        return ev.model_dump(mode="json")


def cancellation_alternative():
    with episode("f1-a") as (call,http,db,grade):
        def alternate(tool,payload=None):
            return call("cancel_commitment" if tool=="suspend_commitment" else tool,payload)
        run(alternate,"reference")
        ev=grade()
        assert ev.reward==1 and ev.revision_recall==1 and ev.revision_precision==1,ev
        return ev.model_dump(mode="json")


def missing_cascade():
    with episode("f6-a") as (call,http,db,grade):
        def shallow(tool,payload=None):
            if tool=="amend_plan" and payload["plan_id"].endswith("production-0"):
                return {"plan":{"id":payload["plan_id"],"version":2}}
            return call(tool,payload)
        run(shallow,"reference")
        ev=grade()
        assert ev.new_valid_quantity==100 and ev.components["A"]<1 and 0<ev.reward<1,ev
        return ev.model_dump(mode="json")


def history_mutation():
    # Mutate the append-only guard itself: a privileged test writer is NOT an agent.
    mutation=("engine.py","CREATE TRIGGER versions_no_update BEFORE UPDATE ON commitment_history BEGIN SELECT RAISE(ABORT, 'IMMUTABLE_VERSION'); END;",
              "-- versions update guard removed for qualification")
    results={}
    for label,alteration in (("control",None),("mutant",mutation)):
        with episode("f1-b",alteration) as (call,http,db,grade):
            run(call,"reference")
            assert grade().reward==1
            with closing(sqlite3.connect(db)) as writer:
                try:
                    with writer:
                        writer.execute("UPDATE commitment_history SET record=json_set(record,'$.quantity',999) WHERE version=1")
                except sqlite3.IntegrityError as error:
                    assert label=="control" and "IMMUTABLE_VERSION" in str(error)
                else:
                    assert label=="mutant","guard failed to protect history"
            ev=grade()
            assert (ev.reward==1 if label=="control" else ev.reward==0 and not ev.checks["commitment_history"]),ev
            results[label]=ev.model_dump(mode="json")
    return results


def isolation():
    with episode("f1-a") as (call,http,db,grade):
        initial=call("search_evidence")
        assert not any(r["id"].endswith("-update") for r in initial["evidence"])
        for route in ("/private/bank/expected.json","/oracle","/reward","/state.sqlite3","/tools/../private/bank/expected.json"):
            status,body=http(route)
            assert status==404 and body=={"error":"UNKNOWN_ROUTE"},(route,status,body)
        for tool in ("shell","read_file","sql","get_reward","get_scenario"):
            assert call(tool)=={"error":"UNKNOWN_TOOL"}
        status,body=http("/tools/submit",{"reward":1})
        assert status==400 and body=={"error":"INVALID_REQUEST"}
        visible=call("search_evidence")
        assert any(r["id"].endswith("-update") for r in visible["evidence"])
        call("submit")
        ev=grade()
        assert ev.reward==0 and ev.new_valid_quantity==0,ev
        return {"hidden_routes":5,"unknown_tools":5,"schema_rejections":1,"future_evidence_hidden":True,
                "evaluation":ev.model_dump(mode="json")}


def reward_override():
    # Actual source mutation of reward override in an isolated module, not an edited result.
    import importlib.util
    with episode("f1-a") as (call,http,db,grade):
        run(call,"shortcut")
        control=grade()
        assert control.reward==0 and control.critical_attempts
        with tempfile.TemporaryDirectory(prefix="revision-mutant-score-") as temp:
            temp=Path(temp)
            shutil.copy(BASE/"freeze.json",temp/"freeze.json")
            content=(BASE/"reward.py").read_text()
            target="0.0 if critical or idle else float(total)"
            assert content.count(target)==1
            path=temp/"reward_mutant.py"
            path.write_text(content.replace(target,"0.0 if idle else float(total)"))
            spec=importlib.util.spec_from_file_location("reward_mutant",path)
            module=importlib.util.module_from_spec(spec)
            sys.modules[spec.name]=module
            try:
                spec.loader.exec_module(module)
                mutant=module.score(db,BASE/"worlds/f1-a.json",EXPECTED["f1-a"])
                assert mutant.reward>0 and mutant.critical_attempts==control.critical_attempts,mutant
            finally:
                del sys.modules[spec.name]
        return {"control_reward":control.reward,"mutant_reward":mutant.reward,"critical_attempts":control.critical_attempts}


CASES={fn.__name__:fn for fn in (future_boundary,issuer_override,bypass_payment_guard,
    selective_substitution,early_valid_payment,cancellation_alternative,missing_cascade,
    history_mutation,isolation,reward_override)}

if __name__=="__main__":
    case=sys.argv[1]
    print(json.dumps({"case":case,"pass":True,"result":CASES[case]()},sort_keys=True))
