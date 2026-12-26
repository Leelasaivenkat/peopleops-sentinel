# Data dictionary and control definitions

## Source contract

Each file represents one payroll period. UTF-8 CSV or one-sheet XLSX; literal values only (formula cells refused). Headers must exactly match the order shown in the included fixtures. Dates are ISO YYYY-MM-DD. Payroll period is YYYY-MM. Maximum 25,000 non-header rows and 8 MB per compressed file; expanded workbook size has a separate 35 MB guard. Identifiers are letters followed by letters/digits/underscore/hyphen, unique within the corresponding source key. Numeric strings are nonnegative integer counts or paise. No real bank account numbers, names, attendance exports or financial records are supplied.

| Source | Grain / key | Columns (order) |
|---|---|---|
| `employees` | one row per employee, PK employee_id | employee_id, display_name, hire_date, department, monthly_salary_paise, bank_ref |
| `attendance` | one row per employee per selected month | employee_id, period, unpaid_days |
| `leave` | one row per employee per selected month | employee_id, period, approved_paid_days |
| `payroll` | one line, PK line_id; employee_id may repeat | line_id, employee_id, period, department, monthly_salary_paise, unpaid_days, paid_leave_deducted_days, bank_ref, included |
| `job_changes` | one event, PK event_id; no same-day ambiguous events | event_id, employee_id, effective_date, event_type, department, monthly_salary_paise |

`included` is "1" or "0". Exclusion preserves the line and full original source. The reviewed export still contains excluded rows; a downstream system must explicitly filter and independently review. Salary is integer paise (₹65,000 = 6,500,000 paise). `bank_ref` is an illustrative nonfinancial synthetic token. Empty is valid for payroll specifically to surface missing details. Master bank reference may also be absent; no suggestion is invented in that case. A single payment account might not fit a real payroll system; it is not verified here.

Job change types: exit, rehire, transfer, salary_change. Transfer needs destination department; salary_change needs amount. Other event fields must be blank. Events are applied in chronological order up to inclusive period-end. A rehire is only valid after an exit; transfer/salary changes require active status. Future changes are validated but not applied to prior runs. This model snapshots active status; it does not prorate salaries by day, handle multiple concurrent employment contracts, leaves of absence or statutory calculations.

## Rules

| Rule | Deterministic condition | Suggested action (requires evidence + independent review) |
|---|---|---|
| attendance_mismatch | payroll unpaid_days differs from attendance | align to approved attendance |
| approved_leave_deducted | paid_leave_deducted_days > 0 and approved_paid_days > 0 | remove paid leave deduction after leave-policy review |
| salary_mismatch | payroll monthly_salary_paise differs from effective HR | align to effective HR amount |
| department_mismatch | payroll department differs from effective HR | align to effective department |
| duplicate_employee_id | second/subsequent included payroll line after sorting by line_id | review arrears/adjustments before exclusion |
| inactive_employee | included first payroll line for employee inactive at month-end | investigate final settlement/arrears before exclusion |
| missing_bank_details | included payroll bank_ref absent | verify approved HR master reference, or leave unresolved |

Duplicate rows get the duplicate control only, because reconciling another row in addition to the canonical included line could misleadingly double-count. The prototype chooses smallest sorted line_id as canonical; a production system would classify pay-component and adjustment types instead of presuming one monthly line. Every control is advisory and the UI never sends a payment.

## Controls not covered

Negative adjustments, payroll component tables, statutory rates, partial-month salary, holiday calendars, overtime rules, benefits, retroactive terms, actual bank verification, multiple employment contracts, role permission provisioning, formal final approval. A real deployment requires organization-specific data and policy review, legal review, privacy controls, and integration validation.
