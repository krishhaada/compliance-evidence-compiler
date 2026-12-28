"""Run an actual local offline synthetic assessment in a temporary database and record its output."""
import sys,json,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from app.api import create_app
from app.engine import work_once,report
from app.store import Store,digest
from app.config import ROOT,settings
def main():
    if settings.model_mode!="offline": raise SystemExit("Set MODEL_MODE=offline to record this demo")
    with tempfile.TemporaryDirectory() as d:
        s=Store(Path(d));c=TestClient(create_app(s,start_worker=False))
        c.post("/api/session",json={"role":"Contributor"}).raise_for_status()
        a=c.post("/api/assessments",json={"name":"Recorded synthetic assessment","framework_id":"nist-csf-2-subset"}).json()
        ref=a["id"];c.post(f"/api/assessments/{ref}/demo-evidence").raise_for_status()
        while work_once(s): pass
        c.post(f"/api/assessments/{ref}/run").raise_for_status()
        while work_once(s): pass
        a=c.get(f"/api/assessments/{ref}").json()
        assert a["status"]=="held_for_approval"
        expected=json.loads((ROOT/"eval/golden.json").read_text())["expected"]
        actual={f["control_id"]:f["verdict"] for f in a["findings"]}
        record={"recording_type":"actual offline synthetic run; not live AI","assessment":a,"audit":s.audit_log(),"source_manifest":[{"filename":e["filename"],"sha256":e["sha256"]} for e in s.list("evidence")],"expected":expected,"actual":actual,"matches":sum(expected[k]==v for k,v in actual.items()),"total":len(expected)}
        wrapper={"sha256":digest(record),"record":record}
        (ROOT/"eval/recorded-demo.json").write_text(json.dumps(wrapper,indent=2))
        print(f"Golden verdicts: {record['matches']}/{record['total']}; audit valid: {record['audit']['chain_valid']}")
if __name__=="__main__": main()
