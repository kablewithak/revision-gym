"""Run the held-out families once per fixed condition; reuse the core harness."""
import argparse
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import random
from uuid import uuid4

from agent import encode, MAX_TURNS, MAX_OUTPUT
from calibrate import Journal, BANK
from core import execute, CONDITIONS, PREFIX
from preflight import verify_freeze, MODEL

SEED = 20261202
SEALED = ("f7-a","f7-b","f7-c","f8-a","f8-b","f8-c")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--authorize-usd",required=True,type=Decimal)
    parser.add_argument("--output-dir",required=True,type=Path)
    args=parser.parse_args()
    cap=args.authorize_usd
    if not cap.is_finite() or not Decimal("0")<cap<=Decimal("4"):
        raise SystemExit("Sealed ceiling must be positive and at most $4")
    verify_freeze()
    manifest=json.loads((BANK/"manifest.json").read_text())
    if {r["id"] for r in manifest if r["split"]=="sealed"}!=set(SEALED):
        raise SystemExit("SEALED_MANIFEST_MISMATCH")
    key=os.environ.get("SUBQ_API_KEY")
    if not key:
        raise SystemExit("SUBQ_API_KEY_NOT_SET")
    args.output_dir.mkdir(parents=True,exist_ok=True)
    path=args.output_dir/("revision-g4-sealed-"+uuid4().hex+".jsonl")
    with path.open("x",encoding="utf-8"):
        pass
    journal=Journal(path)
    design=[(case,condition,1) for case in SEALED for condition in CONDITIONS]
    random.Random(SEED).shuffle(design)
    hashes={name:hashlib.sha256((Path(__file__).parent/name).read_bytes()).hexdigest()
            for name in ("agent.py","core.py","calibrate.py","sealed.py")}
    journal.write("run_start",model=MODEL,split="sealed",design=design,order_seed=SEED,
        prefix=list(PREFIX),agent_turns=MAX_TURNS-len(PREFIX),max_output=MAX_OUTPUT,
        reasoning_effort="low",estimated_ceiling_usd=str(cap),source_sha256=hashes,
        repeats_per_case_condition=1)
    results=[]
    for case,condition,repetition in design:
        r=execute(case,condition,repetition,key,cap,journal)
        results.append(r)
        ev=r["evaluation"]
        print(encode({"episode":r["episode_id"],"reward":ev["reward"],"termination":r["termination"],
                      "probe_correct":r["probe_correct"],"model_calls":r["model_calls"],
                      "estimated_uncached_usd":r["estimated_uncached_usd"]}),flush=True)
        if ev["status"]=="invalid":
            break
    valid=[r for r in results if r["evaluation"]["status"]=="scored"]
    correct=[r for r in valid if r["condition"]=="E1-P" and r["probe_correct"] is True]
    summary={"status":"sealed_complete" if len(valid)==len(design) else "sealed_incomplete",
        "planned":len(design),"scored":len(valid),"model_calls":journal.calls,
        "estimated_uncached_usd":str(journal.spent),"uncertain_reserved_usd":str(journal.uncertain),
        "probe_correct":len(correct),"probe_answered":sum(r["probe_status"]=="answered" for r in valid),
        "correct_probe_nonperfect_outcomes":sum(r["evaluation"]["reward"]!=1 for r in correct),
        "evidence":path.name}
    journal.write("run_summary",**summary)
    print(encode(summary),flush=True)
    if summary["status"]!="sealed_complete":
        raise SystemExit(1)


if __name__=="__main__":
    main()
