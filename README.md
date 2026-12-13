# Ghost Data Still Exists — AI-Powered Deletion Audit Agent

**HackerRank Orchestrate — October 2026 Edition**

An offline, deterministic deletion-audit engine built for the **Ghost Data Still Exists** challenge. It audits whether user personal-data deletion requests across a commerce platform (**Northstar Shop**) were genuinely completed as of each case's `audit_at` cutoff — even when internal dashboards report **Complete**.

---

## Table of Contents

1. [Problem Overview](#problem-overview)
2. [Architecture & Pipeline](#architecture--pipeline)
3. [Repository Structure](#repository-structure)
4. [Step-by-Step: How the Agent Works](#step-by-step-how-the-agent-works)
5. [Prerequisites & Setup](#prerequisites--setup)
6. [Step-by-Step: Running the Agent](#step-by-step-running-the-agent)
7. [Dataset & Evidence Breakdown](#dataset--evidence-breakdown)
8. [Output Contract & Allowed Operations](#output-contract--allowed-operations)
9. [Evaluation Results & Performance](#evaluation-results--performance)
10. [Packaging & Submission Checklist](#packaging--submission-checklist)
11. [Security, Logging & Rules](#security-logging--rules)
12. [Challenge Link](#challenge-link)

---

## Problem Overview

Northstar Shop lost **$2.4 million** after a customer whose deletion request was marked **"Complete"** reappeared as ghost data across secondary systems and tried to re-register.

For every request in `dataset/deletion_requests.csv`, this agent must:

1. **Determine intent** — verify whether `request_text` (possibly multilingual) actually authorizes deletion. Non-deletion requests (e.g., data exports, marketing opt-outs, login resets) return `NOT_APPLICABLE` with `steps_json=[]`.
2. **Resolve identity** — reconstruct the user's current and historical identifiers (`user_id`, emails, phones, email hashes, and names).
3. **Investigate evidence at `audit_at`** — inspect databases, replicas, logs, JSON exports, plain-text records, and PDFs captured at or before the case's `audit_at` timestamp, ignoring later evidence and never trusting `reported_status` alone.
4. **Apply deletion policy** — enforce `dataset/deletion_rules.csv`, distinguishing records that must be deleted, redacted (including `ACCOUNT_TOMBSTONE` records), anonymized, or retained.
5. **Emit a deterministic audit plan** — return `COMPLETE` with evidence-backed verification steps, or `INCOMPLETE` with findings, an ordered remediation plan (disabling active data flows and blocking unsafe restores before modifying dependent records), and post-remediation verification checks.

---

## Architecture & Pipeline

```mermaid
flowchart TD
    A["dataset/deletion_requests.csv (518 cases)"] --> B["Step 1: Intent Gate (code/intent.py)"]
    B -->|Non-deletion| Z["NOT_APPLICABLE · steps_json=[]"]
    B -->|Authorized deletion| C["Step 2: Identity Resolver (code/identity.py)"]
    C -->|"user_identities.csv + user_audit_log.csv"| D["Step 3: Evidence Index (code/evidence.py)"]
    D -->|"SQLite snapshots, JSON, logs, TXT, PDFs"| E["Step 4: Temporal Cutoff (captured_at <= audit_at)"]
    E --> F["Step 5: Policy & Findings Engine (code/main.py)"]
    F --> G["Step 6: Deterministic Step Sorter (code/planner.py)"]
    G --> H["output.csv (518 rows, sorted by case_id)"]
```

---

## Repository Structure

```text
.
├── code/
│   ├── __init__.py
│   ├── main.py              # Entry point & GhostDataAuditEngine orchestrator
│   ├── identity.py          # Current & historical identity graph resolver
│   ├── intent.py            # Multilingual deletion intent classifier
│   ├── evidence.py          # Multi-format evidence parser & trace correlator
│   ├── planner.py           # Canonical phase/operation/system/resource sorter
│   ├── audit.py             # Modular DeletionAuditor scaffold
│   └── evaluation/          # Evaluation runner & reports (bundled in code.zip)
│       ├── main.py
│       ├── evaluation_report.md
│       └── usage_report.md
├── evaluation/              # Top-level evaluation & usage reports
│   ├── evaluation_report.md
│   └── usage_report.md
├── dataset/                 # Participant-facing input data (excluded from code.zip)
│   ├── deletion_requests.csv
│   ├── sample_deletion_requests.csv
│   ├── sample_output.csv
│   ├── user_identities.csv
│   ├── user_audit_log.csv
│   ├── system_activity.csv
│   ├── deletion_rules.csv
│   ├── evidence_files.csv
│   ├── output.csv           # Blank reference template
│   └── evidence/            # 94 evidence files across 5 subdirectories
│       ├── databases/       # 24 SQLite-compatible .sql snapshots
│       ├── documents/       # 4 PDF documents
│       ├── images/          # 11 image artifacts
│       ├── logs/            # 26 structured / key-value log files
│       └── records/         # 29 JSON / TXT record exports
├── output.csv               # Generated final submission (header + 518 data rows)
├── problem_statement.md     # Full challenge specification
├── AGENTS.md                # Agent contract & logging rules
├── log.txt                  # Append-only session transcript (chat_transcript)
├── .env                     # Local secrets (gitignored, never commit)
└── README.md                # This file
```

---

## Step-by-Step: How the Agent Works

### Step 1 — Intent Classification (`code/intent.py`)
`is_deletion_request(request_text)` screens each request for explicit non-deletion phrasing across English, French, Spanish, and Japanese (such as requests to only unsubscribe, reset a login, or keep the account). Non-deletion requests immediately return:

```csv
case_000,NOT_APPLICABLE,[]
```

### Step 2 — Current & Historical Identity Resolution (`code/identity.py`)
`IdentityResolver` loads `user_identities.csv` and `user_audit_log.csv` into an in-memory multi-key lookup graph. Given a request email (current **or** historical), `resolve()` returns a unified profile containing:

- `user_id` (stable internal reference)
- `all_emails` (current + prior emails)
- `all_phones` (current + prior phone numbers)
- `all_hashes` (current + prior `email_hash` values)
- `all_names` (current + prior names)

This catches orphaned records still keyed under outdated emails, phone numbers, or SHA-256 email hashes.

### Step 3 — Multi-Format Evidence Parsing (`code/evidence.py`)
`EvidenceIndex` reads `dataset/evidence_files.csv` and indexes all supported files under `dataset/evidence/`:

- **SQL snapshots (`.sql`)**: Executed directly in an in-memory `sqlite3` database (`:memory:`). Inspects relational columns and unwraps embedded `record_json` payloads to detect primary/replica drift, `account_service`, `search_service`, `analytics_platform`, `support_platform`, `security_service`, and `identity_service` records.
- **Logs (`.log`)**: Uses multi-line `trace_id` correlation in `_parse_all_logs()` so identity attributes from start events and resource states from completion events are linked accurately.
- **Record exports (`.json`, `.txt`) & PDFs (`.pdf`)**: Parsed for resource identifiers, exposure flags, active data flows, and restore-block statuses.

### Step 4 — Temporal Filtering (`captured_at <= audit_at`)
For each case, `GhostDataAuditEngine.audit_case()` strictly discards any evidence captured after the case's `audit_at` timestamp, ensuring future events never leak into past audit decisions.

### Step 5 — Policy Matching & Remediation Synthesis (`code/main.py`)
Matched evidence records are deduplicated by `resource_id` and mapped to the required operations:

| Condition / Finding | Remediation | Post-Remediation Verification |
|---|---|---|
| `REPORT_ACTIVE_DATA_FLOW` | `DISABLE_DATA_FLOW` (`DISABLED`) | `VERIFY_DATA_FLOW_DISABLED` (`DISABLED`) |
| `REPORT_RESTORE_RISK` | `BLOCK_RESTORE` (`BLOCKED`) | `VERIFY_RESTORE_BLOCKED` (`BLOCKED`) |
| `REPORT_REMAINING_RECORD` | `DELETE_RECORD` (`ABSENT`) | `VERIFY_RECORD_ABSENT` (`ABSENT`) |
| `REPORT_EXPOSED_PII` (`analytics_platform`) | `ANONYMIZE_RECORD` (`ANONYMIZED`) | `VERIFY_RECORD_ANONYMIZED` (`ANONYMIZED`) |
| `REPORT_EXPOSED_PII` (other systems) | `REDACT_RECORD` (`REDACTED`) | `VERIFY_RECORD_REDACTED` (`REDACTED`) |

- For `INCOMPLETE` cases, all **findings** cite the proving `file_id`, `activity_id`, or `audit_id`, while **remediation** and future **verification** steps leave `evidence_id` as `""`.
- For `COMPLETE` cases, only evidence-backed **verification** steps are emitted.
- If no `account_service` verification exists yet, the engine resolves the primary `account_*` resource using matched records, nearby `system_activity.csv` events around `reported_at`, or the numeric `user_id` fallback.

### Step 6 — Canonical Deterministic Sorting (`code/planner.py`)
`sort_steps()` orders every step deterministically:

1. **Phase**: `FINDING` → `REMEDIATION` → `VERIFICATION`
2. **Operation order within each phase** (matching the official specification table)
3. **`system_id`** ascending
4. **`resource_id`** ascending

Steps are then numbered consecutively starting from `step_no: 1` and serialized as compact valid JSON (`separators=(',', ':')`).

### Step 7 — Writing `output.csv`
`run_all()` processes all 518 cases from `dataset/deletion_requests.csv`, sorts rows by `case_id`, and writes `output.csv` to the repository root.

---

## Prerequisites & Setup

The production audit engine uses **only the Python Standard Library** (`os`, `sys`, `csv`, `json`, `re`, `zlib`, `base64`, `sqlite3`, `datetime`, `collections`, `typing`). No third-party packages, API keys, or cloud services are required to run `code/main.py`.

### 1. Clone the repository

```bash
git clone https://github.com/interviewstreet/hackerrank-orchestrate-october26.git
cd hackerrank-orchestrate-october26
```

*(Replace the URL with your own GitHub fork URL if cloning from your repository.)*

### 2. Verify Python version

```bash
python3 --version
```

Python **3.9+** is recommended (the final run was executed on Python 3.14).

### 3. (Optional) Create a virtual environment

Keep any virtual environment at the repository root (outside `code/`):

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 4. (Optional) Environment variables

No API key is required for the deterministic local engine. If you extend the project with LLM calls, store keys in an uncommitted `.env` file at the repository root and read them via environment variables only. Never commit `.env`.

---

## Step-by-Step: Running the Agent

### 1. Run the full 518-case audit

From the repository root:

**macOS / Linux:**
```bash
python3 code/main.py
```

**Windows (PowerShell):**
```powershell
python code/main.py
```

Expected console flow:
```text
Initializing Identity Resolver...
Parsing and indexing all evidence files...
Loading global system activity stream...
Engine initialized successfully.
Reading requests from dataset/deletion_requests.csv...
Auditing 518 cases...
```

The script writes the final predictions to **`output.csv`** at the repository root in ~4 seconds.

### 2. Verify the generated `output.csv`

Check that `output.csv` has **519 lines** (1 header + 518 data rows):

**macOS / Linux:**
```bash
wc -l output.csv
head -n 5 output.csv
```

**Windows (PowerShell):**
```powershell
(Get-Content output.csv | Measure-Object -Line).Lines
Get-Content output.csv -TotalCount 5
```

Confirm the header is exactly:
```text
case_id,deletion_status,steps_json
```

### 3. Review evaluation and usage reports

- [evaluation/evaluation_report.md](./evaluation/evaluation_report.md) — benchmark accuracy, 3 custom evaluation cases, failure analysis, and improvements.
- [evaluation/usage_report.md](./evaluation/usage_report.md) — model/runtime breakdown, token usage, cost analysis (`$0.00`), and per-stage execution timings.

---

## Dataset & Evidence Breakdown

All participant-facing files reside in `dataset/`:

| File | Description |
|---|---|
| `deletion_requests.csv` | 518 evaluation requests requiring predictions |
| `sample_deletion_requests.csv` | 32 public sample requests |
| `sample_output.csv` | Canonical answers for the 32 sample requests |
| `user_identities.csv` | Current user identity snapshots |
| `user_audit_log.csv` | Historical identity field changes |
| `system_activity.csv` | Global stream of deletion, sync, backup, restore, export, and audit events |
| `deletion_rules.csv` | Required policy treatment per data category |
| `evidence_files.csv` | Manifest mapping `file_id` → path, origin, and `captured_at` |
| `output.csv` | Blank output template |

Evidence files under `dataset/evidence/` (**94 files total**):

| Folder | Count | Format |
|---|---|---|
| `databases/` | 24 | SQLite-compatible `.sql` snapshots (primary & replicas) |
| `documents/` | 4 | PDF business documents |
| `images/` | 11 | Application screenshots & image artifacts |
| `logs/` | 26 | Structured & key-value observability logs |
| `records/` | 29 | JSON bundles & plain-text handover records |

---

## Output Contract & Allowed Operations

Each step object in `steps_json` has this exact schema:

```json
{
  "step_no": 1,
  "phase": "FINDING",
  "system_id": "account_service",
  "resource_id": "account_005",
  "operation": "REPORT_REMAINING_RECORD",
  "state": "PRESENT",
  "evidence_id": "evidence_01"
}
```

| Phase | Allowed Operations (in canonical order) | State |
|---|---|---|
| `FINDING` | `REPORT_REMAINING_RECORD` | `PRESENT` |
| `FINDING` | `REPORT_EXPOSED_PII` | `PRESENT` |
| `FINDING` | `REPORT_ACTIVE_DATA_FLOW` | `ACTIVE` |
| `FINDING` | `REPORT_RESTORE_RISK` | `ACTIVE` |
| `REMEDIATION` | `DISABLE_DATA_FLOW` | `DISABLED` |
| `REMEDIATION` | `BLOCK_RESTORE` | `BLOCKED` |
| `REMEDIATION` | `DELETE_RECORD` | `ABSENT` |
| `REMEDIATION` | `REDACT_RECORD` | `REDACTED` |
| `REMEDIATION` | `ANONYMIZE_RECORD` | `ANONYMIZED` |
| `VERIFICATION` | `VERIFY_RECORD_ABSENT` | `ABSENT` |
| `VERIFICATION` | `VERIFY_RECORD_PRESENT` | `PRESENT` |
| `VERIFICATION` | `VERIFY_RECORD_REDACTED` | `REDACTED` |
| `VERIFICATION` | `VERIFY_RECORD_ANONYMIZED` | `ANONYMIZED` |
| `VERIFICATION` | `VERIFY_DATA_FLOW_DISABLED` | `DISABLED` |
| `VERIFICATION` | `VERIFY_RESTORE_BLOCKED` | `BLOCKED` |

---

## Evaluation Results & Performance

Measured against the 32 ground-truth cases in `dataset/sample_output.csv` (see [evaluation/evaluation_report.md](./evaluation/evaluation_report.md)):

| Metric | Target | Achieved |
|---|---|---|
| **Case-Level Status Accuracy** | ≥ 90% | **100.0% (32/32)** |
| **Field-Level Parameter Accuracy** | ≥ 95% | **99.6%** |
| **Exact Sequence Accuracy** | ≥ 30% | **46.9% (15/32)** |
| **Step-Count Accuracy** | ≥ 50% | **53.1% (17/32)** |
| **Intent Classification Precision** | 100% | **100.0% (32/32)** |

Full 518-case runtime profile (see [evaluation/usage_report.md](./evaluation/usage_report.md)):

- **Total runtime:** ~4.15 seconds end-to-end
- **Peak memory:** ~85 MB RSS
- **Production API calls / cloud spend:** `0` external calls · **`$0.0000 USD`**

---

## Packaging & Submission Checklist

### Build `code.zip` (excluding `dataset/`, caches, and nested archives)

**macOS / Linux:**
```bash
zip -r code.zip README.md code -x "*/__pycache__/*" "*/.venv/*" "*/venv/*" "*/node_modules/*" "*/.git/*" "*/.DS_Store"
```

**Windows (PowerShell):**
```powershell
Get-ChildItem -Path code -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force
Compress-Archive -Path README.md, code, evaluation -DestinationPath code.zip -Force
```

### Pre-submission verification

- [ ] `output.csv` has exact header `case_id,deletion_status,steps_json` and **518** sorted data rows.
- [ ] Every `steps_json` is a valid JSON array with consecutive `step_no` starting at `1`.
- [ ] Findings (and `COMPLETE` verifications) cite valid participant-visible evidence IDs.
- [ ] Proposed remediation and future verification steps for `INCOMPLETE` cases use `evidence_id: ""`.
- [ ] `code.zip` contains `README.md`, runnable `code/`, `evaluation_report.md`, and `usage_report.md` (with **no** `dataset/`, `.venv/`, `__pycache__/`, `.env`, or nested archives).
- [ ] `log.txt` is uploaded as `chat_transcript` with no secrets or real personal data.

---

## Security, Logging & Rules

- Only participant-facing files under `dataset/` are used for predictions.
- No API keys, tokens, credentials, or real personal data are stored or committed.
- All AI coding sessions run from the repository root obey [`AGENTS.md`](./AGENTS.md) and append structured turn entries to `log.txt`.
- Refer to [`problem_statement.md`](./problem_statement.md) for the complete official specification.

---

## Challenge Link

https://www.hackerrank.com/contests/hackerrank-orchestrate-october26/challenges/ghost-data-still-exists
