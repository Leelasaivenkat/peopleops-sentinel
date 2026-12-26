/* Dependency-free tests for the standalone browser guest simulation.
 * DOM contract harness uses a minimal in-memory document; not a full browser test.
 */
'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const root=path.resolve(__dirname,'..'),html=fs.readFileSync(path.join(root,'docs/guest-demo.html'),'utf8');
const expected=JSON.parse(fs.readFileSync(path.join(root,'docs/seeded-evidence.json'),'utf8'));
const embedded=JSON.parse(html.match(/<script type="application\/json" id="fixture">([\s\S]*?)<\/script>/)[1]);
const logic=html.match(/<script id="guest-logic">([\s\S]*?)<\/script>/)[1];
const ui=html.match(/<script id="guest-ui">([\s\S]*?)<\/script>/)[1];
const controller=()=>{const sandbox=vm.createContext({fixture:JSON.parse(JSON.stringify(embedded))});vm.runInContext(logic+'\ncontroller=createGuestController(fixture);'.replace('controller=','globalThis.controller='),sandbox);return sandbox.controller};
function go(c,s,action){let r=c.reduce(s,action);assert.equal(r.ok,true,r.message);return r.state}
function pending(c){let s=c.initialState();s=go(c,s,{type:'inspect'});return go(c,s,{type:'propose',reason:'verified',confirmed:true})}
test('embedded fixture byte content resolves to exactly the committed computed evidence',()=>{
 assert.deepEqual(embedded,expected);
 assert.equal(embedded.synthetic_only,true);
 assert.equal(embedded.inspected_flag.employee_id,'EMP10452');
 assert.equal(embedded.inspected_flag.evidence.job_events[0].effective_date,'2026-11-15');
 assert.equal(embedded.inspected_flag.evidence.payroll_salary_paise,'6500000');
});
test('initial metrics match all source counts and 122 exception flags',()=>{
 const c=controller(),v=c.view(c.initialState());assert.equal(v.summary.flags,122);
 assert.equal(v.summary.employees,5000);assert.equal(v.summary.headcount,4992);
 assert.equal(v.summary.payroll_lines,5012);assert.equal(v.summary.severity_counts.Critical,43);
 assert.equal(Object.values(v.summary.counts).reduce((a,b)=>a+b,0),122);
});
test('proposal requires prior inspection, fixed reason, evidence confirmation',()=>{
 const c=controller(),s=c.initialState();assert.equal(c.reduce(s,{type:'propose',reason:'verified',confirmed:true}).ok,false);
 const inspected=go(c,s,{type:'inspect'});assert.equal(c.reduce(inspected,{type:'propose',reason:'arbitrary text',confirmed:true}).ok,false);
 assert.equal(c.reduce(inspected,{type:'propose',reason:'verified',confirmed:false}).ok,false);
});
test('pending proposal never changes counts or inclusion; no repeat proposal',()=>{
 const c=controller(),s=pending(c),v=c.view(s);assert.equal(v.summary.flags,122);assert.equal(v.revision,0);
 assert.equal(v.currentValue,'1');assert.equal(v.audit.length,2);assert.equal(v.audit[1].actor,'Asha · Analyst');assert.equal(v.audit[1].action,'proposed');
 assert.equal(c.reduce(s,{type:'propose',reason:'verified',confirmed:true}).ok,false);
});
test('review cannot precede proposal or use an unmatched reason',()=>{
 const c=controller();assert.equal(c.reduce(c.initialState(),{type:'review',decision:'approve',reason:'verified',confirmed:true}).ok,false);
 const s=pending(c);assert.equal(c.reduce(s,{type:'review',decision:'approve',reason:'uncertain',confirmed:true}).ok,false);
 assert.equal(c.reduce(s,{type:'review',decision:'reject',reason:'verified',confirmed:true}).ok,false);
 assert.equal(c.reduce(s,{type:'review',decision:'approve',reason:'verified',confirmed:false}).ok,false);
});
test('independent simulated approval shows exact backend result 122→121',()=>{
 const c=controller(),s=go(c,pending(c),{type:'review',decision:'approve',reason:'verified',confirmed:true}),v=c.view(s);
 assert.deepEqual(JSON.parse(JSON.stringify(v.summary)),expected.after);assert.equal(v.summary.flags,121);
 assert.equal(v.summary.payroll_lines,5011);assert.equal(v.summary.counts.inactive_employee,7);assert.equal(v.summary.severity_counts.Critical,42);
 assert.equal(v.revision,1);assert.equal(v.currentValue,'0');assert.equal(v.originalValue,'1');
 assert.equal(v.audit[2].actor,'Dev · Reviewer');assert.notEqual(v.audit[1].actor,v.audit[2].actor);
 assert.equal(v.audit[2].old,'1');assert.equal(v.audit[2].next,'0');
 assert.equal(c.reduce(s,{type:'review',decision:'approve',reason:'verified',confirmed:true}).ok,false);
 assert.equal(expected.before.flags,122);
});
test('rejection and reopen preserve original, and later independent approval works',()=>{
 const c=controller(),s=go(c,pending(c),{type:'review',decision:'reject',reason:'uncertain',confirmed:true});
 assert.equal(c.view(s).summary.flags,122);assert.equal(c.view(s).currentValue,'1');
 assert.equal(c.view(s).audit[2].action,'rejected');assert.equal(c.view(s).audit[2].old,c.view(s).audit[2].next);
 let reopened=go(c,s,{type:'reopen'});reopened=go(c,reopened,{type:'propose',reason:'verified',confirmed:true});const approved=go(c,reopened,{type:'review',decision:'approve',reason:'verified',confirmed:true});
 assert.equal(c.view(approved).summary.flags,121);assert.equal(c.view(approved).audit.length,5);
});
test('reset restores exact original state and clears simulated audit',()=>{
 const c=controller(),s=go(c,pending(c),{type:'review',decision:'approve',reason:'verified',confirmed:true}),r=go(c,s,{type:'reset'});
 assert.equal(c.view(r).summary.flags,122);assert.equal(c.view(r).audit.length,1);assert.equal(r.inspected,false);
});
test('no external scripts, links, uploads, free text, network APIs or persistence',()=>{
 assert.match(html,/connect-src 'none'/);assert.match(html,/form-action 'none'/);
 assert.doesNotMatch(html,/<(?:script|img|link)[^>]*\s(?:src|href)=/i);
 assert.doesNotMatch(html,/<(?:textarea|form)\b|<input\b[^>]*type="(?:file|text|email|number|password)"/i);
 assert.doesNotMatch(logic+ui,/\b(?:fetch|XMLHttpRequest|WebSocket|localStorage|sessionStorage|indexedDB|sendBeacon)\b/);
});
class Element{
 constructor(tag='div'){this.tag=tag;this.children=[];this.attrs={};this.handlers={};this.textContent='';this.value='';this.checked=false;this.disabled=false;this.hidden=false;this.className=''}
 append(...nodes){this.children.push(...nodes)}
 replaceChildren(...nodes){this.children=nodes}
 setAttribute(k,v){this.attrs[k]=String(v)}
 removeAttribute(k){delete this.attrs[k]}
 addEventListener(k,v){this.handlers[k]=v}
 focus(){}
 closest(){return null}
 trigger(k){assert.ok(this.handlers[k],'handler '+k);this.handlers[k]({target:this})}
}
function guestDOM(){
 const nodes={};for(const [,id] of html.matchAll(/\bid="([^"]+)"/g))nodes[id]=new Element();
 nodes.fixture.textContent=JSON.stringify(embedded);
 const sandbox=vm.createContext({document:{getElementById:id=>{assert.ok(nodes[id],'bound id: '+id);return nodes[id]},createElement:t=>new Element(t)},Intl,Set});
 vm.runInContext(logic+'\n'+ui,sandbox);
 return nodes;
}
function interaction(nodes,key,value){nodes[key].value=value;nodes[key].trigger('change')}
function checkbox(nodes,key){nodes[key].checked=true;nodes[key].trigger('change')}
test('UI DOM contract performs full click path and rerenders counts, evidence and audit',()=>{
 const d=guestDOM();assert.equal(d.flags.textContent,'122');assert.equal(d.bars.children.length,7);assert.equal(d.sources.children.length,5);assert.equal(d.audit.children.length,1);
 assert.equal(d.evidencePanel.hidden,true);d.inspect.trigger('click');
 assert.equal(d.evidencePanel.hidden,false);assert.equal(d.lineId.textContent,'PAY00452');assert.equal(d.salary.textContent,'₹65,000');
 interaction(d,'analystReason','verified');assert.equal(d.propose.disabled,true);checkbox(d,'analystCheck');assert.equal(d.propose.disabled,false);d.propose.trigger('click');
 assert.equal(d.reviewPanel.hidden,false);assert.equal(d.flags.textContent,'122');assert.equal(d.audit.children.length,2);
 interaction(d,'reviewReason','verified');checkbox(d,'reviewCheck');assert.equal(d.approve.disabled,false);assert.equal(d.reject.disabled,true);d.approve.trigger('click');
 assert.equal(d.flags.textContent,'121');assert.equal(d.lines.textContent,'5,011');assert.equal(d.oldValue.textContent,'Included (1)');assert.equal(d.newValue.textContent,'Excluded (0)');assert.equal(d.audit.children.length,3);assert.equal(d.resultPanel.hidden,false);
 d.reset.trigger('click');assert.equal(d.flags.textContent,'122');assert.equal(d.audit.children.length,1);assert.equal(d.evidencePanel.hidden,true);
});
test('UI rejection route keeps 122 and allows controlled reopen',()=>{
 const d=guestDOM();d.inspect.trigger('click');interaction(d,'analystReason','verified');checkbox(d,'analystCheck');d.propose.trigger('click');
 interaction(d,'reviewReason','uncertain');checkbox(d,'reviewCheck');assert.equal(d.approve.disabled,true);assert.equal(d.reject.disabled,false);d.reject.trigger('click');
 assert.equal(d.flags.textContent,'122');assert.equal(d.resultTitle.textContent,'Rejected; the original remains');assert.equal(d.again.hidden,false);
 d.again.trigger('click');assert.equal(d.analystPanel.hidden,false);assert.equal(d.propose.disabled,true);
});
test('all four embedded scenarios match independently computed evidence and source hashes',()=>{
 assert.deepEqual(Object.keys(embedded.scenarios),['inactive_employee','attendance_mismatch','approved_leave_deducted','salary_mismatch']);
 for(const [code,fixture] of Object.entries(embedded.scenarios)){
  assert.equal(fixture.inspected_flag.code,code);
  assert.equal(fixture.before.flags,122);
  assert.equal(fixture.pending_proposal_flags,122);
  assert.equal(fixture.after.flags,121);
  assert.equal(fixture.after.counts[code],fixture.before.counts[code]-1);
  assert.equal(fixture.revision,1);
  assert.deepEqual(fixture.export_manifest.source_files,expected.export_manifest.source_files);
  assert.equal(fixture.after.payroll_lines,code==='inactive_employee'?5011:5012);
  assert.equal(fixture.audit[1].new_value,fixture.inspected_flag.suggested);
  assert.notEqual(fixture.audit[1].actor,fixture.audit[2].actor);
 }
});
test('actual UI completes every case, correct values and counts, then resets on switch',()=>{
 const d=guestDOM();
 for(const [key,f] of Object.entries(embedded.scenarios)){
  interaction(d,'scenarioPicker',key);
  assert.equal(d.flags.textContent,'122');assert.equal(d.lines.textContent,'5,012');assert.equal(d.audit.children.length,1);
  assert.equal(d.evidencePanel.hidden,true);assert.equal(d.reviewPanel.hidden,true);assert.equal(d.approve.disabled,true);
  d.approve.trigger('click');assert.equal(d.flags.textContent,'122'); // direct stale click must not approve
  d.inspect.trigger('click');assert.equal(d.lineId.textContent,f.inspected_flag.line_id);
  assert.equal(d.caseSummary.textContent,f.inspected_flag.explanation);
  assert.equal(d.analystVerifiedOption.textContent,f.verification_reason);
  if(key==='attendance_mismatch'||key==='approved_leave_deducted'){
   assert.equal(d.oldValue.textContent,'1');assert.equal(d.newValue.textContent,'0');
  }
  if(key==='salary_mismatch'){
   const money=new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR',maximumFractionDigits:0});
   assert.equal(d.oldValue.textContent,money.format(Number(f.inspected_flag.old)/100));
   assert.equal(d.newValue.textContent,money.format(Number(f.inspected_flag.suggested)/100));
  }
  interaction(d,'analystReason','verified');checkbox(d,'analystCheck');d.propose.trigger('click');
  assert.equal(d.flags.textContent,'122');interaction(d,'reviewReason','verified');checkbox(d,'reviewCheck');d.approve.trigger('click');
  assert.equal(d.flags.textContent,'121');assert.equal(d.lines.textContent,new Intl.NumberFormat('en-IN').format(f.after.payroll_lines));assert.equal(d.audit.children.length,3);
 }
 d.reset.trigger('click');assert.equal(d.flags.textContent,'122');assert.equal(d.audit.children.length,1);
 assert.equal(d.caseEmployee.textContent,embedded.scenarios.salary_mismatch.inspected_flag.employee_id);
});
test('switching a pending proposal clears review state and checked confirmation',()=>{
 const d=guestDOM();d.inspect.trigger('click');interaction(d,'analystReason','verified');checkbox(d,'analystCheck');d.propose.trigger('click');
 interaction(d,'reviewReason','verified');checkbox(d,'reviewCheck');assert.equal(d.approve.disabled,false);
 interaction(d,'scenarioPicker','attendance_mismatch');assert.equal(d.reviewCheck.checked,false);assert.equal(d.reviewReason.value,'');assert.equal(d.approve.disabled,true);
 d.approve.trigger('click');assert.equal(d.flags.textContent,'122');assert.equal(d.audit.children.length,1);
});
