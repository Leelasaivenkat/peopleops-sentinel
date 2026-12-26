# Study and demonstrate the system

## 2-minute walkthrough script

- **0:00–0:20** "This is a fictional monthly payroll control problem. Five data sources combine into a month-end snapshot. 5,000 employee records do not mean 5,000 active employees: eight exits leave 4,992 active. There are 122 exceptions."
- **0:20–0:45** Select EMP10452. "The HR timeline shows inactive as of November 15, but December payroll contains ₹65,000. A final settlement could explain the line; I do not auto-deduct anything."
- **0:45–1:10** Enter a synthetic rationale and submit proposal as Asha. Show flags unchanged. "Maker proposes, checker independently reviews."
- **1:10–1:35** Switch to Dev, open Review desk, enter independent synthetic evidence and approve. "The transaction updates the current revision only. It excludes the line, keeps original bytes and logs the change."
- **1:35–2:00** Show 121 remaining flags, audit old 1→0 and actor/time. Export ZIP and point to original files, reviewed snapshot, remaining exceptions and manifest. "This is reconciliation evidence and not permission to disburse funds."

## Questions a recruiter can ask

1. **How do you know which table wins?** The demo explicitly uses the approved attendance and HR master sources. Source hierarchy is a business assumption, not proof of truth. A real organization owns each field and escalation paths.
2. **Why a rule instead of AI?** Payroll controls should be deterministic, explainable and repeatable. AI may summarize evidence with guardrails; it should not infer bank details or change payroll.
3. **What is effective dating?** Apply dated job events through inclusive month end. A transfer changes department but no company headcount. Rehire transitions from inactive to active on one existing employee key.
4. **Why integer paise?** Avoid binary floating point rounding for money; no conversion to payable/net salary is done.
5. **How do you handle duplicates?** The fixture expects one included line per employee; additional sorted lines flagged. Production legitimate arrears and adjustments require component classification. Never call a duplicate fraud merely from the rule.
6. **What prevents double approvals?** SQLite immediate write lock, status check and fresh flag evidence; update payroll version and audit in one transaction. An isolated pending proposal does not change payroll.
7. **What is auditable?** Exact imported bytes and hashes, original values, current revisions, reasons, timestamps, actors; tests verify append-only DB triggers. Privileged administrators can still tamper; production needs external immutable retention.
8. **Why not Postgres or real Auth yet?** This is portable local evidence. Real web deployment requires Postgres, identity-provider verification, tenant isolation, security testing and privacy controls. Switching demo roles cannot establish real independent identities.
9. **What are your weaknesses?** Model only one period and canonical payroll line; no employee self-service, component payroll, tax/statutory policy, signed source approvals, or disbursement. These are consciously omitted, not hidden.
10. **What did you personally do?** State the project is an AI-assisted portfolio prototype. Describe only the components you have personally reviewed, reproduced or modified. Run the demo and tests yourself and make a meaningful change, such as an effective salary event, before claiming you can explain it.

## Practice labs

- Change one synthetic payroll amount in the CSV, import a new named run, predict the new flag count and test the salary rule.
- Move a transfer from December to January and predict its effect on the current December department comparison.
- Propose a change and reject it. Show that payroll remains unchanged; then propose again.
- Inspect the original ZIP hash and compare a reviewed payroll row. Explain why no raw file is overwritten.
- Modify a rule's test case and execute only the domain test first, then the complete suite. Document your actual modification transparently.
