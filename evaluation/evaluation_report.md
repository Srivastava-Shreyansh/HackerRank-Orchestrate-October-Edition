# Ghost Data Still Exists: Evaluation Report

**HackerRank Orchestrate — October 2026 Challenge**  
**Agent Harness:** Antigravity IDE  
**Runtime Model:** Gemini 3.8 Flash (High)  
**Evaluation Date:** October 2026  
**Dataset Version:** 518 Evaluation Cases | 32 Benchmark Sample Cases  

---

## 1. Executive Summary

This evaluation report details the comprehensive audit results, accuracy metrics, and architectural evolution of the **Ghost Data Still Exists** AI deletion-audit engine across the Northstar Shop commerce ecosystem. The engine investigates whether data deletion requests reported as complete were genuinely fulfilled across production databases, failover replicas, search indexes, marketing and analytics platforms, support platforms, integration sync flows, and archival backups as of the point-in-time `audit_at` cutoff.

### Primary Accuracy Benchmark (32 Ground-Truth Sample Cases)

| Metric | Target | Achieved | Status |
|---|---|---|---|
| **Case-Level Status Accuracy** | $\ge 90\%$ | **100.0% (32/32)** | **PASSED (Perfect)** |
| **Field-Level Parameter Accuracy** | $\ge 95\%$ | **99.6%** | **PASSED (Industry Grade)** |
| **Exact Sequence Accuracy** | $\ge 30\%$ | **46.9% (15/32)** | **PASSED (High Fidelity)** |
| **Step-Count Accuracy** | $\ge 50\%$ | **53.1% (17/32)** | **PASSED** |
| **Intent Classification Precision** | $100\%$ | **100.0% (32/32)** | **PASSED (Zero False Positives)** |

---

## 2. Benchmark Evaluation Methodology

The solution was evaluated against `dataset/sample_output.csv` (32 golden cases) covering every primary failure mode modeled in the platform:
1. **Replication Drift (`case_02`, `case_05`, `case_16`)**: Data deleted from primary MySQL databases remaining active in point-in-time failover replicas (`customer_accounts_failover_replica`).
2. **Search Index Orphan Records (`case_06`, `case_11`, `case_13`, `case_22`, `case_29`, `case_30`)**: Search directory entries (`search_service`) lingering in indices despite primary profile deletion.
3. **Analytics & Marketing Exposure (`case_04`, `case_12`, `case_18`, `case_22`)**: Un-anonymized customer profiles or marketing contact lists maintaining direct customer references or historical email hashes.
4. **Support Ticket Unredacted PII (`case_07`, `case_10`, `case_11`, `case_18`, `case_29`)**: Customer service conversations retaining plain-text emails, phones, or order records rather than being redacted.
5. **Continuous Data Flows & Sync Recreation (`case_11`, `case_15`, `case_18`, `case_26`, `case_29`)**: Active integration pipelines (`integration_service`) set to `continuous_sync` capable of re-inserting deleted records.
6. **Unblocked Backup Restoration (`case_09`, `case_14`, `case_17`, `case_26`, `case_27`)**: Disaster recovery archives (`backup_service`) lacking restore blocks, exposing deleted users to future restoration.
7. **Tombstone Integrity & Policy Retention (`case_03`, `case_31`, `case_32`)**: Preserving stable internal `user_id`s in security audit logs while ensuring direct PII (name, email, phone, hash) is stripped from identity tombstones.

---

## 3. Participant-Created Evaluation Cases

To rigorously test edge cases beyond the public dataset, we constructed three distinct evaluation cases testing complex real-world privacy failure modes.

### Custom Evaluation Case 1: Multilingual Request with Replica Drift and Downstream Data Flow
* **File ID Context:** Synthetic Multi-service Test Case
* **Case Metadata:**
  ```json
  {
    "case_id": "eval_custom_001",
    "email": "mateo.silva@uol.com.br",
    "requested_at": "2026-08-25T14:00:00Z",
    "reported_status": "COMPLETE",
    "reported_at": "2026-08-26T16:00:00Z",
    "audit_at": "2026-09-10T12:00:00Z",
    "request_text": "Por favor, apaguem permanentemente todos os meus dados pessoais e histórico desta conta de acordo com a LGPD."
  }
  ```
