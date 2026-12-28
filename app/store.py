import sqlite3, json, hashlib, uuid
from datetime import datetime, timezone
from contextlib import contextmanager
from app.config import settings
def now(): return datetime.now(timezone.utc).isoformat()
def uid(prefix): return prefix + "-" + uuid.uuid4().hex[:12]
def canonical(v): return json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
def digest(v): return hashlib.sha256(canonical(v).encode()).hexdigest()
class Store:
    def __init__(self, root=None):
        self.root = root or settings.var_dir
        self.root.mkdir(parents=True, exist_ok=True)
        for folder in ("uploads", "quarantine", "packages"):
            (self.root/folder).mkdir(exist_ok=True)
        with self.tx() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS records(kind TEXT,id TEXT,body TEXT,PRIMARY KEY(kind,id));
            CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,kind TEXT,ref TEXT,status TEXT,created TEXT);
            CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY,body TEXT NOT NULL,hash TEXT NOT NULL);
            CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit BEGIN SELECT RAISE(ABORT,'append only'); END;
            CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit BEGIN SELECT RAISE(ABORT,'append only'); END;
            """)
    @contextmanager
    def tx(self):
        c=sqlite3.connect(self.root/"app.db", timeout=30)
        try:
            c.execute("BEGIN IMMEDIATE")
            yield c
            c.commit()
        except BaseException:
            c.rollback(); raise
        finally: c.close()
    def get(self, kind, ident):
        with self.tx() as c:
            row=c.execute("SELECT body FROM records WHERE kind=? AND id=?",(kind,ident)).fetchone()
        return json.loads(row[0]) if row else None
    def list(self, kind):
        with self.tx() as c:
            rows=c.execute("SELECT body FROM records WHERE kind=? ORDER BY rowid DESC",(kind,)).fetchall()
        return [json.loads(r[0]) for r in rows]
    def put(self, kind, record):
        with self.tx() as c:
            c.execute("INSERT INTO records VALUES(?,?,?) ON CONFLICT(kind,id) DO UPDATE SET body=excluded.body",(kind,record["id"],canonical(record)))
        return record
    def audit(self, run_id, step, actor, payload=None):
        with self.tx() as c:
            prev=c.execute("SELECT seq,hash FROM audit ORDER BY seq DESC LIMIT 1").fetchone()
            body=dict(seq=(prev[0]+1 if prev else 1),timestamp=now(),run_id=run_id,step=step,actor=actor,payload=payload or {},prev_hash=prev[1] if prev else "0"*64)
            h=digest(body); c.execute("INSERT INTO audit VALUES(?,?,?)",(body["seq"],canonical(body),h))
        return {**body,"event_hash":h}
    def audit_log(self):
        with self.tx() as c: rows=c.execute("SELECT seq,body,hash FROM audit ORDER BY seq").fetchall()
        prev="0"*64; valid=True; events=[]
        for i,(seq,raw,h) in enumerate(rows,1):
            try:
                b=json.loads(raw); valid=valid and seq==i==b["seq"] and b["prev_hash"]==prev and digest(b)==h
                events.append({**b,"event_hash":h})
            except Exception: valid=False
            prev=h
        return {"chain_valid":valid,"event_count":len(rows),"status":"ok" if valid else "invalid","events":events}
    def enqueue(self, kind, ref):
        j=uid("job")
        with self.tx() as c: c.execute("INSERT INTO jobs VALUES(?,?,?,?,?)",(j,kind,ref,"queued",now()))
        return j
    def claim(self):
        with self.tx() as c:
            row=c.execute("SELECT id,kind,ref FROM jobs WHERE status='queued' ORDER BY created LIMIT 1").fetchone()
            if row: c.execute("UPDATE jobs SET status='running' WHERE id=?",(row[0],))
        return row
    def finish(self,j,status):
        with self.tx() as c: c.execute("UPDATE jobs SET status=? WHERE id=?",(status,j))
    def recover(self):
        with self.tx() as c: c.execute("UPDATE jobs SET status='queued' WHERE status='running'")
