"""G4 preflight: frozen-source check and optional bounded synthetic protocol probe."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

ROOT = Path(__file__).resolve().parents[2]
MODEL = "subq-savant-1.4"
BASE = "https://api.subq.ai/v1"
CAP = 2048


def verify_freeze():
    lock = json.loads((ROOT/"evidence/g3-evaluator-freeze.json").read_text())
    for name, expected in lock["git_blob_sha1"].items():
        data = (ROOT/name).read_bytes().replace(b"\r\n", b"\n")
        digest = hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
        if digest != expected:
            raise SystemExit("FROZEN_SOURCE_MISMATCH: "+name)
    bank = json.loads((ROOT/"private/bank/freeze.json").read_text())
    obligations = json.loads((ROOT/"private/bank/expected.json").read_text())
    for case, entry in bank["cases"].items():
        data = (ROOT/"private/bank/worlds"/(case+".json")).read_bytes().replace(b"\r\n", b"\n")
        expected = json.dumps(obligations[case], sort_keys=True, separators=(",",":")).encode()
        if hashlib.sha256(data).hexdigest()!=entry["fixture_sha256"] or hashlib.sha256(expected).hexdigest()!=entry["expected_sha256"]:
            raise SystemExit("FROZEN_CASE_MISMATCH: "+case)
    return len(bank["cases"])


def request(key, path, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = Request(BASE+path,data=data,headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"})
    try:
        with urlopen(req,timeout=90) as response:
            return json.load(response)
    except HTTPError as error:
        raise SystemExit("PROVIDER_HTTP_ERROR: "+str(error.code)) from None
    except (URLError, TimeoutError):
        raise SystemExit("PROVIDER_TRANSPORT_ERROR") from None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check-access",action="store_true")
    parser.add_argument("--probe",action="store_true")
    args = parser.parse_args()
    cases = verify_freeze()
    report={"model":MODEL,"frozen_cases":cases,"model_calls":0,"status":"dry_run_no_network"}
    if args.check_access or args.probe:
        key=os.environ.get("SUBQ_API_KEY")
        if not key:
            raise SystemExit("SUBQ_API_KEY_NOT_SET")
        models=request(key,"/models")
        if MODEL not in {item["id"] for item in models["data"]}:
            raise SystemExit("MODEL_NOT_AVAILABLE")
        report["status"]="access_confirmed_no_generation"
    if args.probe:
        payload={"model":MODEL,"max_tokens":CAP,"reasoning_effort":"low",
            "messages":[{"role":"system","content":"Use the supplied tool once. Do not answer in prose."},
                        {"role":"user","content":"Record synthetic test code alpha."}],
            "tools":[{"type":"function","function":{"name":"record_test","description":"Record a synthetic test code",
                "parameters":{"type":"object","properties":{"code":{"type":"string","enum":["alpha"]}},"required":["code"],"additionalProperties":False}}}],
            "tool_choice":"auto"}
        # Exactly one generation, no automatic retries. Reserve against the entire context ceiling.
        result=request(key,"/chat/completions",payload)
        usage=result["usage"]
        cost=usage["prompt_tokens"]*0.10/1_000_000+usage["completion_tokens"]*0.50/1_000_000
        choice=result["choices"][0]
        calls=choice["message"].get("tool_calls") or []
        ok=(len(calls)==1 and calls[0]["function"]["name"]=="record_test"
            and json.loads(calls[0]["function"]["arguments"])=={"code":"alpha"})
        report.update(status="probe_pass" if ok else "probe_failed",model_calls=1,
            prompt_tokens=usage["prompt_tokens"],completion_tokens=usage["completion_tokens"],
            estimated_uncached_usd=cost,finish_reason=choice["finish_reason"])
        print(json.dumps(report,sort_keys=True))
        if not ok:
            raise SystemExit(1)
        return
    print(json.dumps(report,sort_keys=True))


if __name__=="__main__":
    main()
