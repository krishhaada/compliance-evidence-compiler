import os,json,hmac,hashlib,secrets,time,threading
from contextlib import asynccontextmanager
from pathlib import Path
from datetime import date
from typing import Literal
from fastapi import FastAPI,HTTPException,Request,UploadFile,File,Response
from fastapi.responses import PlainTextResponse,FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field
from app.config import ROOT,settings
from app.store import Store,now,uid,digest
from app.engine import seed,store_upload,work_once,evidence_for,TERMINAL,verify_framework,mark_stale,report,AS_OF
from app.screening import redact
from app.models import Control
def create_app(store=None,start_worker=True):
    s=store or Store(); seed(s)
    secret_path=s.root/"session.secret"
    if settings.session_secret: secret=settings.session_secret.encode()
    else:
        try:
            fd=os.open(secret_path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
            with os.fdopen(fd,"wb") as f: f.write(secrets.token_bytes(32))
        except FileExistsError: pass
        secret=secret_path.read_bytes()
    lock=threading.RLock()
    @asynccontextmanager
    async def lifespan(app):
        stop=threading.Event()
        def worker():
            s.recover()
            while not stop.is_set():
                if not work_once(s): stop.wait(.25)
        t=threading.Thread(target=worker,daemon=True)
        if start_worker: t.start()
        yield
        stop.set()
        if start_worker: t.join(timeout=2)
    app=FastAPI(title="Compliance Evidence Compiler",version="2.0.0",lifespan=lifespan)
    app.state.store=s
    def token(role):
        payload=f"{role}.{int(time.time())+43200}"
        return payload+"."+hmac.new(secret,payload.encode(),hashlib.sha256).hexdigest()
    def role(req):
        if settings.auth_mode!="dev": raise HTTPException(403,"Local dev auth only; Entra not configured")
        t=req.cookies.get("cec_session","")
        try:
            r,expiry,sig=t.split("."); p=f"{r}.{expiry}"
            if r in {"Viewer","Contributor","Reviewer"} and int(expiry)>time.time() and hmac.compare_digest(sig,hmac.new(secret,p.encode(),hashlib.sha256).hexdigest()): return r
        except (ValueError,TypeError): pass
        return "Viewer"
    @app.middleware("http")
    async def local_only(req,call_next):
        # Restrict browser origin and Host to local development, preventing cross-origin role switching.
        from starlette.responses import JSONResponse
        host=req.url.hostname
        if host not in {"localhost","127.0.0.1","::1","testserver"}: return JSONResponse({"detail":"Local application only"},403)
        origin=req.headers.get("origin")
        if req.method not in {"GET","HEAD","OPTIONS"} and origin:
            from urllib.parse import urlparse
            u=urlparse(origin)
            if u.hostname!=host or u.port!=req.url.port or u.scheme!=req.url.scheme: return JSONResponse({"detail":"Cross-origin writes blocked"},403)
        return await call_next(req)
    def require(req,*allowed):
        r=role(req)
        if r not in allowed:
            s.audit("auth","access_denied",r,{"allowed":list(allowed)}); raise HTTPException(403,"This action requires "+ " or ".join(allowed))
        return r
    def get(kind,ident):
        r=s.get(kind,ident)
        if not r: raise HTTPException(404,kind+" not found")
        return r
    def mutable(a):
        if a["status"] not in {"draft","held_for_approval","failed"}: raise HTTPException(409,"Assessment cannot be changed in current state")
    def show_e(e):
        return {k:v for k,v in e.items() if k!="chunks"}|{"chunk_count":len(e.get("chunks",[]))}
    class Login(BaseModel): role: Literal["Viewer","Contributor","Reviewer"]
    class Create(BaseModel):
        name:str=Field(min_length=1,max_length=120)
        framework_id:str
        scope:list[str]=[]
        as_of:date=AS_OF
    class Meta(BaseModel):
        review_date:str=Field(default="",max_length=10)
        approver:str=Field(default="",max_length=120)
        owner:str=Field(default="",max_length=120)
    class Approve(BaseModel): comment:str=Field(min_length=1,max_length=1000)
    class FrameworkEdit(BaseModel): controls:list[Control]; uncertainties:list[str]=[]
    @app.get("/api/health")
    @app.get("/health")
    def health(): return {"status":"ok","model_mode":settings.model_mode,"auth_mode":settings.auth_mode,"as_of":str(AS_OF)}
    @app.get("/api/session")
    def session(req:Request): return {"role":role(req),"model_mode":settings.model_mode,"as_of":str(AS_OF)}
    @app.post("/api/session")
    def login(body:Login,req:Request,res:Response):
        role(req); res.set_cookie("cec_session",token(body.role),httponly=True,samesite="strict",max_age=43200)
        s.audit("auth","dev_role_switch",body.role); return {"role":body.role,"model_mode":settings.model_mode}
    @app.get("/api/frameworks")
    def frameworks(req:Request): role(req); return [{k:v for k,v in f.items() if k!="source_pages"} for f in s.list("framework")]
    @app.get("/api/frameworks/{ident}")
    def framework(ident:str,req:Request): role(req); return get("framework",ident)
    @app.post("/api/frameworks")
    async def upload_fw(req:Request,file:UploadFile=File(...),name:str="Uploaded framework",version:str="1.0"):
        require(req,"Contributor","Reviewer")
        raw=await file.read(settings.max_file_size_mb*1024*1024+1)
        try: return store_upload(s,None,file.filename or "unknown",raw,{"name":redact(name[:120]),"version":redact(version[:30])},kind="framework")
        except ValueError as e: raise HTTPException(400,str(e))
    @app.put("/api/frameworks/{ident}")
    def edit_fw(ident:str,body:FrameworkEdit,req:Request):
        require(req,"Reviewer")
        with lock:
            f=get("framework",ident)
            if f["status"]!="draft": raise HTTPException(409,"Only draft frameworks can be edited")
            f.update(body.model_dump())
            try: verify_framework(f)
            except ValueError as e: raise HTTPException(422,str(e))
            s.put("framework",f); s.audit(ident,"framework_edited","Reviewer"); return f
    @app.post("/api/frameworks/{ident}/publish")
    def publish_fw(ident:str,body:Approve,req:Request):
        require(req,"Reviewer")
        if not body.comment.strip(): raise HTTPException(422,"Review comment required")
        with lock:
            f=get("framework",ident)
            if f["status"]!="draft": raise HTTPException(409,"Framework is not a draft")
            verify_framework(f); f.update(status="published",approved_by="Reviewer",approval_comment=redact(body.comment)); s.put("framework",f); s.audit(ident,"publish_framework","Reviewer",{"control_count":len(f["controls"])}); return f
    @app.get("/api/assessments")
    def assessments(req:Request): role(req); return s.list("assessment")
    @app.post("/api/assessments")
    def create(body:Create,req:Request):
        actor=require(req,"Contributor","Reviewer"); f=get("framework",body.framework_id)
        if f["status"]!="published": raise HTTPException(409,"Choose a published framework")
        domains=sorted({c["domain"] for c in f["controls"]})
        scope=body.scope or domains
        if not set(scope)<=set(domains): raise HTTPException(422,"Unknown domain")
        if not body.name.strip(): raise HTTPException(422,"Name required")
        a=dict(id=uid("run"),name=redact(body.name.strip()),framework_id=f["id"],framework_name=f["name"],framework_version=f["version"],scope=scope,as_of=str(body.as_of),status="draft",created=now(),findings=[],stale=False)
        s.put("assessment",a); s.audit(a["id"],"create_assessment",actor,{"framework_id":f["id"],"scope":scope}); return a
    @app.get("/api/assessments/{ident}")
    def assessment(ident:str,req:Request): role(req); return get("assessment",ident)
    @app.get("/api/evidence")
    def all_evidence(req:Request): role(req); return [show_e(e) for e in s.list("evidence")]
    @app.get("/api/assessments/{ident}/evidence")
    def evidence(ident:str,req:Request): role(req); get("assessment",ident); return [show_e(e) for e in evidence_for(s,ident)]
    @app.get("/api/evidence/{ident}")
    def evidence_detail(ident:str,req:Request): role(req); return get("evidence",ident)
    @app.post("/api/assessments/{ident}/evidence")
    async def upload(ident:str,req:Request,files:list[UploadFile]=File(...)):
        require(req,"Contributor","Reviewer")
        loaded=[]
        for f in files:
            raw=await f.read(settings.max_file_size_mb*1024*1024+1)
            if len(raw)>settings.max_file_size_mb*1024*1024: raise HTTPException(413,"File exceeds size limit")
            loaded.append((f.filename or "unknown",raw))
        with lock:
            a=get("assessment",ident); mutable(a)
            if len(evidence_for(s,ident))+len(loaded)>settings.max_files_per_assessment: raise HTTPException(400,"File count limit")
            rows=[store_upload(s,ident,n,r) for n,r in loaded]; mark_stale(s,ident); return rows
    @app.post("/api/assessments/{ident}/demo-evidence")
    def demo(ident:str,req:Request):
        require(req,"Contributor","Reviewer")
        with lock:
            mutable(get("assessment",ident)); existing=evidence_for(s,ident)
            manifest=json.loads((ROOT/"data/evidence.json").read_text()); existing_names={e["filename"] for e in existing}; pending=[m for m in manifest if m["filename"] not in existing_names]
            if len(existing)+len(pending)>settings.max_files_per_assessment: raise HTTPException(400,"File count limit")
            rows=[]
            for m in pending:
                meta={k:v for k,v in m.items() if k!="filename"}
                rows.append(store_upload(s,ident,m["filename"],(ROOT/"data/evidence"/m["filename"]).read_bytes(),meta))
            if rows: mark_stale(s,ident)
            return rows
    @app.patch("/api/evidence/{ident}")
    def update_evidence(ident:str,body:Meta,req:Request):
        actor=require(req,"Contributor","Reviewer")
        with lock:
            e=get("evidence",ident); mutable(get("assessment",e["assessment_id"]))
            if e["status"]!="indexed": raise HTTPException(409,"Only indexed evidence can be edited")
            if body.review_date:
                try: date.fromisoformat(body.review_date)
                except ValueError: raise HTTPException(422,"Use ISO date")
            e.update({k:redact(v) for k,v in body.model_dump().items()}); s.put("evidence",e); mark_stale(s,e["assessment_id"]); s.audit(e["assessment_id"],"metadata_edited",actor,{"evidence_id":ident}); return show_e(e)
    @app.post("/api/assessments/{ident}/run")
    def run(ident:str,req:Request):
        actor=require(req,"Contributor","Reviewer")
        with lock:
            a=get("assessment",ident); mutable(a); ev=evidence_for(s,ident)
            if any(e["status"] not in TERMINAL for e in ev): raise HTTPException(409,"Wait for file processing")
            a.update(status="queued",approved_by=None,approval_comment=None); s.put("assessment",a); s.enqueue("assessment",ident); s.audit(ident,"queue_assessment",actor); return a
    @app.get("/api/assessments/{ident}/report.md",response_class=PlainTextResponse)
    def preview(ident:str,req:Request):
        role(req); a=get("assessment",ident)
        if a["status"] not in {"held_for_approval","approved"} or a.get("stale"): raise HTTPException(409,"No current report")
        return report(a)
    @app.post("/api/assessments/{ident}/approve")
    def approve(ident:str,body:Approve,req:Request):
        actor=require(req,"Reviewer")
        with lock:
            a=get("assessment",ident)
            if a["status"]!="held_for_approval" or a.get("stale"): raise HTTPException(409,"A current assessment must be held for approval")
            if not body.comment.strip(): raise HTTPException(422,"Review comment required")
            a.update(status="approved",approved_by=actor,approval_comment=redact(body.comment.strip()),approved_at=now())
            folder=s.root/"packages"/ident; folder.mkdir(exist_ok=True)
            (folder/"package.json").write_text(json.dumps(a,indent=2,ensure_ascii=False)); (folder/"report.md").write_text(report(a))
            s.put("assessment",a); s.audit(ident,"publish_package",actor,{"package_sha256":hashlib.sha256((folder/"package.json").read_bytes()).hexdigest()}); return a
    @app.get("/api/assessments/{ident}/package/{filename}")
    def package(ident:str,filename:Literal["package.json","report.md"],req:Request):
        role(req); a=get("assessment",ident)
        if a["status"]!="approved": raise HTTPException(403,"Reviewer approval required")
        return FileResponse(s.root/"packages"/ident/filename,filename=filename)
    @app.get("/api/audit")
    def audit(req:Request,run_id:str="",actor:str="",step:str=""):
        role(req); result=s.audit_log(); result["events"]=[e for e in result["events"] if (not run_id or e["run_id"]==run_id) and (not actor or e["actor"]==actor) and (not step or e["step"]==step)]; return result
    if (ROOT/"ui/dist/index.html").exists():
        app.mount("/",StaticFiles(directory=ROOT/"ui/dist",html=True),name="ui")
    else:
        @app.get("/")
        def root(): return {"status":"API ready","ui":"Run npm ci && npm run build in ui, then restart"}
    return app
app=create_app()
