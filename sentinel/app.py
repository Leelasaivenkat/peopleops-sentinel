"""Local-only FastAPI demo. Never publish this demo authentication to the internet."""
import os, secrets, time, csv, zipfile
from openpyxl.utils.exceptions import InvalidFileException
from pathlib import Path
from fastapi import FastAPI, Request, HTTPException, UploadFile, File, Form
from fastapi.responses import JSONResponse, FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from .store import Store, Conflict, Missing
from .domain import SCHEMAS, RULES

ROOT=Path(__file__).resolve().parents[1]
ACTORS={'analyst':('Asha · Analyst','analyst'),'reviewer':('Dev · Reviewer','reviewer')}
def create_app(db_path=None):
    db_path=db_path or os.environ.get('SENTINEL_DB',str(ROOT/'state.db'))
    store=Store(db_path)
    app=FastAPI(title='PeopleOps Sentinel',version='1.0.0')
    sessions={}
    app.state.store=store
    @app.exception_handler(ValueError)
    async def bad(request,exc): return JSONResponse({'detail':str(exc)},status_code=400)
    @app.exception_handler(Conflict)
    async def conflict(request,exc): return JSONResponse({'detail':str(exc)},status_code=409)
    @app.exception_handler(Missing)
    async def missing(request,exc): return JSONResponse({'detail':str(exc)},status_code=404)
    @app.middleware('http')
    async def headers(request,call_next):
        response=await call_next(request)
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['X-Frame-Options']='DENY'
        response.headers['Referrer-Policy']='no-referrer'
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'"
        if request.url.path.startswith('/api/'): response.headers['Cache-Control']='no-store'
        return response
    def user(req,role=None,write=False):
        token=req.cookies.get('sentinel_session')
        session=sessions.get(token)
        if session is None or session['expires']<time.time(): raise HTTPException(401,'Choose a demo identity')
        if role and session['role']!=role: raise HTTPException(403,'This action requires '+role+' role')
        if write and not secrets.compare_digest(req.headers.get('X-CSRF-Token',''),session['csrf']): raise HTTPException(403,'Missing or invalid session request token')
        return session
    @app.get('/')
    def index(): return FileResponse(ROOT/'static'/'index.html')
    @app.get('/api/session')
    def session(req:Request):
        s=user(req); return {k:s[k] for k in ['actor','role','csrf']}
    @app.post('/api/demo-login/{identity}')
    def login(identity:str,req:Request):
        if identity not in ACTORS: raise HTTPException(404,'Unknown demo identity')
        # Only a same-origin browser can set/read the session; no real authentication claimed.
        if req.headers.get('sec-fetch-site','same-origin') not in ('same-origin','none'): raise HTTPException(403,'Cross-origin request')
        # This role switch is intentional in local demo, not a security boundary for real users.
        token=secrets.token_urlsafe(32); actor,role=ACTORS[identity]
        previous=req.cookies.get('sentinel_session'); sessions.pop(previous,None)
        session={'actor':actor,'role':role,'csrf':secrets.token_urlsafe(24),'expires':time.time()+3600}
        sessions[token]=session
        res=JSONResponse({k:session[k] for k in ['actor','role','csrf']})
        res.set_cookie('sentinel_session',token,httponly=True,samesite='strict',max_age=3600,path='/')
        return res
    @app.get('/api/runs')
    def runs(req:Request): user(req); return store.list()
    @app.post('/api/runs/demo',status_code=201)
    def demo(req:Request):
        u=user(req,'analyst',True); return {'id':store.add_demo(u['actor'])}
    @app.post('/api/runs/import',status_code=201)
    async def import_run(req:Request,name:str=Form(...),period:str=Form(...),
         employees:UploadFile=File(...),attendance:UploadFile=File(...),leave:UploadFile=File(...),payroll:UploadFile=File(...),job_changes:UploadFile=File(...)):
        u=user(req,'analyst',True)
        files={}
        for kind,f in [('employees',employees),('attendance',attendance),('leave',leave),('payroll',payroll),('job_changes',job_changes)]:
            raw=await f.read(8_000_001)
            if len(raw)>8_000_000: raise HTTPException(413,'Each file limited to 8 MB')
            files[kind]=(f.filename or '',raw)
        try: return {'id':store.add_run(name,period,files,u['actor'])}
        except (UnicodeError, OSError, EOFError, csv.Error, InvalidFileException, KeyError) as e: raise HTTPException(400,'Unreadable file; use UTF-8 CSV or valid .xlsx') from e
        except zipfile.BadZipFile as e: raise HTTPException(400,'Invalid workbook') from e
    @app.get('/api/runs/{run_id}')
    def dashboard(run_id:int,req:Request): user(req); return store.dashboard(run_id)
    class ProposalInput(BaseModel):
        flag_id:str
        reason:str
        confirmed:bool
        version:int
    @app.post('/api/runs/{run_id}/proposals',status_code=201)
    def propose(run_id:int,body:ProposalInput,req:Request):
        u=user(req,'analyst',True)
        return {'id':store.propose(run_id,body.flag_id,body.reason,body.confirmed,body.version,u['actor'])}
    class ReviewInput(BaseModel):
        decision:str
        reason:str
    @app.post('/api/runs/{run_id}/proposals/{pid}/review')
    def review(run_id:int,pid:int,body:ReviewInput,req:Request):
        u=user(req,'reviewer',True)
        return {'status':store.review(run_id,pid,body.decision,body.reason,u['actor'])}
    @app.get('/api/runs/{run_id}/export')
    def export(run_id:int,req:Request):
        user(req)
        return Response(store.export(run_id),media_type='application/zip',headers={'Content-Disposition':f'attachment; filename="sentinel-run-{run_id}.zip"'})
    @app.get('/api/schema')
    def schema(): return {'schemas':SCHEMAS,'rules':RULES}
    app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')
    return app
app=create_app()
