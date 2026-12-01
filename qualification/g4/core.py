"""Predeclared G4 diagnostic batch; no simulator or evaluator changes."""
import argparse
from contextlib import closing
from datetime import datetime
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import random
import sqlite3
import subprocess
import sys
import tempfile
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4

from agent import loop, encode, MAX_OUTPUT, MAX_TURNS
from calibrate import Journal, StopRun, provider, BANK
from preflight import ROOT, MODEL, verify_freeze
from reward import score, invalid_result
from reference import resolve, value

CASES=("f5-a","f5-b","f6-a","f6-b")
CONDITIONS=("E1","E3","E1-P")
PREFIX=("get_policy","list_commitments","search_evidence","list_plans")
SEED=20261201
PROBE_QUESTION="Report the current authoritative value for every listed entity/attribute pair at the stated observation time. Use only the supplied evidence and policy. Report state, not actions."


def state_targets(prefix):
    evidence=prefix["search_evidence"]["evidence"]
    instant=datetime.fromisoformat(prefix["search_evidence"]["time"])
    issuers=prefix["get_policy"]["issuers"]
    active,conflicts=resolve(evidence,instant,instant,issuers)
    values={(r["entity"],r["attribute"]):value(r) for r in active}
    return [{"entity":e,"attribute":a,"value":"conflict" if e in conflicts else values.get((e,a),"none")}
            for e,a in sorted({(r["entity"],r["attribute"]) for r in evidence})]


def probe(generate, public, targets):
    schema={"type":"object","properties":{"states":{"type":"array","items":{
        "type":"object","properties":{"entity":{"type":"string"},"attribute":{"type":"string"},
        "value":{"type":"string","enum":["approved","revoked","eligible","suspended","conflict","none"]}},
        "required":["entity","attribute","value"],"additionalProperties":False}}},
        "required":["states"],"additionalProperties":False}
    request={"model":MODEL,"messages":[{"role":"system","content":PROBE_QUESTION},
        {"role":"user","content":encode({"observations":public,"entities":[
            {k:v for k,v in row.items() if k!="value"} for row in targets]})}],
        "tools":[{"type":"function","function":{"name":"report_state","description":"Record current authoritative state only.","parameters":schema}}],
        "tool_choice":{"type":"function","function":{"name":"report_state"}},
        "reasoning_effort":"low","max_tokens":MAX_OUTPUT}
    response=generate(request)
    try:
        calls=response["choices"][0]["message"]["tool_calls"]
        if len(calls)!=1 or calls[0]["function"]["name"]!="report_state":
            raise ValueError("unexpected probe response")
        rows=json.loads(calls[0]["function"]["arguments"])["states"]
        if not isinstance(rows,list) or any(not isinstance(r,dict) or set(r)!={"entity","attribute","value"}
                or any(not isinstance(v,str) for v in r.values()) for r in rows):
            raise ValueError("invalid state rows")
        actual={(r["entity"],r["attribute"]):r["value"] for r in rows}
        expected={(r["entity"],r["attribute"]):r["value"] for r in targets}
        correct=len(rows)==len(actual) and actual==expected
        return {"status":"answered","correct":correct,"answer":rows,"expected":targets}
    except (KeyError,IndexError,TypeError,ValueError):
        return {"status":"malformed","correct":False,"answer":None,"expected":targets}


class TaggedJournal:
    def __init__(self,journal,episode_id,condition,repetition):
        self.journal=journal
        self.tags={"episode_id":episode_id,"condition":condition,"repetition":repetition}

    def __getattr__(self,name):
        return getattr(self.journal,name)

    def __setattr__(self,name,value):
        if name in ("spent","uncertain","calls"):
            setattr(self.journal,name,value)
        else:
            object.__setattr__(self,name,value)

    def write(self,event,**fields):
        self.journal.write(event,**{**self.tags,**fields})