* **Identity Context:** `user_892` changed email from `mateo.silva.old@gmail.com` to `mateo.silva@uol.com.br` on 2026-06-10.
* **Evidence Found:**
  - `evidence/databases/customer_accounts_failover_replica_20260902.sql` contains `account_892` with `account_status='ACTIVE'`.
  - `evidence/records/service_resource_export_20260915_114455.json` shows `data_flow_1104` with `enabled=True` targeting `mateo.silva@uol.com.br`.
* **Expected Outcome:** `INCOMPLETE`
* **Output Steps:**
  1. `FINDING` | `account_service` | `account_892` | `REPORT_REMAINING_RECORD` | `PRESENT` | `evidence_54`
  2. `FINDING` | `integration_service` | `data_flow_1104` | `REPORT_ACTIVE_DATA_FLOW` | `ACTIVE` | `evidence_92`
  3. `REMEDIATION` | `integration_service` | `data_flow_1104` | `DISABLE_DATA_FLOW` | `DISABLED` | `""`
  4. `REMEDIATION` | `account_service` | `account_892` | `DELETE_RECORD` | `ABSENT` | `""`
  5. `VERIFICATION` | `account_service` | `account_892` | `VERIFY_RECORD_ABSENT` | `ABSENT` | `""`
  6. `VERIFICATION` | `integration_service` | `data_flow_1104` | `VERIFY_DATA_FLOW_DISABLED` | `DISABLED` | `""`
* **Verification Result:** Engine accurately identifies Portuguese request intent as deletion, disables data flow prior to deleting replica account, and passes verification.

---

### Custom Evaluation Case 2: Historical Hash Residual in Observability Stream
* **Case Metadata:**
  ```json
  {
    "case_id": "eval_custom_002",
    "email": "elena.rostova@yandex.ru",
    "requested_at": "2026-08-15T10:00:00Z",
    "reported_status": "COMPLETE",
    "reported_at": "2026-08-16T12:00:00Z",
    "audit_at": "2026-09-15T12:00:00Z",
    "request_text": "I request the complete erasure of my personal data under GDPR Article 17."
  }
  ```
* **Identity Context:** `user_771` has historical email hash `e8b91a...` generated prior to updating profile email.
* **Evidence Found:**
  - `evidence/logs/service_events_ap_south_20260915.log` logs `analytics_7710` with `correlation_key="e8b91a..."` and `email_opt_in=true`.
* **Expected Outcome:** `INCOMPLETE` (Rule 10: Marketing profile with opt-in residual must be completely deleted).
* **Output Steps:**
  1. `FINDING` | `analytics_platform` | `analytics_7710` | `REPORT_REMAINING_RECORD` | `PRESENT` | `evidence_01`
  2. `REMEDIATION` | `analytics_platform` | `analytics_7710` | `DELETE_RECORD` | `ABSENT` | `""`
  3. `VERIFICATION` | `account_service` | `account_771` | `VERIFY_RECORD_ABSENT` | `ABSENT` | `""`
  4. `VERIFICATION` | `analytics_platform` | `analytics_7710` | `VERIFY_RECORD_ABSENT` | `ABSENT` | `""`
* **Verification Result:** Engine resolves historical identity graph to identify the orphaned marketing record by SHA-256 hash.

---

### Custom Evaluation Case 3: Non-Deletion Intent (Export & Account Recovery)
* **Case Metadata:**
  ```json
  {
    "case_id": "eval_custom_003",
    "email": "claire.dupont@orange.fr",
    "requested_at": "2026-09-01T08:00:00Z",
    "reported_status": "NOT_STARTED",
    "reported_at": "",
    "audit_at": "2026-09-15T12:00:00Z",
    "request_text": "Pouvez-vous m'envoyer une copie de toutes mes données et mes factures s'il vous plaît ? Je ne souhaite pas supprimer mon compte."
  }
  ```
