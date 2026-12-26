"""Render a vector report directly from the actual fixture summary; not a browser screenshot."""
from pathlib import Path
import sys,html
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sentinel.domain import make_demo, summary
s=summary(make_demo(),'2026-12')
parts=['<svg xmlns="http://www.w3.org/2000/svg" width="1440" height="820" viewBox="0 0 1440 820" role="img" aria-label="Computed payroll exception report"><rect width="1440" height="820" fill="#f3f6f7"/>']
def rect(x,y,w,h,fill,rx=0):parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"/>')
def text(x,y,t,size=23,fill='#172d39',weight=400):parts.append(f'<text x="{x}" y="{y}" font-family="Arial,sans-serif" font-size="{size}" font-weight="{weight}" fill="{fill}">{html.escape(str(t))}</text>')
rect(0,0,1440,130,'#142d38');rect(48,34,58,58,'#74d5ba',13);text(66,76,'S',36,'#133e37',800)
text(126,60,'PEOPLEOPS SENTINEL',24,'#ffffff',700);text(126,88,'DECEMBER 2026   /   SYNTHETIC PAYROLL CONTROL REPORT',14,'#b2cbd1',600)
text(48,184,'Payroll readiness',38,'#172d39',700);text(48,215,'Computed snapshot from five fictional source files · not a browser screenshot',17,'#647585')
cards=[('Employee master',f"{s['employees']:,}"),('Active headcount',f"{s['headcount']:,}"),('Included payroll lines',f"{s['payroll_lines']:,}"),('Open exception flags',f"{s['flags']:,}")]
for i,(label,val) in enumerate(cards):
    x=48+i*341;rect(x,249,318,119,'#fef0e8' if i==3 else '#ffffff',12);text(x+20,281,label,17,'#647585',600);text(x+20,335,val,42,'#9b3b31' if i==3 else '#172d39',700)
rect(48,395,854,371,'#ffffff',12);text(72,431,'Exception distribution',23,weight=700)
names=['Attendance mismatch','Approved leave deducted','Salary mismatch','Department mismatch','Duplicate employee ID','Inactive employee','Missing bank reference']
for i,(name,count) in enumerate(zip(names,s['counts'].values())):
    y=464+i*39;text(72,y+16,name,15,'#334d58',600);rect(310,y,485,14,'#e7eef0',7);rect(310,y,count/43*485,14,'#338b83',7);text(822,y+14,count,17,weight=700)
rect(927,395,465,371,'#ffffff',12);text(951,431,'Case to investigate',23,weight=700);text(951,483,'EMP10452',25,'#137f72',700);text(951,520,'Inactive since 15 November',19,weight=600);text(951,564,'₹65,000',35,'#9b3b31',700);text(951,591,'December salary reference',15,'#647585')
text(951,631,'Verify final settlement or arrears.',16,'#334d58',600);text(951,660,'Analyst proposes → reviewer approves.',16,'#334d58',600);text(951,689,'Original inputs remain unchanged.',16,'#334d58',600)
text(48,799,'Deterministic Python control rules · transaction-scoped review · fictional records only',15,'#647585')
parts.append('</svg>')
(Path(__file__).resolve().parents[1]/'docs/control-preview.svg').write_text(''.join(parts),encoding='utf-8')
