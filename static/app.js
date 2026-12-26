'use strict';
const $=id=>document.getElementById(id);
let session=null, run=null, activeView='overview', selectedFlag=null, schemas={}, rules={};
const number=n=>new Intl.NumberFormat('en-IN').format(n);
const rupees=n=>new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR',maximumFractionDigits:2}).format(n/100);
const labels={attendance_mismatch:'Attendance mismatch',approved_leave_deducted:'Approved leave deducted',salary_mismatch:'Salary mismatch',department_mismatch:'Department mismatch',duplicate_employee_id:'Duplicate employee ID',inactive_employee:'Inactive employee on payroll',missing_bank_details:'Missing bank reference'};
function element(tag,text,cls){const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e}
function cell(tr,value,cls){const td=element('td',value,cls);tr.append(td);return td}
function badge(s){return element('span',s,'pill '+s)}
function empty(parent,colspan,message){const tr=element('tr'),td=cell(tr,message,'muted');td.colSpan=colspan;parent.append(tr)}
function toast(message,error=false){$('toast').textContent=message;$('toast').className='visible'+(error?' error':'');}
function clearToast(){$('toast').className=''}
async function api(url,opts={}){
 const method=opts.method||'GET',headers={...(opts.headers||{})};
 if(method!=='GET'&&session)headers['X-CSRF-Token']=session.csrf;
 if(opts.body&&!(opts.body instanceof FormData)){headers['Content-Type']='application/json';opts.body=JSON.stringify(opts.body)}
 const response=await fetch(url,{...opts,method,headers,credentials:'same-origin'});let data;
 try{data=await response.json()}catch{throw Error('Server returned an unexpected response')}
 if(!response.ok)throw Error(typeof data.detail==='string'?data.detail:(data.detail||[]).map(x=>x.msg).join('; ')||'Request failed');
 return data;
}
async function guarded(btn,task){if(btn?.disabled)return;if(btn)btn.disabled=true;clearToast();try{await task()}catch(e){toast(e.message,true)}finally{if(btn)btn.disabled=false;updateRoleButtons()}}
async function login(role){session=await api('/api/demo-login/'+role,{method:'POST'});$('identity').value=session.role;updateRoleButtons()}
function updateRoleButtons(){const analyst=session?.role==='analyst';$('demoBtn').disabled=!analyst;$('anotherDemo').disabled=!analyst;const imp=$('importForm').querySelector('button[type=submit]');imp.disabled=!analyst;$('exportBtn').disabled=!run;if(selectedFlag){const pending=run?.proposals.find(p=>p.flag_id===selectedFlag.flag_id&&p.status==='pending');$('proposeBtn').disabled=!analyst||!!pending||selectedFlag.old===selectedFlag.suggested||!selectedFlag.suggested}}
async function loadRuns(preferred=null){const items=await api('/api/runs');const select=$('runSelect');select.replaceChildren(new Option('Select run',''));for(const r of items)select.append(new Option(r.name+' · #'+r.id,r.id));
 const id=preferred||run?.id||items[0]?.id;if(id){select.value=id;await loadRun(id)}else{run=null;show(activeView)}}
async function loadRun(id){run=await api('/api/runs/'+id);$('runTitle').textContent=run.name+' / '+run.period+' · revision '+run.version;
 selectedFlag=null;$('detail').hidden=true;$('navFlags').textContent=run.summary.flags;$('navPending').textContent=run.proposals.filter(p=>p.status==='pending').length;
 $('exportBtn').disabled=false;renderAll();show(activeView)}
function show(view){activeView=view;document.querySelectorAll('.nav').forEach(b=>{b.classList.toggle('active',b.dataset.view===view);b.setAttribute('aria-current',b.dataset.view===view?'page':'false')});
 document.querySelectorAll('.view').forEach(v=>v.hidden=true);
 $('welcome').hidden=!!run||view==='import';
 if(run||view==='import')$(view).hidden=false;updateRoleButtons()}
