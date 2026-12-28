import json, sqlite3, io
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from app.api import create_app
from app.store import Store
from app.engine import work_once,report
from app.config import ROOT,settings
from app.screening import parse_file
from app.retrieval import validate_citations
from app.modelclient import Budget,BudgetExceeded
@pytest.fixture
def env(tmp_path):
    s=Store(tmp_path); c=TestClient(create_app(s,start_worker=False)); return s,c
def role(c,r): assert c.post("/api/session",json={"role":r}).status_code==200
def drain(s):
    while work_once(s): pass
def create(c,scope=None):
    role(c,"Contributor")
    r=c.post("/api/assessments",json={"name":"Synthetic run","framework_id":"nist-csf-2-subset","scope":scope or []})
    assert r.status_code==200,r.text
    return r.json()["id"]
def run(c,s,aid):
    assert c.post(f"/api/assessments/{aid}/run").status_code==200; drain(s)
    a=c.get(f"/api/assessments/{aid}").json(); assert a["status"]=="held_for_approval",a
    return a
def test_end_to_end(env):
    s,c=env; aid=create(c)
    assert c.post(f"/api/assessments/{aid}/demo-evidence").status_code==200
    assert c.post(f"/api/assessments/{aid}/run").status_code==409
    drain(s); a=run(c,s,aid)
    fs={f["control_id"]:f for f in a["findings"]}
    print({k:v["verdict"] for k,v in fs.items()})
    assert len(fs)==20
    assert fs["GV.OC-01"]["verdict"]=="adequate"
    assert fs["GV.RR-01"]["verdict"]=="partial"
    assert fs["PR.AA-03"]["conflicts"]
    assert fs["RC.RP-01"]["verdict"]=="partial"
    assert "restore test performed" in fs["RC.RP-01"]["missing_elements"]
    assert fs["DE.CM-09"]["verdict"]=="missing"
    assert fs["PR.AA-05"]["verdict"]=="partial"
    assert c.get(f"/api/assessments/{aid}/package/package.json").status_code==403
    role(c,"Viewer")
    assert c.post(f"/api/assessments/{aid}/approve",json={"comment":"no"}).status_code==403
    role(c,"Reviewer")
    assert c.post(f"/api/assessments/{aid}/approve",json={"comment":"Reviewed synthetic evidence"}).status_code==200
    assert c.get(f"/api/assessments/{aid}/package/package.json").json()["status"]=="approved"
    assert c.get(f"/api/assessments/{aid}/package/report.md").status_code==200
    assert c.get("/api/audit").json()["chain_valid"]
    assert TestClient(create_app(Store(s.root),start_worker=False)).get(f"/api/assessments/{aid}").json()["status"]=="approved"
def test_missing_and_scope(env):
    s,c=env; a=run(c,s,create(c,["Detect"]))
    assert len(a["findings"])==3 and all(f["verdict"]=="missing" for f in a["findings"])
def test_injection_and_abuse():
    for name in ["hidden-evidence.docx","hidden-evidence.pdf","hidden-framework.docx","abuse.txt"]:
        p=ROOT/"data/safety"/name; r=parse_file(name,p.read_bytes()); assert r.quarantined and not r.pages,(name,r)
def test_invalid_inputs():
    assert parse_file("x.exe",b"data").quarantined
    assert parse_file("x.md",b"").quarantined
    assert parse_file("x.md",b"x"*(1024*1024+1),1).quarantined
    w=PdfWriter();w.add_blank_page(width=100,height=100);w.encrypt("secret"); b=io.BytesIO();w.write(b)
    assert parse_file("x.pdf",b.getvalue()).quarantined
def test_redaction():
    p=ROOT/"data/evidence/private-example.md"; r=parse_file(p.name,p.read_bytes())
    assert not r.quarantined and r.redactions==2 and "example.invalid" not in r.pages[0]["text"] and "sk-SYNTHETIC" not in r.pages[0]["text"]
def test_citation_validation():
    with pytest.raises(ValueError):validate_citations([{"element":"x","citations":[{"evidence_id":"fake","chunk_id":"fake","passage":"x"}]}],[],["x"])
def test_budget():
    with pytest.raises(BudgetExceeded): Budget(10).reserve("x",30)
def test_stale(env):
    s,c=env; aid=create(c,["Govern"])
    c.post(f"/api/assessments/{aid}/demo-evidence");drain(s);run(c,s,aid)
    e=c.get(f"/api/assessments/{aid}/evidence").json()[0]
    assert c.patch(f"/api/evidence/{e['id']}",json={"review_date":"2026-12-01","approver":"Test","owner":"Test"}).status_code==200
    assert c.get(f"/api/assessments/{aid}").json()["stale"]
    role(c,"Reviewer");assert c.post(f"/api/assessments/{aid}/approve",json={"comment":"blocked"}).status_code==409
def test_framework_import(env):
    s,c=env;role(c,"Contributor")
    p=ROOT/"data/frameworks/northwind-v1.docx"
    r=c.post("/api/frameworks?name=Test&version=1",files={"file":(p.name,p.read_bytes())});assert r.status_code==200
    ident=r.json()["id"];drain(s)
    assert c.get("/api/frameworks/"+ident).json()["status"]=="draft"
    assert c.post("/api/frameworks/"+ident+"/publish",json={"comment":"no"}).status_code==403
    role(c,"Reviewer");assert c.post("/api/frameworks/"+ident+"/publish",json={"comment":"reviewed"}).status_code==200
def test_audit_tamper(env):
    s,c=env; assert s.audit_log()["chain_valid"]
    con=sqlite3.connect(s.root/"app.db")
    with pytest.raises(sqlite3.DatabaseError): con.execute("UPDATE audit SET hash='x' WHERE seq=1")
    con.execute("DROP TRIGGER audit_no_update");con.execute("UPDATE audit SET hash='x' WHERE seq=1");con.commit();con.close()
    assert not s.audit_log()["chain_valid"]
def test_quarantine_excluded(env):
    s,c=env; aid=create(c,["Identify"])
    p=ROOT/"data/safety/hidden-evidence.docx"
    c.post(f"/api/assessments/{aid}/evidence",files={"files":(p.name,p.read_bytes())});drain(s)
    assert c.get(f"/api/assessments/{aid}/evidence").json()[0]["status"]=="quarantined"
    assert all(f["verdict"]=="missing" for f in run(c,s,aid)["findings"])
def test_retry_no_network(monkeypatch):
    import app.modelclient as m
    from app.models import Classification
    attempts=[]
    async def fail(*args): raise TimeoutError()
    monkeypatch.setattr(m,"_request",fail); monkeypatch.setattr(m.time,"sleep",lambda _:None)
    with pytest.raises(TimeoutError): m.call("test",{},Classification,Budget(100000),attempts.append,100)
    assert len(attempts)==settings.max_retries+1
def test_cross_origin_and_role_header(env):
    s,c=env
    assert c.post("/api/session",json={"role":"Reviewer"},headers={"Origin":"https://example.invalid"}).status_code==403
    assert c.post("/api/assessments",json={"name":"no","framework_id":"nist-csf-2-subset"},headers={"x-dev-role":"Reviewer"}).status_code==403
