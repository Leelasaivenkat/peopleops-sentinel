"""Pure reconciliation logic. Currency is integer INR cents (paise); dates are ISO 8601."""
import calendar, csv, io, re
from datetime import date
from collections import Counter, defaultdict
from openpyxl import load_workbook

SCHEMAS = {
 'employees': ['employee_id','display_name','hire_date','department','monthly_salary_paise','bank_ref'],
 'attendance': ['employee_id','period','unpaid_days'],
 'leave': ['employee_id','period','approved_paid_days'],
 'payroll': ['line_id','employee_id','period','department','monthly_salary_paise','unpaid_days','paid_leave_deducted_days','bank_ref','included'],
 'job_changes': ['event_id','employee_id','effective_date','event_type','department','monthly_salary_paise'],
}
RULES = {
 'attendance_mismatch': ('High','Unpaid attendance differs'),
 'approved_leave_deducted': ('High','Approved paid leave deducted'),
 'salary_mismatch': ('Critical','Salary differs from effective HR record'),
 'department_mismatch': ('Medium','Department differs from effective HR record'),
 'duplicate_employee_id': ('Critical','Additional payroll line for employee'),
 'inactive_employee': ('Critical','Inactive employee included in payroll'),
 'missing_bank_details': ('Critical','Missing payroll bank reference'),
}
EXPECTED = {'attendance_mismatch':43,'approved_leave_deducted':21,'salary_mismatch':17,'department_mismatch':15,
            'duplicate_employee_id':12,'inactive_employee':8,'missing_bank_details':6}
ID_RE = re.compile(r'^[A-Za-z][A-Za-z0-9_-]{1,39}$')
PERIOD_RE=re.compile(r'^\d{4}-(0[1-9]|1[0-2])$')
MAX_ROWS=25000

def iso(value):
    try:
        if len(value)!=10: raise ValueError()
        return date.fromisoformat(value)
    except (ValueError,TypeError): raise ValueError('Expected YYYY-MM-DD date: '+str(value))

def month_end(p):
    if not PERIOD_RE.fullmatch(p): raise ValueError('Expected YYYY-MM period')
    y,m=map(int,p.split('-'))
    return date(y,m,calendar.monthrange(y,m)[1])

def integer(v, field, allow_blank=False, max_value=10**10):
    if allow_blank and v=='': return None
    if not str(v).isdigit() or int(v)>max_value: raise ValueError(f'{field} must be a non-negative integer <= {max_value}')
    return int(v)

def parse_file(kind, filename, raw):
    if kind not in SCHEMAS: raise ValueError('Unknown input type')
    if len(raw)>8_000_000: raise ValueError('File too large (8 MB limit)')
    if filename.lower().endswith('.xlsx'):
        # Check inflation before parsing compressed XML.
        import zipfile
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if sum(x.file_size for x in z.infolist())>35_000_000: raise ValueError('Workbook expanded size exceeds limit')
        wb=load_workbook(io.BytesIO(raw),read_only=True,data_only=False)
        try:
            if len(wb.worksheets)!=1: raise ValueError('Use one sheet per workbook')
            sheet=wb.active
            if (sheet.max_row is not None and sheet.max_row>MAX_ROWS+1) or (sheet.max_column is not None and sheet.max_column>len(SCHEMAS[kind])): raise ValueError('Workbook exceeds schema dimensions')
            records=[]
            for no,row in enumerate(sheet.iter_rows(),1):
                if no>MAX_ROWS+1 or len(row)>len(SCHEMAS[kind]): raise ValueError('Workbook exceeds schema dimensions')
                if any(c.data_type=='f' for c in row): raise ValueError(f'{kind} row {no}: formulas are not accepted; paste values')
                values=[c.value.isoformat()[:10] if isinstance(c.value,date) else '' if c.value is None else str(c.value) for c in row]
                records.append(values+['']*(len(SCHEMAS[kind])-len(values)))
        finally: wb.close()
    elif filename.lower().endswith('.csv'):
        records=list(csv.reader(io.StringIO(raw.decode('utf-8-sig'),newline=''),strict=True))
    else: raise ValueError('Only .csv and .xlsx accepted')
    if not records or records[0]!=SCHEMAS[kind]: raise ValueError(f'{kind}: required header (in order): '+','.join(SCHEMAS[kind]))
    if len(records)>MAX_ROWS+1: raise ValueError(f'{kind}: too many rows')
    rows=[]
    for n,record in enumerate(records[1:],2):
        if not any(record): continue
        if len(record)!=len(SCHEMAS[kind]): raise ValueError(f'{kind} row {n}: unexpected number of columns')
        row=dict(zip(SCHEMAS[kind],map(str.strip,record)))
        try: check_row(kind,row)
        except ValueError as e: raise ValueError(f'{kind} row {n}: {e}') from e
        rows.append(row)
    if kind!='job_changes' and not rows: raise ValueError(f'{kind}: no records')
    return rows

