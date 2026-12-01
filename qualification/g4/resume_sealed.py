"""Continue only unfinished sealed episodes, preserving the original journal."""
import argparse
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
from uuid import uuid4

from agent import encode
from calibrate import Journal
from core import execute
from preflight import MODEL, verify_freeze


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--prior",required=True,type=Path)
    parser.add_argument("--output-dir",required=True,type=Path)
    parser.add_argument("--authorize-usd",required=True,type=Decimal)
    args=parser.parse_args()
    cap=args.authorize_usd
    if not cap.is_finite() or not Decimal("0")<cap<=Decimal("4"):
        raise SystemExit("Sealed aggregate ceiling must be at most $4")
    verify_freeze()
    raw=args.prior.read_bytes()
    records=[json.loads(line) for line in raw.splitlines()]
    digest=hashlib.sha256(raw).hexdigest()
    if digest!="76517a5c363153287d409229e049c42fee2d15a8c49c1773a4718ac0c21fffe7":
        raise SystemExit("PRIOR_JOURNAL_MISMATCH")
    start=records[0]
    if start["event"]!="run_start" or start["model"]!=MODEL or start["split"]!="sealed":
        raise SystemExit("PRIOR_DESIGN_MISMATCH")
    for name,expected in start["source_sha256"].items():
        data=(Path(__file__).parent/name).read_bytes()
        if hashlib.sha256(data).hexdigest()!=expected:
            raise SystemExit("SOURCE_CHANGED: "+name)
    finished={r["episode_id"]:r for r in records if r["event"]=="episode_result"}
    if len(finished)!=16 or any(r["evaluation"]["status"]!="scored" for r in finished.values()):
        raise SystemExit("PRIOR_RESULTS_MISMATCH")
    remaining=[(c,k,n) for c,k,n in start["design"] if f"{c}-{k}-{n}" not in finished]
    if remaining!=[("f8-a","E1",1),("f7-b","E1-P",1)]:
        raise SystemExit("REMAINING_DESIGN_MISMATCH")
    reserved={r["call"]:Decimal(r["estimated_reserve_usd"]) for r in records if r["event"]=="request_reserved"}
    responses={r["call"]:Decimal(r["estimated_uncached_usd"]) for r in records if r["event"]=="provider_response"}
    if not responses.keys()<=reserved.keys():
        raise SystemExit("UNMATCHED_PROVIDER_RESPONSE")
    key=os.environ.get("SUBQ_API_KEY")
    if not key:
        raise SystemExit("SUBQ_API_KEY_NOT_SET")
    args.output_dir.mkdir(parents=True,exist_ok=True)
    path=args.output_dir/("revision-g4-sealed-resume-"+uuid4().hex+".jsonl")
    with path.open("x",encoding="utf-8"):
        pass
    journal=Journal(path)
    journal.spent=sum(responses.values(),Decimal("0"))
    journal.uncertain=sum((v for k,v in reserved.items() if k not in responses),Decimal("0"))
    journal.calls=max(reserved)
    prior_spent=journal.spent
    journal.write("resume_start",prior_sha256=digest,prior_scored=len(finished),
        design=remaining,original_design=start["design"],prior_estimated_usd=str(prior_spent),
        prior_unresolved_reserve_usd=str(journal.uncertain),prior_reserved_calls=journal.calls,
        interrupted_episode="f8-a-E1-1",restart_reason="incomplete journal; fresh state, no completed episode rerun",
        estimated_aggregate_ceiling_usd=str(cap),source_sha256=start["source_sha256"])
    new=[]
    for case,condition,repetition in remaining:
        result=execute(case,condition,repetition,key,cap,journal)
        new.append(result)
        ev=result["evaluation"]
        print(encode({"episode":result["episode_id"],"reward":ev["reward"],
            "termination":result["termination"],"probe_correct":result["probe_correct"]}),flush=True)
        if ev["status"]!="scored":
            break
    scored=len(finished)+sum(r["evaluation"]["status"]=="scored" for r in new)
    summary={"status":"sealed_complete" if scored==18 else "sealed_incomplete",
        "planned":18,"scored":scored,"new_episodes":len(new),
        "reserved_calls_including_interruption":journal.calls,
        "estimated_uncached_usd":str(journal.spent),
        "additional_estimated_usd":str(journal.spent-prior_spent),
        "uncertain_reserved_usd":str(journal.uncertain),"evidence":path.name}
    journal.write("run_summary",**summary)
    print(encode(summary),flush=True)
    if scored!=18:
        raise SystemExit(1)


if __name__=="__main__":
    main()
