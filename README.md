# PeopleOps Sentinel

**An auditable payroll reconciliation control room** · HR Operations / HRIS / People Analytics portfolio  
*Reconcile five source files. Investigate exceptions. Separate the maker from the checker. Preserve the evidence.*

![PeopleOps Sentinel — seeded payroll control overview](docs/control-preview.png)

## The business problem

Payroll teams receive employee, attendance, leave, payroll and effective-dated job-change data from different systems. A spreadsheet mismatch may indicate an ordinary adjustment or a serious issue; neither should trigger an automatic payroll change. Sentinel is a runnable, local prototype for triaging exceptions and documenting a human decision before a corrected dataset is handed to payroll.

All employee names, payment references, records and amounts in this repository are fictional. This is a demonstration, not an employer project, payroll authorization tool, legal compliance engine or production HRIS.

## No-install guest walkthrough

**[Download or open the standalone guest demo](docs/guest-demo.html).** If your browser displays GitHub source instead of the page, download the HTML and open the file directly — no app server, package installation, database or credentials needed.

This static walkthrough uses the exact committed synthetic backend evidence to simulate the analyst proposal and different reviewer decision for EMP10452, including the observed 122 → 121 result, before/after row and an in-memory audit sequence. It does not accept free-text or files, contact a backend, persist data, rerun all 5,000 records or perform real payroll actions. Use the local app below to exercise actual imports, transactional persistence and ZIP exports.

Guest acceptance: **11/11** automated checks passed, including browser-script state transitions, exact source evidence, approve/reject/reset and a dependency-free DOM contract harness; full browser visual testing is separate. See [guest test results](docs/guest-test-results.txt). Run: `node --test tests/test_guest_demo.cjs`. After regenerating backend evidence, run `python scripts/sync_guest_fixture.py` and rerun the tests.

## Reproduce the full local demo

**Python 3.12** (tested), no cloud account, keys or external services. Install the listed packages, then launch locally:

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn sentinel.app:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000/**. Select **Load December demo**. You can also download or clone the source and import the five files in `sample-data/` using the **Import run** tab. CSV and single-sheet XLSX with exact schema headers are supported. Set `SENTINEL_DB` to a different local SQLite file for an isolated workspace. Stop the server with Ctrl+C. Database rows survive restart; local demo sessions expire after an hour or a server restart.

### Two-minute demonstration

1. Start the December run as **Asha · Analyst**. Verify 5,000 unique employee records, 4,992 active headcount, 5,012 included payroll lines, 122 flags.
2. Click **Inspect sample case**. EMP10452 has a November 15 exit and a ₹65,000 December salary reference. The flag compares included vs excluded and displays the effective timeline.
3. Read the evidence. For this **fictional demo only**, enter a reason such as “Verified sample case has no outstanding final settlement or arrears; exclusion approved for review.” Confirm evidence reviewed and submit the proposal. Counts remain 122 until independent review.
4. Switch identity to **Dev · Reviewer**, open Review desk, write an independent reason and approve. The count becomes 121; the inactive control drops 8 → 7. The payroll line is excluded, not erased.
5. Open Audit trail, inspect actor, time, old/new and reason. Export the ZIP. Read `manifest.json`, the original unchanged inputs, reviewed payroll, audit and remaining flags. No payment is generated.

See [walkthrough and interview guide](docs/demo-and-interview.md), [data dictionary](docs/data-dictionary.md), [architecture and acceptance criteria](docs/architecture.md), [automated validation](docs/test-results.txt), [HTTP smoke](docs/http-smoke.txt), and [computed audit evidence](docs/seeded-evidence.json).

## What the synthetic analysis actually shows

| Control | Exceptions | Severity |
|---|---:|---|
| Attendance mismatch | 43 | High |
| Approved paid leave deducted | 21 | High |
| Salary mismatch | 17 | Critical |
| Department mismatch | 15 | Medium |
| Additional payroll line | 12 | Critical |
| Inactive employee on payroll | 8 | Critical |
| Missing bank reference | 6 | Critical |
| **Total flags** | **122** | |

- Critical: 43; High: 64; Medium: 15. Flags and employees are distinct measures; the controlled fixture has 122 employees with flags, but multiple rules can flag a single employee in an imported case.
- 5,000 master records are not the same as headcount. Eight employees exited before month end. A December transfer changes department, not headcount. One employee exits in October and returns December; the rehire is counted once.
- Duplicate payroll lines may represent legitimate arrears; the rule flags subsequent included lines, not “fraud.” Verify before approval.
- A payroll salary reference is **not net pay or loss**. Salary and days are reconciled as independent inputs; taxes, statutory calculations, final settlement and disbursement are outside scope.

## Implementation

| Layer | Choice |
|---|---|
| Browser UI | HTML/CSS/JavaScript, responsive and keyboard-accessible |
| API | FastAPI, typed request bodies and file uploads |
| Ingestion | Built-in CSV and OpenPyXL for XLSX; exact schemas, UTF-8, validation |
| Reconciliation | Deterministic Python rules; effective dates and month-end status |
| Persistence | SQLite with transaction boundaries, uniqueness and immutable-source/audit triggers |
| Verification | Python unittest + FastAPI TestClient; JS syntax and HTTP smoke tests |

The suggested production architecture uses PostgreSQL and separate organization-managed identity. SQLite and demo identities keep this portfolio version installable without services. The role-switch feature is deliberately local; the two users are simulated identities, **not genuine authentication or organizational separation of duty**. Server-side role checks, distinct reviewer identity, CSRF token, version and live evidence checks are nonetheless exercised in automated tests. Do not expose the demo server publicly.

## Repository map

```
sentinel/domain.py      schema, rules, effective-dated logic, deterministic generator
sentinel/store.py       transaction, immutable imports, review, audit and export
sentinel/app.py         REST API and session role safeguards
static/                 local dashboard and workflow
sample-data/            five reproducible synthetic source files
tests/                  domain, import, permissions, stale and concurrent review tests
docs/                   architecture, data dictionary, guide and computed preview
```

Run tests:

```bash
SENTINEL_DB=/tmp/sentinel-test-import.db python -m unittest discover -s tests -v
node --check static/app.js
python scripts/http_smoke.py
```

Observed: 28/28 automated tests passed and a real loopback HTTP smoke completed. The computed preview is not a browser screenshot; a full visual browser walkthrough has not been verified. See [validation notes](docs/validation-notes.md). The test suite uses temporary databases. To regenerate the committed fixture:

```bash
python scripts/generate_fixture.py
```

## Development and contribution

This is an AI-assisted portfolio implementation created from an explicitly specified case study for Leela Sai Venkat Vamupalli. It is newly developed demonstration work, not claimed historical job experience. The repository records the design, test results, synthetic-data provenance and known limitations so the portfolio owner can study, reproduce and accurately explain the work. The owner should use the walkthrough, independently run the tests and experiment with the review path before an interview. Do not present skills not demonstrated here as personal expertise.
