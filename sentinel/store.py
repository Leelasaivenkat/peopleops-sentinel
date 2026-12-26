"""SQLite transaction boundary. This local demonstration has one shared workspace."""
import sqlite3, json, hashlib, io, zipfile, csv
from datetime import datetime, timezone
from pathlib import Path
from .domain import SCHEMAS, parse_file, validate_dataset, reconcile, summary, csv_bytes, make_demo

def now(): return datetime.now(timezone.utc).isoformat(timespec='milliseconds')
def dump(x): return json.dumps(x,separators=(',',':'),sort_keys=True)
class Conflict(Exception): pass
class Missing(Exception): pass

class Store:
    def __init__(self,path):
        self.path=str(path)
        with self.connect() as c:
            c.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS runs (
              id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, period TEXT NOT NULL,
              original_json TEXT NOT NULL, current_json TEXT NOT NULL, originals_zip BLOB NOT NULL,
              source_manifest TEXT NOT NULL, created_at TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS proposals (
              id INTEGER PRIMARY KEY AUTOINCREMENT, run_id INTEGER NOT NULL REFERENCES runs(id),
              flag_id TEXT NOT NULL, line_id TEXT NOT NULL, field TEXT NOT NULL,
              old_value TEXT NOT NULL, new_value TEXT NOT NULL, reason TEXT NOT NULL,
              proposer TEXT NOT NULL, proposed_at TEXT NOT NULL,
              status TEXT NOT NULL CHECK(status IN ('pending','approved','rejected')),
              reviewer TEXT, reviewed_at TEXT, review_reason TEXT
            );
            CREATE UNIQUE INDEX IF NOT EXISTS one_pending_per_flag ON proposals(run_id,flag_id) WHERE status='pending';
            CREATE TABLE IF NOT EXISTS audit (
              id INTEGER PRIMARY KEY AUTOINCREMENT, run_id INTEGER NOT NULL REFERENCES runs(id),
              proposal_id INTEGER REFERENCES proposals(id), action TEXT NOT NULL, actor TEXT NOT NULL,
              timestamp TEXT NOT NULL, line_id TEXT, field TEXT, old_value TEXT, new_value TEXT, reason TEXT NOT NULL
            );
            CREATE TRIGGER IF NOT EXISTS retain_audit_on_update BEFORE UPDATE ON audit BEGIN SELECT RAISE(ABORT,'audit is append-only'); END;
            CREATE TRIGGER IF NOT EXISTS retain_audit_on_delete BEFORE DELETE ON audit BEGIN SELECT RAISE(ABORT,'audit is append-only'); END;
            CREATE TRIGGER IF NOT EXISTS immutable_import BEFORE UPDATE OF original_json,originals_zip,source_manifest ON runs
              BEGIN SELECT RAISE(ABORT,'original import is immutable'); END;
            """)
    def connect(self):
        c=sqlite3.connect(self.path,timeout=8); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON');return c
    def add_run(self,name,period,files,actor):
        if not name.strip() or len(name)>100: raise ValueError('Run name required (1–100 characters)')
        if set(files)!=set(SCHEMAS): raise ValueError('Exactly five named input files required')
        data={k:parse_file(k,*files[k]) for k in SCHEMAS}
        validate_dataset(data,period)
        manifest={}; stream=io.BytesIO()
        with zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED) as out:
            for kind,(filename,raw) in files.items():
                safe=kind+('.xlsx' if filename.lower().endswith('.xlsx') else '.csv')
                out.writestr(safe,raw)
                manifest[kind]={'filename':safe,'original_name':Path(filename).name[:160],'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw),'records':len(data[kind])}
        with self.connect() as c:
            when=now()
            run_id=c.execute('INSERT INTO runs(name,period,original_json,current_json,originals_zip,source_manifest,created_at) VALUES(?,?,?,?,?,?,?)',
                      (name,period,dump(data),dump(data),stream.getvalue(),dump(manifest),when)).lastrowid
            c.execute('INSERT INTO audit(run_id,action,actor,timestamp,reason) VALUES(?,?,?,?,?)',(run_id,'imported',actor,when,'Validated five sources; original bytes preserved.'))
            return run_id
    def add_demo(self,actor):
        data=make_demo()
        return self.add_run('December 2026 · Synthetic payroll','2026-12',{k:(k+'.csv',csv_bytes(k,v)) for k,v in data.items()},actor)
    def get(self,c,run_id):
        run=c.execute('SELECT * FROM runs WHERE id=?',(run_id,)).fetchone()
        if run is None: raise Missing('Run not found')
        return run
    def list(self):
        with self.connect() as c: return [dict(x) for x in c.execute('SELECT id,name,period,created_at,version FROM runs ORDER BY id DESC')]
    def dashboard(self,run_id):
        with self.connect() as c:
            c.execute('BEGIN')
            row=self.get(c,run_id); data=json.loads(row['current_json'])
            original=json.loads(row['original_json'])
            proposals=[dict(x) for x in c.execute('SELECT * FROM proposals WHERE run_id=? ORDER BY id DESC',(run_id,))]
            return {'id':row['id'],'name':row['name'],'version':row['version'],'summary':summary(data,row['period']),
                    'baseline':summary(original,row['period']),'flags':reconcile(data,row['period']),
                    'proposals':proposals,'manifest':json.loads(row['source_manifest']),
                    'audit':[dict(x) for x in c.execute('SELECT * FROM audit WHERE run_id=? ORDER BY id DESC',(run_id,))]}
    def propose(self,run_id,flag_id,reason,confirmed,version,actor):
        if len(reason.strip())<12 or len(reason)>500: raise ValueError('Provide a specific verification reason (12–500 characters)')
        if confirmed is not True: raise ValueError('Confirm that the source evidence was reviewed')
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            run=self.get(c,run_id)
            if run['version']!=version: raise Conflict('The payroll changed. Refresh before proposing.')
            data=json.loads(run['current_json'])
            flag=next((f for f in reconcile(data,run['period']) if f['flag_id']==flag_id),None)
            if flag is None: raise Conflict('Flag no longer exists; refresh')
            if flag['suggested']==flag['old'] or not flag['suggested']: raise Conflict('No verified replacement available; request corrected source data')
            when=now()
            try:
                pid=c.execute("""INSERT INTO proposals(run_id,flag_id,line_id,field,old_value,new_value,reason,proposer,proposed_at,status)
                     VALUES(?,?,?,?,?,?,?,?,?,'pending')""",(run_id,flag_id,flag['line_id'],flag['field'],flag['old'],flag['suggested'],reason.strip(),actor,when)).lastrowid
            except sqlite3.IntegrityError as e: raise Conflict('This flag already has a pending proposal') from e
            c.execute('INSERT INTO audit(run_id,proposal_id,action,actor,timestamp,line_id,field,old_value,new_value,reason) VALUES(?,?,?,?,?,?,?,?,?,?)',
                      (run_id,pid,'proposed',actor,when,flag['line_id'],flag['field'],flag['old'],flag['suggested'],reason.strip()))
            return pid
    def review(self,run_id,pid,decision,reason,actor):
        if decision not in ('approve','reject'): raise ValueError('Invalid decision')
        if len(reason.strip())<12 or len(reason)>500: raise ValueError('Provide a reviewer rationale (12–500 characters)')
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            run=self.get(c,run_id)
            proposal=c.execute('SELECT * FROM proposals WHERE run_id=? AND id=?',(run_id,pid)).fetchone()
            if proposal is None: raise Missing('Proposal not found')
            if proposal['status']!='pending': raise Conflict('Already reviewed')
            if actor==proposal['proposer']: raise Conflict('A distinct reviewer is required')
            if decision=='approve':
                data=json.loads(run['current_json'])
                flag=next((f for f in reconcile(data,run['period']) if f['flag_id']==proposal['flag_id']),None)
                if flag is None or flag['old']!=proposal['old_value'] or flag['suggested']!=proposal['new_value']:
                    raise Conflict('Evidence changed. Reject this stale proposal and reopen the flag.')
                line=next(r for r in data['payroll'] if r['line_id']==proposal['line_id'])
                line[proposal['field']]=proposal['new_value']
                validate_dataset(data,run['period'])
                c.execute('UPDATE runs SET current_json=?,version=version+1 WHERE id=?',(dump(data),run_id))
            status='approved' if decision=='approve' else 'rejected'; when=now()
            c.execute('UPDATE proposals SET status=?,reviewer=?,reviewed_at=?,review_reason=? WHERE id=?',(status,actor,when,reason.strip(),pid))
            c.execute('INSERT INTO audit(run_id,proposal_id,action,actor,timestamp,line_id,field,old_value,new_value,reason) VALUES(?,?,?,?,?,?,?,?,?,?)',
                     (run_id,pid,status,actor,when,proposal['line_id'],proposal['field'],proposal['old_value'],proposal['new_value'],reason.strip()))
            return status
    def export(self,run_id):
        with self.connect() as c:
            c.execute('BEGIN')
            run=self.get(c,run_id); data=json.loads(run['current_json'])
            audit=[dict(x) for x in c.execute('SELECT * FROM audit WHERE run_id=? ORDER BY id',(run_id,))]
            props=[dict(x) for x in c.execute('SELECT * FROM proposals WHERE run_id=? ORDER BY id',(run_id,))]
            flags=reconcile(data,run['period'])
            manifest={'run':run_id,'version':run['version'],'period':run['period'],'generated_at':now(),'open_flags':len(flags),
                'pending_proposals':sum(p['status']=='pending' for p in props),'ready_for_human_final_review':not flags and not any(p['status']=='pending' for p in props),
                'warning':'Reconciliation snapshot, not a payment authorization or legally verified payroll. Excluded lines retained with included=0.', 'source_files':json.loads(run['source_manifest'])}
            stream=io.BytesIO()
            with zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED) as out:
                out.writestr('originals.zip',run['originals_zip'])
                for k,rows in data.items():
                    # Encode spreadsheet formula-leading cells safely in reviewed exports.
                    safe=[{key:spreadsheet_safe(value) for key,value in row.items()} for row in rows]
                    out.writestr('reviewed/'+k+'.csv',csv_bytes(k,safe))
                out.writestr('manifest.json',json.dumps(manifest,indent=2))
                out.writestr('audit.csv',table_csv(audit,'id,run_id,proposal_id,action,actor,timestamp,line_id,field,old_value,new_value,reason'.split(',')))
                out.writestr('proposals.csv',table_csv(props,'id,run_id,flag_id,line_id,field,old_value,new_value,reason,proposer,proposed_at,status,reviewer,reviewed_at,review_reason'.split(',')))
                out.writestr('remaining_flags.csv',table_csv(flags,'flag_id,line_id,employee_id,code,severity,title,field,old,suggested,explanation'.split(',')))
            return stream.getvalue()

def spreadsheet_safe(v):
    if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')): return "'"+v
    return v
def table_csv(rows,fields):
    buf=io.StringIO(newline=''); w=csv.DictWriter(buf,fieldnames=fields); w.writeheader()
    w.writerows([{k:spreadsheet_safe(x.get(k,'')) for k in fields} for x in rows]);return buf.getvalue()
