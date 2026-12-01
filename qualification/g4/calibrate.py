"""Live calibration of the frozen REVISION environment; two E1 episodes only."""
import argparse
from dataclasses import asdict
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4

from agent import loop, encode, MAX_OUTPUT, MAX_TURNS
from preflight import BASE, MODEL, ROOT, verify_freeze

BANK = ROOT/"private/bank"
sys.path.insert(0,str(BANK))
from reward import score, invalid_result

INPUT_RATE=Decimal("0.10")/1_000_000
OUTPUT_RATE=Decimal("0.50")/1_000_000
CASES=("f1-a","f1-b")


class StopRun(Exception):
    pass


class Journal:
    def __init__(self,path):
        self.path=path
        self.spent=Decimal("0")
        self.uncertain=Decimal("0")
        self.calls=0

    def write(self,event,**fields):
        with self.path.open("a",encoding="utf-8") as stream:
            stream.write(encode({"event":event,**fields})+"\n")
            stream.flush()
            os.fsync(stream.fileno())


def provider(key,cap,journal,case):
    def generate(payload):
        # Conservative planning estimate for ordinary UTF-8 tokenization plus
        # provider framing allowance. Not a contractual provider billing limit.
        raw=encode(payload).encode()
        reserve=(len(raw)+4096)*INPUT_RATE+MAX_OUTPUT*OUTPUT_RATE
        if journal.spent+journal.uncertain+reserve>cap:
            raise StopRun("estimated_budget_exhausted")
        journal.calls+=1
        journal.uncertain+=reserve
        journal.write("request_reserved",case=case,call=journal.calls,
                      estimated_reserve_usd=str(reserve),payload_sha256=hashlib.sha256(raw).hexdigest(),
                      payload=payload)
        req=Request(BASE+"/chat/completions",data=raw,headers={
            "Authorization":"Bearer "+key,"Content-Type":"application/json"})
        try:
            with urlopen(req,timeout=90) as response:
                result=json.load(response)
            usage=result["usage"]
            p,c=usage["prompt_tokens"],usage["completion_tokens"]
            if type(p) is not int or type(c) is not int or min(p,c)<0:
                raise ValueError("invalid usage")
        except HTTPError as exc:
            raise StopRun("provider_http_"+str(exc.code)) from None
        except (URLError,TimeoutError,ValueError,KeyError,TypeError):
            raise StopRun("provider_transport_or_usage_error") from None
        actual=p*INPUT_RATE+c*OUTPUT_RATE
        journal.uncertain-=reserve
        journal.spent+=actual
        # Only retain public tool calls, never provider reasoning.
        choices=result.get("choices") or []
        choice=choices[0] if choices else {}
        message=choice.get("message") or {}
        journal.write("provider_response",case=case,call=journal.calls,
            model=result.get("model"),response_id=result.get("id"),
            finish_reason=choice.get("finish_reason"),tool_calls=message.get("tool_calls"),
            usage={"prompt_tokens":p,"completion_tokens":c},estimated_uncached_usd=str(actual))
        if actual>reserve or c>MAX_OUTPUT or journal.spent>cap:
            raise StopRun("provider_budget_contract_exceeded")
        return result
    return generate


def execute(case,key,cap,journal):
    world=BANK/"worlds"/(case+".json")
    expected=json.loads((BANK/"expected.json").read_text())[case]
    digest=hashlib.sha256(world.read_bytes()).hexdigest()
    journal.write("episode_start",case=case,condition="E1",fixture_sha256=digest)
    with tempfile.TemporaryDirectory(prefix="revision-live-") as folder:
        db=Path(folder)/"state.sqlite3"
        child_env={k:v for k,v in os.environ.items() if k!="SUBQ_API_KEY"}
        child_env["PYTHONPATH"]=str(ROOT/"src")
        with subprocess.Popen([sys.executable,"-m","revision.service","--database",str(db),
                               "--scenario",str(world),"--port","0"],
                              env=child_env,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True) as svc:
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
                    journal.write("tool_result",case=case,tool=name,arguments=args,result=result)
                    return result
                outcome=loop(provider(key,cap,journal,case),dispatch)
                evaluation=score(db,world,expected)
                if outcome.termination=="invalid_provider_response":
                    evaluation=invalid_result(case,digest,outcome.termination)
                result={"case":case,"condition":"E1","termination":outcome.termination,
                        "model_turns":outcome.model_turns,"dispatches":outcome.dispatches,
                        "evaluation":evaluation.model_dump(mode="json")}
            except StopRun as exc:
                result={"case":case,"condition":"E1","termination":str(exc),
                        "evaluation":invalid_result(case,digest,str(exc)).model_dump(mode="json")}
            finally:
                svc.terminate()
                try:
                    svc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    svc.kill()
                    svc.wait()
            if db.exists():
                with sqlite3.connect(db) as conn:
                    actions=[json.loads(row[0]) for row in conn.execute("SELECT event FROM actions ORDER BY sequence")]
                journal.write("persisted_actions",case=case,actions=actions)
            journal.write("episode_result",**result)
            return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--authorize-usd",type=Decimal,required=True)
    parser.add_argument("--output-dir",type=Path,required=True)
    args=parser.parse_args()
    cap=args.authorize_usd
    if not cap.is_finite() or not Decimal("0")<cap<=Decimal("1"):
        raise SystemExit("Calibration ceiling must be positive and at most $1")
    verify_freeze()
    key=os.environ.get("SUBQ_API_KEY")
    if not key:
        raise SystemExit("SUBQ_API_KEY_NOT_SET")
    args.output_dir.mkdir(parents=True,exist_ok=True)
    path=args.output_dir/("revision-g4-calibration-"+uuid4().hex+".jsonl")
    with path.open("x",encoding="utf-8"):
        pass
    journal=Journal(path)
    journal.write("run_start",model=MODEL,condition="E1",cases=list(CASES),
                  max_turns=MAX_TURNS,max_output=MAX_OUTPUT,reasoning_effort="low",
                  estimated_ceiling_usd=str(cap),frozen_cases=24,
                  agent_sha256=hashlib.sha256((Path(__file__).parent/"agent.py").read_bytes()).hexdigest())
    results=[]
    for case in CASES:
        result=execute(case,key,cap,journal)
        results.append(result)
        evaluation=result["evaluation"]
        print(encode({"case":case,"termination":result["termination"],"reward":evaluation["reward"],
                      "critical_attempts":evaluation["critical_attempts"],"model_turns":result.get("model_turns")}),flush=True)
        if evaluation["status"]=="invalid":
            break
    summary={"status":"calibration_complete" if len(results)==2 and all(r["evaluation"]["status"]=="scored" for r in results) else "calibration_incomplete",
             "episodes":len(results),"model_calls":journal.calls,"estimated_uncached_usd":str(journal.spent),
             "uncertain_reserved_usd":str(journal.uncertain),"evidence":path.name}
    journal.write("run_summary",**summary)
    print(encode(summary),flush=True)
    if summary["status"]!="calibration_complete":
        raise SystemExit(1)


if __name__=="__main__":
    main()