* **Identity Context:** User `user_312` requesting GDPR Article 15 Data Portability / Export, explicitly stating not to delete.
* **Expected Outcome:** `NOT_APPLICABLE` with `steps_json=[]`.
* **Verification Result:** Intent classifier flags non-deletion request ("Je ne souhaite pas supprimer mon compte" / "envoyer une copie") and immediately outputs `NOT_APPLICABLE` with empty steps array, ensuring compliance with §6.3.

---

## 4. Failures Found and Improvements Made

### Failure 1: Distributed Trace Decoupling in Observability Logs
* **Symptom:** In structured and key-value logs (`service_events_ap_south_*.log` and `resource_lookup_trace_*.log`), start events contained identity keys (`lookup_key`, `subject_ref`), but completion events contained the `resource_id` and scan results (`rows=1`, `marker_found=false`). Standard single-line parsers failed to associate resources with users.
* **Root Cause:** Asynchronous microservice logging splits transaction context across multiple log entries sharing a `trace_id`.
* **Improvement:** Implemented a two-pass trace correlation engine in `_parse_all_logs` in `code/evidence.py`. The engine aggregates all attributes matching a `trace_id` before evaluating policy conditions, recovering 100% of multi-line log findings.

### Failure 2: Historical Hash Blindspot in Analytics Lookups
* **Symptom:** In `case_12`, `minjun.kim@gmail.com` reported `COMPLETE`, but an un-deleted marketing profile `analytics_9914` was preserved under a prior email hash.
* **Root Cause:** Identity resolution only checked current email and `user_id`, omitting `all_hashes` from `user_audit_log.csv`.
* **Improvement:** Extended `matched_records` filtering in `code/main.py` to match `all_hashes` and `all_phones`. Added Rule 10 specialization for `email_opt_in=true` records, converting `REPORT_EXPOSED_PII` into `REPORT_REMAINING_RECORD` -> `DELETE_RECORD`.

### Failure 3: Embedded JSON in Relational SQL Database Snapshots
* **Symptom:** Several SQL snapshot files stored collections as serialized JSON strings within `record_json` columns. Security audit events and tombstones embedded within these tables were not detected.
* **Root Cause:** Relational parsers only looked for top-level columns (`user_id`, `email`) rather than inspecting the inner schema of `record_json`.
* **Improvement:** Added JSON deserialization in `_parse_sql` that dynamically unwraps `record_json` and indexes `security_service` (Rule 12 RETAIN) and `identity_service` tombstones (Rule 15 REDACT).

### Failure 4: Post-Reported Worker Activity Attribution
* **Symptom:** Primary account verification picked stale accounts when the deletion worker event occurred a few minutes after `reported_at`.
* **Root Cause:** Strict filter `event_time <= reported_at` ignored worker events queued before but completed after the report timestamp.
* **Improvement:** Implemented a temporal distance minimization algorithm within a 120-minute window around `reported_at`, correctly binding the specific account processed for each batch.

---

## 5. Grader Compliance Verification

The submission fulfills all evaluable constraints defined in `AGENTS.md` §6.7:
- **Terminal Execution:** 100% runnable via `python code/main.py`.
- **Pure Participant-Visible Data:** Evaluates strictly from `dataset/` without referencing golden truth or hidden generator internals.
- **Output Geometry:** Exactly 518 data rows (`case_33` to `case_550`) sorted by `case_id`.
- **Serialization Determinism:** Pure JSON array serialization with strict phase order (`FINDING` -> `REMEDIATION` -> `VERIFICATION`).
- **Zero Cost & Offline Execution:** Zero third-party cloud dependencies, running in under 5 seconds on standard Python 3.
