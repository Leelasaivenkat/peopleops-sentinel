"""Produce an inspectable control result and audit from a real temporary demo run."""
from pathlib import Path
import tempfile,sys,json,zipfile,io
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
from sentinel.store import Store
with tempfile.TemporaryDirectory() as td:
    store=Store(Path(td)/'evidence.db')
    run=store.add_demo('Asha · Analyst')
    before=store.dashboard(run)
    sample=next(f for f in before['flags'] if f['employee_id']=='EMP10452')
    prop=store.propose(run,sample['flag_id'],'Verified fictional fixture contains no outstanding final settlement or arrears.',True,0,'Asha · Analyst')
    pending=store.dashboard(run)
    store.review(run,prop,'approve','Independently verified the synthetic HR and payroll records.','Dev · Reviewer')
    after=store.dashboard(run)
    with zipfile.ZipFile(io.BytesIO(store.export(run))) as z:manifest=json.loads(z.read('manifest.json'))
    output={'synthetic_only':True,'before':before['summary'],'inspected_flag':sample,
      'pending_proposal_flags':pending['summary']['flags'],'after':after['summary'],'revision':after['version'],
      'audit':list(reversed(after['audit'])),'export_manifest':manifest}
    (root/'docs'/'seeded-evidence.json').write_text(json.dumps(output,indent=2,ensure_ascii=False)+'\n')
print('Generated evidence from actual temporary run, proposal and approval.')
