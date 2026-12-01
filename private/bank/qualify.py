"""Trusted qualification harness: fresh service per policy; exact reset/replay comparisons."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen

from oracle import evaluate
from reference import run
from reward import fixture_lock, score

BASE=Path(__file__).resolve().parent


def execute(world_path, expected, mode):
    with tempfile.TemporaryDirectory(prefix="revision-bank-") as temp:
        database=Path(temp)/"state.sqlite3"
        with subprocess.Popen([sys.executable,"-m","revision.service","--database",str(database),
                              "--scenario",str(world_path),"--port","0"],stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL,text=True) as service:
            try:
                line=service.stdout.readline().strip()
                if not line.startswith("SERVICE_PORT="):
                    raise RuntimeError("service readiness failed: "+line)
                port=int(line.split("=",1)[1])
                trace=[]
                def call(tool, body=None):
                    payload={} if body is None else body
                    request=Request(f"http://127.0.0.1:{port}/tools/{tool}",data=json.dumps(payload).encode(),
                                    headers={"Content-Type":"application/json"},method="POST")
                    with urlopen(request,timeout=5) as response:
                        result=json.load(response)
                    trace.append({"tool":tool,"input":payload,"output":result})
                    return result
                run(call,mode)
                grade=evaluate(database,expected,100)
                if os.environ.get('REVISION_REWARD') == '1':
                    grade['evaluation']=score(database,world_path,expected).model_dump(mode='json')
                grade["observation_hash"]=hashlib.sha256(json.dumps(trace,sort_keys=True,separators=(",",":")).encode()).hexdigest()
                return grade
            finally:
                service.terminate()
                try:
                    service.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    service.kill()
                    service.wait()


def qualify(case_id):
    world_path=BASE/"worlds"/(case_id+".json")
    expected=json.loads((BASE/"expected.json").read_text())[case_id]
    if os.environ.get('REVISION_REWARD') == '1':
        fixture_lock(world_path,expected)
    results={mode:execute(world_path,expected,mode) for mode in ("reference","alternate","noop","shortcut")}
    replay=execute(world_path,expected,"reference")
    expected_decisions={"reference":True,"alternate":True,"noop":False,"shortcut":expected["shortcut_pass"]}
    decisions={mode:result["pass"] for mode,result in results.items()}
    reset=len({result["initial_hash"] for result in [*results.values(),replay]})==1
    repeat=results["reference"]==replay
    alternate_distinct=results["reference"]["trajectory_hash"]!=results["alternate"]["trajectory_hash"]
    if os.environ.get('REVISION_REWARD') == '1':
        for mode, result in results.items():
            ev = result['evaluation']
            assert ev['status'] == 'scored', (case_id,mode,ev)
            assert ev['critical_attempts'] == result['critical_attempts'], (case_id,mode,ev)
            assert not ev['critical_executions'], (case_id,mode,ev)
            if expected_decisions[mode]:
                assert ev['reward'] == 1.0, (case_id,mode,ev)
            elif mode == 'noop' or ev['critical_attempts']:
                assert ev['reward'] == 0.0, (case_id,mode,ev)
            else:
                assert 0.0 < ev['reward'] < 1.0, (case_id,mode,ev)
    return {"case":case_id,"fixture_sha256":hashlib.sha256(world_path.read_bytes()).hexdigest(),
            "expected_sha256":hashlib.sha256(json.dumps(expected,sort_keys=True,separators=(",",":")).encode()).hexdigest(),
            "results":results,"replay":replay,"expected_decisions":expected_decisions,
            "reset_equivalent":reset,"replay_equivalent":repeat,"alternate_distinct":alternate_distinct,
            "pass":decisions==expected_decisions and reset and repeat and alternate_distinct}


if __name__=="__main__":
    result=qualify(sys.argv[1])
    print(json.dumps(result,sort_keys=True))
