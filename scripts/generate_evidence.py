"""Compute four independent synthetic guest cases in actual temporary stores."""
from pathlib import Path
import tempfile,sys,json,zipfile,io
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
from sentinel.store import Store

cases=[
 ('inactive_employee','EMP10452','Inactive employee on payroll','Verified fictional fixture contains no outstanding final settlement or arrears.'),
 ('attendance_mismatch',None,'Attendance mismatch','Verified certified fictional attendance totals for the payroll period.'),
 ('approved_leave_deducted',None,'Approved paid leave deducted','Verified approved paid leave and the fictional policy; no unpaid deduction is supported.'),
 ('salary_mismatch',None,'Effective-dated salary mismatch','Verified fictional effective-dated HR salary against the payroll reference.'),
]
def compute(code,employee,label,reason):
    with tempfile.TemporaryDirectory() as td:
        store=Store(Path(td)/'evidence.db')
        run=store.add_demo('Asha · Analyst')
        before=store.dashboard(run)
        sample=next(f for f in before['flags'] if f['code']==code and (not employee or f['employee_id']==employee))
        prop=store.propose(run,sample['flag_id'],reason,True,0,'Asha · Analyst')
        pending=store.dashboard(run)
        store.review(run,prop,'approve','Independently verified the synthetic source records.','Dev · Reviewer')
        after=store.dashboard(run)
        with zipfile.ZipFile(io.BytesIO(store.export(run))) as z:manifest=json.loads(z.read('manifest.json'))
        assert before['summary']['flags']==122 and pending['summary']['flags']==122
        assert after['summary']['flags']==121 and after['version']==1
        assert not any(f['flag_id']==sample['flag_id'] for f in after['flags'])
        return {'synthetic_only':True,'label':label,'verification_reason':reason,'before':before['summary'],'inspected_flag':sample,
          'pending_proposal_flags':pending['summary']['flags'],'after':after['summary'],'revision':after['version'],
          'audit':list(reversed(after['audit'])),'export_manifest':manifest}

scenarios={code:compute(code,employee,label,reason) for code,employee,label,reason in cases}
output={**scenarios['inactive_employee'],'scenarios':scenarios}
(root/'docs'/'seeded-evidence.json').write_text(json.dumps(output,indent=2,ensure_ascii=False)+'\n')
print('Computed four independent temporary backend runs: 122 baseline / 122 pending / 121 approved each.')