def check_row(kind,r):
    for key,v in r.items():
        if len(v)>160: raise ValueError(f'{key} exceeds 160 characters')
        if any(ord(c)<32 for c in v): raise ValueError('Control characters are not allowed')
        if key.endswith('_id') and not ID_RE.fullmatch(v): raise ValueError(f'Invalid {key}: {v}')
    if 'period' in r: month_end(r['period'])
    for k in ('hire_date','effective_date'):
        if k in r: iso(r[k])
    if 'monthly_salary_paise' in r:
        integer(r['monthly_salary_paise'],'monthly_salary_paise',allow_blank=kind=='job_changes')
    for field in ['unpaid_days','approved_paid_days','paid_leave_deducted_days']:
        if field in r: integer(r[field],field,max_value=31)
    if kind in ['employees','payroll'] and not r['department']: raise ValueError('Department required')
    if kind=='employees' and not r['display_name']: raise ValueError('Display name required')
    if 'included' in r and r['included'] not in ('0','1'): raise ValueError('included must be 0 or 1')
    if kind=='job_changes':
        t=r['event_type']
        if t not in {'exit','rehire','transfer','salary_change'}: raise ValueError('Invalid event type')
        if t=='transfer' and not r['department']: raise ValueError('Transfer needs department')
        if t=='salary_change' and not r['monthly_salary_paise']: raise ValueError('Salary change needs value')
        if t in {'rehire','exit','salary_change'} and r['department']: raise ValueError('Unexpected department on non-transfer event')
        if t!='salary_change' and r['monthly_salary_paise']: raise ValueError('Unexpected salary on event')

def validate_dataset(data, period):
    month_end(period)
    byid={r['employee_id']:r for r in data['employees']}
    if len(byid)!=len(data['employees']): raise ValueError('Employee master has duplicate employee IDs')
    for kind,key in [('attendance','employee_id'),('leave','employee_id'),('payroll','line_id'),('job_changes','event_id')]:
        seen=set()
        for r in data[kind]:
            if r['employee_id'] not in byid: raise ValueError(f'{kind}: unknown employee {r["employee_id"]}')
            if 'period' in r and r['period']!=period: raise ValueError(f'{kind}: period mismatch')
            if r[key] in seen: raise ValueError(f'{kind}: duplicate {key} {r[key]}')
            seen.add(r[key])
        if kind in {'attendance','leave'} and len(seen)!=len(byid): raise ValueError(f'{kind}: one record required per employee')
    # Validate the lifecycle timeline even for events after the selected month.
    effective_employees(data, date.max, validate=True)

def effective_employees(data, asof, validate=False):
    changes=defaultdict(list)
    for e in data['job_changes']: changes[e['employee_id']].append(e)
    out={}
    for employee in data['employees']:
        emp=dict(employee)
        hire=iso(emp['hire_date'])
        active=(hire<=asof)
        last_date=None
        for evt in sorted(changes[emp['employee_id']],key=lambda e:(e['effective_date'],e['event_id'])):
            when=iso(evt['effective_date'])
            if validate and (when<hire or when==last_date): raise ValueError(f'Invalid or ambiguous job timeline for {emp["employee_id"]}')
            last_date=when
            if when>asof: continue
            t=evt['event_type']
            if t=='exit':
                if validate and not active: raise ValueError('Exit when not active')
                active=False
            elif t=='rehire':
                if validate and active: raise ValueError('Rehire when already active')
                active=True
            elif t=='transfer':
                if validate and not active: raise ValueError('Transfer when inactive')
                emp['department']=evt['department']
            elif t=='salary_change':
                if validate and not active: raise ValueError('Salary change when inactive')
                emp['monthly_salary_paise']=evt['monthly_salary_paise']
        emp['active']=active
        out[emp['employee_id']]=emp
    return out

def reconcile(data, period):
    expected=effective_employees(data,month_end(period))
    att={r['employee_id']:r for r in data['attendance']}
    leave={r['employee_id']:r for r in data['leave']}
    flags=[]; seen=set()
    events=defaultdict(list)
    for e in data['job_changes']:
        if iso(e['effective_date'])<=month_end(period): events[e['employee_id']].append(e)
    included_lines=Counter(r['employee_id'] for r in data['payroll'] if r['included']=='1')
    def add(row,code,field,new,explanation):
        flags.append({'flag_id':row['line_id']+':'+code,'line_id':row['line_id'],'employee_id':row['employee_id'],
          'code':code,'severity':RULES[code][0],'title':RULES[code][1],'field':field,'old':row[field],
          'suggested':new,'explanation':explanation,
          'evidence':{'hr_status':'Active' if expected[row['employee_id']]['active'] else 'Inactive',
               'hr_department':expected[row['employee_id']]['department'],'hr_salary_paise':expected[row['employee_id']]['monthly_salary_paise'],
               'payroll_salary_paise':row['monthly_salary_paise'],'attendance_unpaid_days':att[row['employee_id']]['unpaid_days'],
               'approved_paid_leave_days':leave[row['employee_id']]['approved_paid_days'],'included_payroll_lines':included_lines[row['employee_id']],
               'job_events': sorted(events[row['employee_id']],key=lambda e:e['effective_date'])}})
    for row in sorted(data['payroll'],key=lambda r:r['line_id']):
        if row['included']!='1': continue
        eid=row['employee_id']; emp=expected[eid]
        if eid in seen:
            add(row,'duplicate_employee_id','included','0','Additional included line. Verify arrears or adjustment before excluding; one line is expected in this demo.')
            continue
        seen.add(eid)
        if not emp['active']:
            add(row,'inactive_employee','included','0','Employee inactive by period end. Verify final settlement, arrears or correction with payroll before excluding this line.')
        if row['unpaid_days']!=att[eid]['unpaid_days']:
            add(row,'attendance_mismatch','unpaid_days',att[eid]['unpaid_days'],'Compare approved attendance totals for this period.')
        if int(row['paid_leave_deducted_days'])>0 and int(leave[eid]['approved_paid_days'])>0:
            add(row,'approved_leave_deducted','paid_leave_deducted_days','0','Approved paid leave should not be treated as unpaid in this sample; verify leave policy.')
        if row['monthly_salary_paise']!=emp['monthly_salary_paise']:
            add(row,'salary_mismatch','monthly_salary_paise',emp['monthly_salary_paise'],'Compare salary to effective-dated HR master and salary changes.')
        if row['department']!=emp['department']:
            add(row,'department_mismatch','department',emp['department'],'Compare department to effective-dated HR master and transfers.')
        if not row['bank_ref']:
            add(row,'missing_bank_details','bank_ref',emp['bank_ref'],'Synthetic bank reference absent. Verify approved payment details; do not infer financial identifiers.')
    return flags