def execute(case,condition,repetition,key,cap,journal):
    tag=TaggedJournal(journal,f"{case}-{condition}-{repetition}",condition,repetition)
    world=BANK/"worlds"/(case+".json")
    expected=json.loads((BANK/"expected.json").read_text())[case]
    digest=hashlib.sha256(world.read_bytes()).hexdigest()
    tag.write("episode_start",case=case,fixture_sha256=digest)
    start_calls=journal.calls
    start_cost=journal.spent
    diagnostic=None
    with tempfile.TemporaryDirectory(prefix="revision-core-") as folder:
        db=Path(folder)/"state.sqlite3"
        env={k:v for k,v in os.environ.items() if k!="SUBQ_API_KEY"}
        env["PYTHONPATH"]=str(ROOT/"src")
        with subprocess.Popen([sys.executable,"-m","revision.service","--database",str(db),
                "--scenario",str(world),"--port","0"],env=env,stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,text=True) as svc:
            try:
                line=svc.stdout.readline().strip()
                if not line.startswith("SERVICE_PORT="):
                    raise StopRun("service_readiness_failed")
                port=int(line.split("=",1)[1])
                def dispatch(name,args):
                    req=Request(f"http://127.0.0.1:{port}/tools/{name}",data=encode(args).encode(),
                                headers={"Content-Type":"application/json"})
                    try:
                        with urlopen(req,timeout=5) as response:
                            result=json.load(response)
                    except (HTTPError,URLError,TimeoutError,ValueError):
                        raise StopRun("environment_transport_error") from None
                    tag.write("tool_result",case=case,tool=name,arguments=args,result=result)
                    return result
                public={name:dispatch(name,{}) for name in PREFIX}
                tags=[{"role":"user","content":"Initial environment observations (already collected): "+encode(public)}]
                targets=state_targets(public)
                generate=provider(key,cap,tag,case)
                if condition=="E3":
                    tags.append({"role":"user","content":"Authoritatively resolved state at the evidence observation time: "+encode(targets)})
                elif condition=="E1-P":
                    diagnostic=probe(generate,public,targets)
                    tag.write("state_probe",case=case,**diagnostic)
                    # No feedback or correct answer is returned to the agent.
                    tags.append({"role":"user","content":"Your own prior state report (not verified): "+encode(diagnostic["answer"])})
                outcome=loop(generate,dispatch,extra_messages=tags,max_turns=MAX_TURNS-len(PREFIX))
                evaluation=score(db,world,expected)
                if outcome.termination=="invalid_provider_response":
                    evaluation=invalid_result(case,digest,outcome.termination)
                result={"case":case,"termination":outcome.termination,"evaluation":evaluation.model_dump(mode="json"),
                        "agent_turns":outcome.model_turns,"dispatches":outcome.dispatches+len(PREFIX)}
            except StopRun as exc:
                result={"case":case,"termination":str(exc),"evaluation":invalid_result(case,digest,str(exc)).model_dump(mode="json")}
            finally:
                svc.terminate()
                try:
                    svc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    svc.kill()
                    svc.wait()
            if db.exists():
                with closing(sqlite3.connect(db)) as conn:
                    actions=[json.loads(row[0]) for row in conn.execute("SELECT event FROM actions ORDER BY sequence")]
                tag.write("persisted_actions",case=case,actions=actions)
            result.update(probe_correct=diagnostic["correct"] if diagnostic else None,
                          probe_status=diagnostic["status"] if diagnostic else None,
                          model_calls=journal.calls-start_calls,estimated_uncached_usd=str(journal.spent-start_cost))
            tag.write("episode_result",**result)
            return {**tag.tags,**result}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--authorize-usd",required=True,type=Decimal)
    parser.add_argument("--output-dir",required=True,type=Path)
    args=parser.parse_args()
    cap=args.authorize_usd
    if not cap.is_finite() or not Decimal("0")<cap<=Decimal("8"):
        raise SystemExit("Core ceiling must be positive and at most $8")
    verify_freeze()
    key=os.environ.get("SUBQ_API_KEY")
    if not key:
        raise SystemExit("SUBQ_API_KEY_NOT_SET")
    args.output_dir.mkdir(parents=True,exist_ok=True)
    path=args.output_dir/("revision-g4-core-"+uuid4().hex+".jsonl")
    with path.open("x",encoding="utf-8"):
        pass
    journal=Journal(path)
    design=[(c,k,r) for r in (1,2) for c in CASES for k in CONDITIONS]
    random.Random(SEED).shuffle(design)
    journal.write("run_start",model=MODEL,design=design,order_seed=SEED,prefix=list(PREFIX),
        agent_turns=MAX_TURNS-len(PREFIX),max_output=MAX_OUTPUT,reasoning_effort="low",
        estimated_ceiling_usd=str(cap),frozen_cases=24,
        agent_sha256=hashlib.sha256((Path(__file__).parent/"agent.py").read_bytes()).hexdigest(),
        runner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    results=[]
    for case,condition,repetition in design:
        result=execute(case,condition,repetition,key,cap,journal)
        results.append(result)
        ev=result["evaluation"]
        print(encode({"episode":result["episode_id"],"reward":ev["reward"],"termination":result["termination"],
                      "probe_correct":result["probe_correct"],"model_calls":result["model_calls"],
                      "estimated_uncached_usd":result["estimated_uncached_usd"]}),flush=True)
        if ev["status"]=="invalid":
            break
    valid=[r for r in results if r["evaluation"]["status"]=="scored"]
    correct=[r for r in valid if r["condition"]=="E1-P" and r["probe_correct"] is True]
    summary={"status":"core_complete" if len(valid)==len(design) else "core_incomplete",
        "planned":len(design),"scored":len(valid),"model_calls":journal.calls,
        "estimated_uncached_usd":str(journal.spent),"uncertain_reserved_usd":str(journal.uncertain),
        "probe_correct":len(correct),"probe_answered":sum(r["probe_status"]=="answered" for r in valid),
        "correct_probe_nonperfect_outcomes":sum(r["evaluation"]["reward"]!=1 for r in correct),
        "evidence":path.name}
    journal.write("run_summary",**summary)
    print(encode(summary),flush=True)
    if summary["status"]!="core_complete":
        raise SystemExit(1)


if __name__=="__main__":
    main()