function formatValue(field,value){if(field==='monthly_salary_paise')return rupees(Number(value));if(field==='included')return value==='1'?'Included':'Excluded';return value===''?'Missing':String(value)}
function renderAll(){
 const s=run.summary,b=run.baseline,p=run.proposals.filter(x=>x.status==='pending');$('employeeMetric').textContent=number(s.employees);$('headcountMetric').textContent=number(s.headcount);$('flagsMetric').textContent=number(s.flags);$('pendingMetric').textContent=number(p.length);$('flagsSub').textContent=number(s.employees_flagged)+' employees flagged';
 const bars=$('bars');bars.replaceChildren();
 for(const [key,count] of Object.entries(s.counts)){let row=element('div'),top=element('div',undefined,'bar-top');top.append(element('span',labels[key]),element('strong',number(count)));row.append(top);let track=element('div',undefined,'bar-track'),prog=element('progress');prog.max=Math.max(1,...Object.values(b.counts),...Object.values(s.counts));prog.value=count;prog.setAttribute('aria-label',labels[key]);track.append(prog);row.append(track);bars.append(row)}
 const cleared=Math.max(0,b.flags-s.flags);$('progressText').textContent=number(cleared)+' / '+number(b.flags)+' original flags net cleared';$('progressBar').value=b.flags?Math.round(cleared/b.flags*100):100;
 const sev=$('severity');sev.replaceChildren();for(const k of ['Critical','High','Medium']){const v=element('div',undefined,'severity-item');v.append(badge(k),element('strong',number(s.severity_counts[k]||0)));sev.append(v)}
 const sources=$('sources');sources.replaceChildren();for(const [k,v] of Object.entries(run.manifest)){const tr=element('tr');cell(tr,k);cell(tr,v.original_name);cell(tr,number(v.records));const c=cell(tr,v.sha256.slice(0,18)+'…');c.title=v.sha256;sources.append(tr)}
 renderQueue();renderReview();renderAudit();updateRoleButtons()
}
function renderQueue(){if(!run)return;const search=$('search').value.toLowerCase().trim(),sev=$('severityFilter').value,rule=$('ruleFilter').value;
 const filtered=run.flags.filter(f=>(!search||[f.employee_id,f.line_id,f.title,f.code].some(v=>v.toLowerCase().includes(search)))&&(!sev||f.severity===sev)&&(!rule||f.code===rule));
 $('queueCount').textContent=number(filtered.length)+' matching flags / '+number(run.flags.length)+' open';const tbody=$('queue');tbody.replaceChildren();if(!filtered.length){empty(tbody,7,'No matching open flags.');return}
 for(const f of filtered){const tr=element('tr');const id=cell(tr,f.employee_id);id.append(element('span',f.line_id,'sub'));cell(tr,labels[f.code]);cell(tr,'').append(badge(f.severity));cell(tr,formatValue(f.field,f.old));cell(tr,formatValue(f.field,f.suggested));
 const pending=run.proposals.some(p=>p.flag_id===f.flag_id&&p.status==='pending');cell(tr,pending?'Review pending':'Open');
 let button=element('button','Inspect','btn secondary');button.addEventListener('click',()=>inspect(f));cell(tr,'').append(button);tbody.append(tr)}
}
function inspect(f){selectedFlag=f;$('detail').hidden=false;$('detailTitle').textContent=labels[f.code];$('detailId').textContent=f.employee_id+' / '+f.line_id+' / '+f.flag_id;$('detailSeverity').textContent=f.severity;$('detailSeverity').className='pill '+f.severity;
 $('detailExplanation').textContent=f.explanation;
 const evidence=$('detailEvidence');evidence.replaceChildren();const ev=f.evidence;
 const evidenceItems=[['HR effective status',ev.hr_status],['HR department',ev.hr_department],['HR salary',rupees(Number(ev.hr_salary_paise))],['Payroll salary',rupees(Number(ev.payroll_salary_paise))],['Attendance unpaid days',ev.attendance_unpaid_days],['Approved paid leave days',ev.approved_paid_leave_days],['Included payroll lines',ev.included_payroll_lines],['Effective job events',ev.job_events.map(e=>e.event_type+' · '+e.effective_date+' · '+e.event_id).join('; ')||'No effective changes']];
 for(const [label,value] of evidenceItems){const d=element('div');d.append(element('small',label),element('strong',String(value)));evidence.append(d)}
 $('detailOld').textContent=formatValue(f.field,f.old);$('detailNew').textContent=formatValue(f.field,f.suggested);
 $('proposalForm').reset();const pending=run.proposals.find(p=>p.flag_id===f.flag_id&&p.status==='pending');
 $('proposalHint').textContent=pending?'Awaiting review by a distinct reviewer.':session.role!=='analyst'?'Switch to the analyst identity to propose a change.':!f.suggested?'No verified replacement exists in the master file. Correct source data first.':'A proposal does not change payroll until reviewed.';
 updateRoleButtons();$('detail').focus();$('detail').scrollIntoView({behavior:'smooth',block:'nearest'})
}
function renderReview(){if(!run)return;const parent=$('reviewList');parent.replaceChildren();const rows=run.proposals;
 if(!rows.length){parent.append(element('p','No proposals yet. Inspect an exception and submit a verified correction as the analyst.','muted'));return}
 for(const p of rows){const item=element('div',undefined,'review-item');const h=element('h3',p.line_id+' / '+p.field+' ');h.append(badge(p.status));item.append(h,element('p',formatValue(p.field,p.old_value)+' → '+formatValue(p.field,p.new_value)));
 item.append(element('p','Proposed by '+p.proposer+' · '+p.proposed_at,'muted'),element('p',p.reason));
 if(p.status==='pending'&&session.role==='reviewer'){const label=element('label','Reviewer rationale'),textarea=element('textarea');textarea.placeholder='Document independent verification…';textarea.maxLength=500;label.append(textarea);item.append(label);
 const actions=element('div',undefined,'actions');for(const decision of ['approve','reject']){let button=element('button',decision==='approve'?'Approve correction':'Reject proposal',decision==='approve'?'btn primary':'btn danger');
 button.addEventListener('click',()=>guarded(button,async()=>{if(textarea.value.trim().length<12)throw Error('Enter a reviewer rationale of at least 12 characters');await api('/api/runs/'+run.id+'/proposals/'+p.id+'/review',{method:'POST',body:{decision,reason:textarea.value}});await loadRun(run.id);toast(decision==='approve'?'Approved. Payroll revision updated and controls rerun.':'Rejected. Original payroll values unchanged.')}));actions.append(button)}item.append(actions)}
 else if(p.status==='pending')item.append(element('p','Waiting for reviewer; analysts cannot approve.','info'));
 else item.append(element('p','Reviewed by '+p.reviewer+' · '+p.reviewed_at+' · '+p.review_reason,'info'));
 parent.append(item)}
}
function renderAudit(){if(!run)return;const tbody=$('auditRows');tbody.replaceChildren();for(const a of run.audit){const tr=element('tr');cell(tr,a.timestamp);cell(tr,a.action);cell(tr,a.actor);cell(tr,[a.line_id,a.field].filter(Boolean).join(' / ')||'—');cell(tr,a.field?formatValue(a.field,a.old_value)+' → '+formatValue(a.field,a.new_value):'—');cell(tr,a.reason);tbody.append(tr)}}
async function loadDemo(){const r=await api('/api/runs/demo',{method:'POST'});activeView='overview';await loadRuns(r.id);toast('Synthetic December demo loaded. Original inputs preserved.')}
async function init(){
 try{const schema=await api('/api/schema');schemas=schema.schemas;rules=schema.rules;for(const [k,v] of Object.entries(schemas)){const label=element('label',k.replace('_',' '));const input=element('input');input.type='file';input.name=k;input.required=true;input.accept='.csv,.xlsx';label.append(input,element('small',v.join(', ')));$('fileInputs').append(label)}
 for(const [k,v] of Object.entries(labels))$('ruleFilter').append(new Option(v,k));try{session=await api('/api/session');$('identity').value=session.role}catch{await login('analyst')}await loadRuns()}catch(e){toast(e.message,true)}
}
document.querySelectorAll('.nav').forEach(b=>b.addEventListener('click',()=>show(b.dataset.view)));
document.querySelectorAll('[data-go]').forEach(b=>b.addEventListener('click',()=>show(b.dataset.go)));
$('identity').addEventListener('change',()=>guarded(null,async()=>{await login($('identity').value);if(run)renderAll();toast('Switched to '+session.actor)}));
$('runSelect').addEventListener('change',()=>guarded(null,async()=>{if($('runSelect').value)await loadRun(Number($('runSelect').value));else{run=null;$('runTitle').textContent='Select or create a run';$('navFlags').textContent='—';$('navPending').textContent='—';show(activeView)}}));
$('demoBtn').addEventListener('click',()=>guarded($('demoBtn'),loadDemo));$('anotherDemo').addEventListener('click',()=>guarded($('anotherDemo'),loadDemo));
$('refreshBtn').addEventListener('click',()=>guarded($('refreshBtn'),async()=>{await loadRun(run.id);toast('Checks rerun against current payroll revision.')}));
$('exportBtn').addEventListener('click',()=>{if(run)location.href='/api/runs/'+run.id+'/export'});
for(const id of ['search','severityFilter','ruleFilter'])$(id).addEventListener(id==='search'?'input':'change',renderQueue);
$('sampleBtn').addEventListener('click',()=>{$('search').value='EMP10452';$('severityFilter').value='';$('ruleFilter').value='';show('exceptions');renderQueue();const f=run.flags.find(f=>f.employee_id==='EMP10452'&&f.code==='inactive_employee');if(f)inspect(f);else toast('No open sample flag in this run. Check the audit trail or load a fresh demo.')});
$('proposalForm').addEventListener('submit',e=>{e.preventDefault();guarded($('proposeBtn'),async()=>{await api('/api/runs/'+run.id+'/proposals',{method:'POST',body:{flag_id:selectedFlag.flag_id,version:run.version,reason:$('proposalReason').value,confirmed:$('confirmed').checked}});await loadRun(run.id);toast('Proposal saved; no payroll change yet. Open the Review desk.')})});
$('importForm').addEventListener('submit',e=>{e.preventDefault();guarded(e.submitter,async()=>{const r=await api('/api/runs/import',{method:'POST',body:new FormData(e.target)});activeView='overview';await loadRuns(r.id);e.target.reset();toast('Five source files validated and reconciled.')})});
init();
