"""Local lab only. Never connect to customer or production systems."""
from contextlib import contextmanager
import hashlib
import hmac
import secrets
import sqlite3
import time
from typing import Literal, Annotated
from uuid import uuid4
from pathlib import Path as FilePath

from fastapi import FastAPI, Depends, HTTPException, Request, Path
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict, Field

ITERATIONS = 600_000
STAGES = ("new", "qualified", "approved", "closed")
LeadId = Annotated[int, Path(ge=1, le=2147483647)]
USERS = (
    ("alice","org-a","seller"), ("alex","org-a","seller"),
    ("maria","org-a","manager"), ("admin-a","org-a","admin"),
    ("bruno","org-b","seller"), ("admin-b","org-b","admin"),
)
LEADS = (
    (1,"org-a","alice","Fictional lead A","new"),
    (2,"org-a","alex","Fictional lead B","new"),
    (3,"org-b","bruno","Fictional lead C","new"),
)
DDL = [
    """CREATE TABLE IF NOT EXISTS users (
        username TEXT PRIMARY KEY, org_id TEXT NOT NULL, role TEXT NOT NULL,
        password_hash TEXT NOT NULL, CHECK(role IN ('seller','manager','admin')))""",
    """CREATE TABLE IF NOT EXISTS leads (
        id INTEGER PRIMARY KEY, org_id TEXT NOT NULL, owner TEXT NOT NULL REFERENCES users(username),
        name TEXT NOT NULL, stage TEXT NOT NULL, CHECK(stage IN ('new','qualified','approved','closed')))""",
    """CREATE TABLE IF NOT EXISTS sessions (
        token_hash TEXT PRIMARY KEY, username TEXT NOT NULL REFERENCES users(username),
        expires_at BIGINT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS audit (
        id TEXT PRIMARY KEY, org_id TEXT NOT NULL, actor TEXT NOT NULL,
        event TEXT NOT NULL, record_id INTEGER, ts BIGINT NOT NULL)""",
]
def hash_password(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256",password.encode(),salt,ITERATIONS)
    return salt.hex()+":"+digest.hex()

def verify_password(password, encoded):
    salt, _ = encoded.split(":",1)
    return hmac.compare_digest(hash_password(password,bytes.fromhex(salt)),encoded)

def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()

class DB:
    def __init__(self, url):
        self.url=url
        self.pg=url.startswith(("postgresql://","postgres://"))
    @contextmanager
    def connection(self):
        if self.pg:
            import psycopg
            from psycopg.rows import dict_row
            c=psycopg.connect(self.url,row_factory=dict_row)
        else:
            c=sqlite3.connect(self.url, timeout=10)
            c.row_factory=sqlite3.Row
            c.execute("PRAGMA foreign_keys=ON")
        try:
            yield c
            c.commit()
        except Exception:
            c.rollback()
            raise
        finally:
            c.close()
    def execute(self,c,sql,params=()):
        return c.execute(sql.replace("?","%s") if self.pg else sql,params)
    def seed(self,password):
        with self.connection() as c:
            for ddl in DDL:
                self.execute(c,ddl)
            if not self.execute(c,"SELECT username FROM users LIMIT 1").fetchone():
                for name,org,role in USERS:
                    self.execute(c,"INSERT INTO users VALUES(?,?,?,?)",(name,org,role,hash_password(password)))
                for lead in LEADS:
                    self.execute(c,"INSERT INTO leads VALUES(?,?,?,?,?)",lead)
    def audit(self,c,user,event,record=None):
        self.execute(c,"INSERT INTO audit VALUES(?,?,?,?,?,?)",
                     (uuid4().hex,user["org_id"],user["username"],event,record,int(time.time())))
    def scope(self,user):
        if user["role"] == "seller":
            return "org_id=? AND owner=?", (user["org_id"],user["username"])
        if user["role"] in ("manager","admin"):
            return "org_id=?", (user["org_id"],)
        raise HTTPException(403,"Forbidden")

class Login(BaseModel):
    model_config=ConfigDict(extra="forbid")
    username: str=Field(min_length=1,max_length=64)
    password: str=Field(min_length=1,max_length=128)
class StageUpdate(BaseModel):
    model_config=ConfigDict(extra="forbid")
    stage: Literal["new","qualified","approved","closed"]

def create_app(db_url, demo_password, ttl_seconds=900):
    if not 12<=len(demo_password)<=128:
        raise ValueError("Use a local lab password of 12–128 characters.")
    if not 0<=ttl_seconds<=3600:
        raise ValueError("Invalid lab session lifetime.")
    db=DB(db_url)
    db.seed(demo_password)
    dummy=hash_password(secrets.token_hex(24))
    app=FastAPI(title="Secure CRM Lab",description="Local education only. All data is fictional.")
    bearer=HTTPBearer(auto_error=False)

    @app.middleware("http")
    async def no_store(request: Request,call_next):
        response=await call_next(request)
        response.headers["Cache-Control"]="no-store"
        response.headers["X-Content-Type-Options"]="nosniff"
        return response

    def current_user(credentials: HTTPAuthorizationCredentials|None=Depends(bearer)):
        if credentials is None or len(credentials.credentials)>256:
            raise HTTPException(401,"Authentication required",headers={"WWW-Authenticate":"Bearer"})
        digest=token_hash(credentials.credentials)
        with db.connection() as c:
            row=db.execute(c,"""SELECT u.username,u.org_id,u.role,s.token_hash FROM sessions s
                JOIN users u ON u.username=s.username WHERE s.token_hash=? AND s.expires_at>?""",
                (digest,int(time.time()))).fetchone()
        if row is None:
            raise HTTPException(401,"Authentication required",headers={"WWW-Authenticate":"Bearer"})
        return dict(row)

    @app.get("/",response_class=HTMLResponse)
    def home():
        return HTMLResponse(FilePath(__file__).with_name("dashboard.html").read_text(encoding="utf-8"))

    @app.post("/login")
    def login(body: Login):
        with db.connection() as c:
            user=db.execute(c,"SELECT * FROM users WHERE username=?",(body.username,)).fetchone()
            expected=user["password_hash"] if user else dummy
            valid=verify_password(body.password,expected)
            if not user or not valid:
                if user:
                    db.audit(c,user,"login.denied")
                result=None
            else:
                token=secrets.token_urlsafe(32)
                db.execute(c,"INSERT INTO sessions VALUES(?,?,?)",
                           (token_hash(token),user["username"],int(time.time())+ttl_seconds))
                db.audit(c,user,"login.success")
                result={"access_token":token,"token_type":"bearer","expires_in":ttl_seconds}
        if result is None:
            raise HTTPException(401,"Invalid credentials")
        return result

    @app.post("/logout")
    def logout(user=Depends(current_user)):
        with db.connection() as c:
            db.execute(c,"DELETE FROM sessions WHERE token_hash=?",(user["token_hash"],))
            db.audit(c,user,"logout")
        return {"status":"revoked"}

    @app.get("/me")
    def me(user=Depends(current_user)):
        return {k:user[k] for k in ("username","org_id","role")}

    @app.get("/leads")
    def leads(user=Depends(current_user)):
        clause, args=db.scope(user)
        with db.connection() as c:
            rows=db.execute(c,"SELECT id,owner,name,stage FROM leads WHERE "+clause+" ORDER BY id",args).fetchall()
        return [dict(x) for x in rows]

    @app.get("/leads/{lead_id}")
    def read_lead(lead_id:LeadId,user=Depends(current_user)):
        clause,args=db.scope(user)
        with db.connection() as c:
            row=db.execute(c,"SELECT id,owner,name,stage FROM leads WHERE id=? AND "+clause,
                           (lead_id,*args)).fetchone()
            if not row:
                db.audit(c,user,"lead.read.denied",lead_id)
        if row is None:
            raise HTTPException(404,"Lead not found")
        return dict(row)

    @app.patch("/leads/{lead_id}")
    def update_lead(lead_id:LeadId,body:StageUpdate,user=Depends(current_user)):
        clause,args=db.scope(user)
        with db.connection() as c:
            row=db.execute(c,"SELECT stage FROM leads WHERE id=? AND "+clause,(lead_id,*args)).fetchone()
            if row is None:
                db.audit(c,user,"lead.write.denied",lead_id)
                status=404
            elif STAGES.index(body.stage) not in (STAGES.index(row["stage"]),STAGES.index(row["stage"])+1):
                db.audit(c,user,"lead.transition.denied",lead_id)
                status=409
            else:
                # Conditional mutation prevents stale concurrent changes and scopes the write itself.
                changed=db.execute(c,"UPDATE leads SET stage=? WHERE id=? AND stage=? AND "+clause,
                                   (body.stage,lead_id,row["stage"],*args)).rowcount
                status=200 if changed==1 else 409
                db.audit(c,user,"lead.stage.updated" if status==200 else "lead.transition.denied",lead_id)
        if status!=200:
            raise HTTPException(status,"Lead not found" if status==404 else "Invalid or stale transition")
        return {"id":lead_id,"stage":body.stage}

    @app.get("/audit")
    def audit(user=Depends(current_user)):
        if user["role"]!="admin":
            with db.connection() as c:
                db.audit(c,user,"audit.read.denied")
            raise HTTPException(403,"Forbidden")
        with db.connection() as c:
            rows=db.execute(c,"SELECT org_id,actor,event,record_id,ts FROM audit WHERE org_id=? ORDER BY ts DESC,id LIMIT 100",
                            (user["org_id"],)).fetchall()
        return [dict(x) for x in rows]
    return app
