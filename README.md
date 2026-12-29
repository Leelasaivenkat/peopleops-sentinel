# PeopleOps Sentinel

**Actual workflow video:** [Watch the captioned terminal walkthrough (MP4)](docs/project-walkthrough.mp4) — Actual payroll reconciliation, maker/checker review and audit export. Recorded local interaction with synthetic data; no narration.

**An auditable payroll reconciliation control room** · HR Operations / HRIS / People Analytics portfolio  
*Reconcile five source files. Investigate exceptions. Separate the maker from the checker. Preserve the evidence.*

![PeopleOps Sentinel — seeded payroll control overview](docs/control-preview.png)

## The business problem

Payroll teams receive employee, attendance, leave, payroll and effective-dated job-change data from different systems. A spreadsheet mismatch may indicate an ordinary adjustment or a serious issue; neither should trigger an automatic payroll change. Sentinel is a runnable, local prototype for triaging exceptions and documenting a human decision before a corrected dataset is handed to payroll.

All employee names, payment references, records and amounts in this repository are fictional. This is a demonstration, not an employer project, payroll authorization tool, legal compliance engine or production HRIS.

## No-install guest walkthrough

**[Open the hosted guest demo](https://leelasaivenkat.github.io/peopleops-sentinel/guest-demo.html) · [Download HTML](docs/guest-demo.html).** If your browser displays GitHub source instead of the page, download the HTML and open the file directly — no app server, package installation, database or credentials needed.

This standalone guest walkthrough lets reviewers choose four independent synthetic reconciliation cases, each computed through the actual temporary SQLite Store proposal and distinct reviewer approval workflow. All begin with 122 exceptions; pending review leaves 122; approval closes the selected flag and leaves 121.

| Scenario | Fictional employee | Source-backed change | Included payroll lines after approval |
|---|---|---|---:|
| Inactive employee | EMP10452 | Included 1 → 0 (only after fictional settlement verification) | 5,011 |
| Attendance mismatch | EMP10001 | Unpaid days 1 → 0 | 5,012 |
| Approved paid leave deducted | EMP10044 | Deducted paid-leave days 1 → 0 | 5,012 |
| Salary mismatch | EMP10065 | ₹62,000 → ₹60,000 salary reference | 5,012 |

Each case is independently initialized from the same original 5,000-person synthetic fixture. Changing cases clears the previous proposal, reviewer confirmation, approval and in-memory audit, rather than combining unrelated outcomes. The guest takes no free-text or files, makes no network calls, persists nothing, does not rerun the full reconciliation engine and performs no actual payroll actions. The evidenced salary reference is not proven financial loss. The runnable local app supports the complete seven-control reconciliation, transactional review, imports and ZIP exports.

Guest acceptance: **14/14** automated JS contract tests passed, including all four scenario paths, exact embedded backend evidence, approval/rejection/reset and scenario switching. This is a dependency-free DOM contract, not a new visual browser test. See [guest test results](docs/guest-test-results.txt). Reproduce the computed evidence and refresh the offline demo:

```sh
python scripts/generate_evidence.py
python scripts/sync_guest_fixture.py
node --test tests/test_guest_demo.cjs
python -m unittest discover -s tests -v
```

The evidence generator uses independent temporary databases. Audit timestamps are generated at execution time. Source tables and source hashes stay unchanged.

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

See [data dictionary](docs/data-dictionary.md), [architecture and acceptance criteria](docs/architecture.md), [automated validation](docs/test-results.txt), [HTTP smoke](docs/http-smoke.txt), and [computed audit evidence](docs/seeded-evidence.json).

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

This is an AI-assisted portfolio implementation created from an explicitly specified case study for Leela Sai Venkat Vamupalli. It is newly developed demonstration work, not claimed historical job experience. The owner supplied the portfolio brief and priorities. AI assistance produced substantial implementation and tests. Independently completed technical work is not yet documented; the repository provides reproducible demonstrations, source and validation evidence.
