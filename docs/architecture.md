# Architecture, design decisions and verification

## Process map

```mermaid
flowchart LR
 A[Five fictional sources CSV or XLSX] --> B[Validate schema and references]
 B -->|invalid| C[Reject import; no run persisted]
 B -->|valid| D[Immutable source ZIP and manifest]
 B --> E[Effective-dated workforce state]
 E --> F[Deterministic reconciliation rules]
 F --> G[Exception queue]
 G --> H[Analyst checks records and proposes]
 H --> I{Distinct reviewer}
 I -->|reject| J[Audit rejection; original unchanged]
 I -->|approve current evidence| K[Transactional applied revision]
 K --> F
 D --> L[Snapshot ZIP]
 J --> L
 K --> L
 F --> L
```

## Data and concurrency model

One SQLite file contains:
- `runs`: immutable original documents + JSON/manifest, current JSON and revision. Imported sources and their SHA-256 hashes stored together. Import validates all five before inserting the run atomically.
- `proposals`: links to run + flag + line and field, source-backed current/suggested values, reason and proposer; reviewer, status and timestamp once resolved. Partial unique index prevents multiple pending proposals for a flag.
- `audit`: imported, proposed, approved or rejected events. SQLite triggers reject update or delete of audit rows and updates to immutable imports. This is append-only at the application DB level, not tamperproof to DB administrators.

SQLite's `BEGIN IMMEDIATE` serializes write decisions. Both review and proposal run the rules against current evidence; a proposal requires current run revision and an unresolved flag. Approval rechecks old and suggested values. One transaction updates payroll, version, proposal and audit. Different open flags can coexist, but approving an exclusion may stale related flags; review refuses those stale proposals and lets reviewers reject. Snapshot GET/export use a read transaction.

## HTTP surface and security boundaries

| Endpoint | Function / role |
|---|---|
| GET / | static dashboard |
| POST /api/demo-login/{analyst\|reviewer} | choose a fictional identity |
| GET /api/session | active session |
| GET /api/schema | input schemas, public |
| GET /api/runs, GET /api/runs/{id} | read run for active demo identity |
| POST /api/runs/demo | analyst; generate deterministic fixture |
| POST /api/runs/import | analyst; multipart five sources |
| POST /api/runs/{id}/proposals | analyst; verified rationale and revision |
| POST /api/runs/{id}/proposals/{pid}/review | reviewer; independently reasoned decision |
| GET /api/runs/{id}/export | active demo identity, snapshot ZIP |

The backend assigns the actor; request bodies cannot set it. Writes require a session-specific random CSRF token and have role checks. Demo session cookie is HttpOnly, SameSite=Strict and capped to 60 minutes. X-Frame-Options, restrictive CSP, no-store for API data. DOM text is rendered with textContent; CSV exports prefix formula-leading cells to reduce spreadsheet injection risk. Byte-preserved originals are **not sanitized**; do not open untrusted raw inputs directly in spreadsheet software.

**Critical limitation:** identity selection is deliberately unrestricted in the local prototype. This is a role workflow simulation, not genuine auth, RBAC provisioning or separation of duties between real people. No external users, no internet deployment, no actual HR data. For a real product: organization OIDC/Supabase Auth; authorization against immutable account ID & org, Postgres normalized revision tables, row-level tenant policies, signed audit retention, encryption/secrets management, secure cookies, monitoring, protected upload limits, audited integration connectors and independent security/privacy review. Real segregation must ensure the same account cannot act both maker and checker. SQLite single-machine prototype gives repeatable testing without external service dependencies; no PostgreSQL/Supabase claim is made.

## Acceptance matrix

| Criterion | Expected evidence |
|---|---|
| Seeded fixture | 5,000 unique employees; 4,992 active; 5,012 payroll lines; 122 flags; exact category counts |
| Sample case | EMP10452 exit on Nov 15; ₹65,000 December; exclusion suggested only after settlement verification |
| Effective dates | transfer no company headcount change, rehire counted once, future events ignored |
| File validation | bad headers, bad dates, duplicate master IDs, missing employee references, period mismatch, empty, formulas refused |
| New import | mixed XLSX/CSV accepted and original byte hashes survive export |
| Maker/checker | analyst can't approve; reviewer can't propose; missing CSRF rejected; same actor denied |
| Review/change | pending unchanged, rejection unchanged, approval 122→121, exact old/new/reviewer/audit, double approval conflict |
| Data integrity | duplicate pending race yields one success + one conflict; cross-run proposal refused; stale proposal refused; restart persistence |
| Export | originals ZIP preserved, reviewed CSV, audit/proposals/remaining flags + manifest warning; not marked ready while flags/pending remain |
| UI | served HTML, CSS and JS; source input and guided sample, role switch, queue, review, audit and export controls |

See test-results.txt for observed automated results, not assumptions. Native production integrations and real identity are intentionally unimplemented.