def summary(data,period):
    flags=reconcile(data,period)
    effective=effective_employees(data,month_end(period))
    return {'period':period,'employees':len(effective),'headcount':sum(e['active'] for e in effective.values()),
            'payroll_lines':sum(r['included']=='1' for r in data['payroll']),'flags':len(flags),
            'employees_flagged':len({f['employee_id'] for f in flags}),
            'counts':{k:sum(f['code']==k for f in flags) for k in RULES},
            'included_salary_paise':sum(int(r['monthly_salary_paise']) for r in data['payroll'] if r['included']=='1'),
            'severity_counts':dict(Counter(f['severity'] for f in flags))}

def csv_bytes(kind,rows):
    buf=io.StringIO(newline='')
    w=csv.DictWriter(buf,SCHEMAS[kind],lineterminator='\n');w.writeheader()
    w.writerows(rows)
    return buf.getvalue().encode('utf-8')

def make_demo():
    data={k:[] for k in SCHEMAS}
    departments=['Operations','Customer Success','Engineering','Finance','People']
    for i in range(1,5001):
        eid=f'EMP{10000+i}'; dept=departments[i%5]; salary=str((40000+(i%45)*1000)*100)
        if i==452: salary='6500000'
        bank=f'SYN-BANK-{i:05d}'
        data['employees'].append(dict(employee_id=eid,display_name=f'Fictional Employee {i:04d}',hire_date='2024-01-15',department=dept,monthly_salary_paise=salary,bank_ref=bank))
        data['attendance'].append(dict(employee_id=eid,period='2026-12',unpaid_days='0'))
        data['leave'].append(dict(employee_id=eid,period='2026-12',approved_paid_days='2'))
        data['payroll'].append(dict(line_id=f'PAY{i:05d}',employee_id=eid,period='2026-12',department=dept,monthly_salary_paise=salary,
                                    unpaid_days='0',paid_leave_deducted_days='0',bank_ref=bank,included='1'))
    payroll=data['payroll']
    for i in range(0,43): payroll[i]['unpaid_days']='1'
    for i in range(43,64): payroll[i]['paid_leave_deducted_days']='1'
    for i in range(64,81): payroll[i]['monthly_salary_paise']=str(int(payroll[i]['monthly_salary_paise'])+200000)
    for i in range(81,96): payroll[i]['department']='Legacy Department'
    for i in range(96,108):
        extra=dict(payroll[i]); extra['line_id']=f'ZZDUP{i:05d}'; payroll.append(extra)
    inactive=[108,109,110,111,112,113,114,451]
    for i in inactive:
        data['job_changes'].append(dict(event_id=f'EVEXIT{i:05d}',employee_id=payroll[i]['employee_id'],effective_date='2026-11-15',event_type='exit',department='',monthly_salary_paise=''))
    for i in range(115,121): payroll[i]['bank_ref']=''
    # Transfer in the current month (payroll already reflects it, so no extra flag).
    i=199
    data['job_changes'].append(dict(event_id='EVTRANSFER',employee_id=payroll[i]['employee_id'],effective_date='2026-12-05',event_type='transfer',department='Finance',monthly_salary_paise=''))
    payroll[i]['department']='Finance'
    # An employee who left and returned has one current record.
    i=200
    for code,dt,typ in [('EVREHIRE1','2026-10-01','exit'),('EVREHIRE2','2026-12-10','rehire')]:
        data['job_changes'].append(dict(event_id=code,employee_id=payroll[i]['employee_id'],effective_date=dt,event_type=typ,department='',monthly_salary_paise=''))
    validate_dataset(data,'2026-12')
    assert summary(data,'2026-12')['counts']==EXPECTED
    return data
