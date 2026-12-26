import unittest, tempfile, csv, io, json, sqlite3, zipfile, hashlib, copy, concurrent.futures
from pathlib import Path
from datetime import date
from openpyxl import Workbook
from fastapi.testclient import TestClient
from sentinel.domain import *
from sentinel.store import Store, Conflict
from sentinel.app import create_app

class DomainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.data=make_demo()
    def test_exact_counts(self):
        result=summary(self.data,'2026-12')
        self.assertEqual(result['employees'],5000)
        self.assertEqual(result['headcount'],4992)
        self.assertEqual(result['flags'],122)
        self.assertEqual(result['counts'],EXPECTED)
        self.assertEqual(result['payroll_lines'],5012)
    def test_sample_exit_and_amount(self):
        f=next(f for f in reconcile(self.data,'2026-12') if f['employee_id']=='EMP10452')
        self.assertEqual(f['code'],'inactive_employee')
        self.assertEqual(f['evidence']['payroll_salary_paise'],'6500000')
        self.assertEqual(f['evidence']['job_events'][0]['effective_date'],'2026-11-15')
        self.assertIn('final settlement',f['explanation'])
    def test_transfer_preserves_active_count(self):
        with_evt=effective_employees(self.data,date(2026,12,31))
        without_evt={**self.data,'job_changes':[x for x in self.data['job_changes'] if x['event_type']!='transfer']}
        without=effective_employees(without_evt,date(2026,12,31))
        self.assertEqual(sum(e['active'] for e in with_evt.values()),sum(e['active'] for e in without.values()))
        self.assertNotEqual(with_evt['EMP10200']['department'],without['EMP10200']['department'])
    def test_rehire_once(self):
        prior=effective_employees(self.data,date(2026,11,30))
        current=effective_employees(self.data,date(2026,12,31))
        self.assertFalse(prior['EMP10201']['active'])
        self.assertTrue(current['EMP10201']['active'])
        self.assertEqual(len(current),5000)
    def test_future_event_ignored(self):
        changed=copy.deepcopy(self.data)
        changed['job_changes'].append(dict(event_id='EVFUTURE',employee_id='EMP15000',effective_date='2027-01-01',event_type='exit',department='',monthly_salary_paise=''))
        self.assertEqual(summary(changed,'2026-12')['counts'],EXPECTED)
    def test_duplicate_master_invalid(self):
        changed=copy.deepcopy(self.data);changed['employees'].append(changed['employees'][0])
        with self.assertRaisesRegex(ValueError,'duplicate employee'):validate_dataset(changed,'2026-12')
    def test_unknown_employee(self):
        changed=copy.deepcopy(self.data);changed['attendance'][0]['employee_id']='EMP99999'
        with self.assertRaisesRegex(ValueError,'unknown employee'):validate_dataset(changed,'2026-12')
    def test_period_mismatch(self):
        changed=copy.deepcopy(self.data);changed['leave'][0]['period']='2026-11'
        with self.assertRaisesRegex(ValueError,'period mismatch'):validate_dataset(changed,'2026-12')
    def test_empty(self):
        with self.assertRaisesRegex(ValueError,'no records'):parse_file('employees','employees.csv',csv_bytes('employees',[]))
    def test_invalid_dates_and_numeric_values(self):
        row=dict(self.data['employees'][0]);row['hire_date']='2026-02-31'
        with self.assertRaisesRegex(ValueError,'YYYY-MM-DD'):parse_file('employees','employees.csv',csv_bytes('employees',[row]))
        row=dict(self.data['payroll'][0]);row['monthly_salary_paise']='0.23'
        with self.assertRaisesRegex(ValueError,'integer'):parse_file('payroll','payroll.csv',csv_bytes('payroll',[row]))
    def test_exact_header(self):
        with self.assertRaisesRegex(ValueError,'required header'):parse_file('employees','input.csv',b'id,name\n123,ABC\n')
    def test_xlsx(self):
        book=Workbook(); sheet=book.active;sheet.append(SCHEMAS['employees'])
        row=self.data['employees'][0];sheet.append([row[k] for k in SCHEMAS['employees']]);buf=io.BytesIO();book.save(buf)
        self.assertEqual(parse_file('employees','input.xlsx',buf.getvalue()),[row])
    def test_xlsx_formula_rejected(self):
        book=Workbook();sheet=book.active;sheet.append(SCHEMAS['employees']);sheet.append(['EMP10452','=1+1','2024-01-15','Ops',6500000,'SYNBANK']);buf=io.BytesIO();book.save(buf)
        with self.assertRaisesRegex(ValueError,'formulas'):parse_file('employees','input.xlsx',buf.getvalue())
    def test_invalid_rehire(self):
        changed=copy.deepcopy(self.data)
        changed['job_changes'].append(dict(event_id='EVBAD',employee_id='EMP15000',effective_date='2026-11-01',event_type='rehire',department='',monthly_salary_paise=''))
        with self.assertRaisesRegex(ValueError,'already active'):validate_dataset(changed,'2026-12')

class ApiTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.path=Path(self.temp.name)/'test.db'
        self.app=create_app(self.path);self.a=TestClient(self.app);self.r=TestClient(self.app)
        self.ah={'X-CSRF-Token':self.a.post('/api/demo-login/analyst').json()['csrf']}
        self.rh={'X-CSRF-Token':self.r.post('/api/demo-login/reviewer').json()['csrf']}
        self.run=self.a.post('/api/runs/demo',headers=self.ah).json()['id']
        self.path_api=f'/api/runs/{self.run}'
    def tearDown(self): self.a.close();self.r.close();self.temp.cleanup()
    def flag(self):return next(f for f in self.a.get(self.path_api).json()['flags'] if f['employee_id']=='EMP10452')
    def propose(self,flag=None,version=0,client=None,headers=None,reason='Confirmed no final settlement or arrears in synthetic case.'):
        return (client or self.a).post(self.path_api+'/proposals',headers=headers or self.ah,
            json={'flag_id':(flag or self.flag())['flag_id'],'version':version,'reason':reason,'confirmed':True})
    def review(self,pid,decision='approve',client=None,headers=None):
        return (client or self.r).post(self.path_api+f'/proposals/{pid}/review',headers=headers or self.rh,json={'decision':decision,'reason':'Independently reviewed the synthetic source evidence.'})
    def test_guest_cannot_read_and_index_works(self):
        guest=TestClient(self.app);self.assertEqual(guest.get(self.path_api).status_code,401)
        self.assertIn('Payroll control room',guest.get('/').text)
        self.assertEqual(guest.get('/static/app.js').status_code,200)
    def test_reviewer_cannot_propose(self): self.assertEqual(self.propose(client=self.r,headers=self.rh).status_code,403)
    def test_csrf(self):
        self.assertEqual(self.a.post('/api/runs/demo').status_code,403)
        self.assertEqual(self.a.post('/api/runs/demo',headers={'X-CSRF-Token':'bad'}).status_code,403)
    def test_maker_checker_end_to_end(self):
        pid=self.propose().json()['id']
        self.assertEqual(self.a.get(self.path_api).json()['summary']['flags'],122)
        self.assertEqual(self.review(pid,client=self.a,headers=self.ah).status_code,403)
        self.assertEqual(self.review(pid).status_code,200)
        result=self.a.get(self.path_api).json()
        self.assertEqual(result['version'],1)
        self.assertEqual(result['summary']['flags'],121)
        self.assertEqual(result['baseline']['flags'],122)
        self.assertEqual(result['summary']['counts']['inactive_employee'],7)
        self.assertEqual(result['summary']['payroll_lines'],5011)
        audit=result['audit'][0]
        self.assertEqual((audit['old_value'],audit['new_value'],audit['actor']),('1','0','Dev · Reviewer'))
        self.assertEqual(self.review(pid).status_code,409)
        self.assertEqual(self.propose(flag={'flag_id':'PAY00452:inactive_employee'},version=0).status_code,409)
    def test_rejection_does_not_change(self):
        pid=self.propose().json()['id'];self.assertEqual(self.review(pid,'reject').status_code,200)
        result=self.a.get(self.path_api).json()
        self.assertEqual(result['summary']['flags'],122);self.assertEqual(result['version'],0)
        self.assertEqual(result['proposals'][0]['status'],'rejected');self.assertEqual(self.propose().status_code,201)
    def test_duplicate_pending_concurrent(self):
        flag=self.flag()
        def attempt(_):
            c=TestClient(self.app);h={'X-CSRF-Token':c.post('/api/demo-login/analyst').json()['csrf']}
            try:return self.propose(flag=flag,client=c,headers=h).status_code
            finally:c.close()
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex: results=list(ex.map(attempt,range(2)))
        self.assertEqual(sorted(results),[201,409])
    def test_cross_run_proposal(self):
        pid=self.propose().json()['id'];other=self.a.post('/api/runs/demo',headers=self.ah).json()['id']
        result=self.r.post(f'/api/runs/{other}/proposals/{pid}/review',headers=self.rh,json={'decision':'approve','reason':'Independently reviewed the synthetic evidence.'})
        self.assertEqual(result.status_code,404)
    def test_import_mixed_xlsx_csv_then_export(self):
        data=make_demo();files={k:(k+'.csv',csv_bytes(k,v),'text/csv') for k,v in data.items()}
        book=Workbook(write_only=True);sheet=book.create_sheet();sheet.append(SCHEMAS['job_changes'])
        for row in data['job_changes']:sheet.append([row[k] for k in SCHEMAS['job_changes']])
        buf=io.BytesIO();book.save(buf);files['job_changes']=('job_changes.xlsx',buf.getvalue(),'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        res=self.a.post('/api/runs/import',headers=self.ah,data={'name':'Mixed fixture','period':'2026-12'},files=files)
        self.assertEqual(res.status_code,201,res.text)
        rid=res.json()['id'];self.assertEqual(self.a.get(f'/api/runs/{rid}').json()['summary']['flags'],122)
        with zipfile.ZipFile(io.BytesIO(self.a.get(f'/api/runs/{rid}/export').content)) as z:
            manifest=json.loads(z.read('manifest.json')); self.assertFalse(manifest['ready_for_human_final_review'])
            with zipfile.ZipFile(io.BytesIO(z.read('originals.zip'))) as original:
                for k,(name,raw,mime) in files.items(): self.assertEqual(original.read(name),raw)
                for k,m in manifest['source_files'].items(): self.assertEqual(hashlib.sha256(original.read(m['filename'])).hexdigest(),m['sha256'])
    def test_export_after_review_preserves_original(self):
        pid=self.propose().json()['id'];self.review(pid)
        with zipfile.ZipFile(io.BytesIO(self.a.get(self.path_api+'/export').content)) as z:
            rows=list(csv.DictReader(io.StringIO(z.read('reviewed/payroll.csv').decode())))
            row=next(r for r in rows if r['employee_id']=='EMP10452');self.assertEqual(row['included'],'0')
            with zipfile.ZipFile(io.BytesIO(z.read('originals.zip'))) as original:
                row=next(r for r in csv.DictReader(io.StringIO(original.read('payroll.csv').decode())) if r['employee_id']=='EMP10452')
                self.assertEqual(row['included'],'1')
            self.assertEqual(json.loads(z.read('manifest.json'))['open_flags'],121)
            self.assertEqual(len(list(csv.DictReader(io.StringIO(z.read('audit.csv').decode())))),3)
    def test_invalid_import_atomic(self):
        data=make_demo();files={k:(k+'.csv',csv_bytes(k,v),'text/csv') for k,v in data.items()};files['attendance']=('bad.csv',b'invalid\n','text/csv')
        before=len(self.a.get('/api/runs').json());res=self.a.post('/api/runs/import',headers=self.ah,data={'name':'Bad','period':'2026-12'},files=files)
        self.assertEqual(res.status_code,400);self.assertEqual(len(self.a.get('/api/runs').json()),before)
    def test_audit_database_append_only(self):
        with sqlite3.connect(self.path) as c:
            with self.assertRaisesRegex(sqlite3.IntegrityError,'append-only'):c.execute('DELETE FROM audit')
            with self.assertRaisesRegex(sqlite3.IntegrityError,'immutable'):c.execute('UPDATE runs SET original_json=current_json')
    def test_restart_persistence(self):
        pid=self.propose().json()['id'];self.review(pid)
        store=Store(self.path);self.assertEqual(store.dashboard(self.run)['summary']['flags'],121)
    def test_same_actor_store_rejects(self):
        pid=self.propose().json()['id']
        with self.assertRaisesRegex(Conflict,'distinct reviewer'):self.app.state.store.review(self.run,pid,'approve','Specific review rationale.','Asha · Analyst')
    def test_confirm_required(self):
        f=self.flag();result=self.a.post(self.path_api+'/proposals',headers=self.ah,json={'flag_id':f['flag_id'],'version':0,'reason':'Specific review rationale.','confirmed':False})
        self.assertEqual(result.status_code,400)

if __name__=='__main__':unittest.main()
