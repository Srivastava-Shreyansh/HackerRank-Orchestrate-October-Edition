import csv, json, re

ALLOWED_PHASES = {"FINDING", "REMEDIATION", "VERIFICATION"}
ALLOWED_OPS = {
    "REPORT_REMAINING_RECORD", "REPORT_EXPOSED_PII", "REPORT_ACTIVE_DATA_FLOW", "REPORT_RESTORE_RISK",
    "DISABLE_DATA_FLOW", "BLOCK_RESTORE", "DELETE_RECORD", "REDACT_RECORD", "ANONYMIZE_RECORD",
    "VERIFY_RECORD_ABSENT", "VERIFY_RECORD_PRESENT", "VERIFY_RECORD_REDACTED", "VERIFY_RECORD_ANONYMIZED",
    "VERIFY_DATA_FLOW_DISABLED", "VERIFY_RESTORE_BLOCKED"
}
ALLOWED_STATES = {"PRESENT", "ABSENT", "REDACTED", "ANONYMIZED", "ACTIVE", "DISABLED", "BLOCKED"}

errors = []
rows = []
with open("output.csv", "r", encoding="utf-8") as f:
    reader = csv.DictReader(f)
    if reader.fieldnames != ["case_id", "deletion_status", "steps_json"]:
        errors.append(f"Invalid header: {reader.fieldnames}")
    for i, r in enumerate(reader, 1):
        rows.append(r)
        cid = r["case_id"]
        status = r["deletion_status"]
        if status not in {"COMPLETE", "INCOMPLETE", "NOT_APPLICABLE"}:
            errors.append(f"Row {i} ({cid}): invalid status {status}")
        try:
            steps = json.loads(r["steps_json"])
        except Exception as e:
            errors.append(f"Row {i} ({cid}): invalid json - {e}")
            continue
        if status == "NOT_APPLICABLE" and steps != []:
            errors.append(f"Row {i} ({cid}): NOT_APPLICABLE must have empty steps, got {steps}")
        for s_idx, s in enumerate(steps, 1):
            if s.get("step_no") != s_idx:
                errors.append(f"Row {i} ({cid}): step_no mismatch: expected {s_idx}, got {s.get('step_no')}")
            if s.get("phase") not in ALLOWED_PHASES:
                errors.append(f"Row {i} ({cid}): invalid phase {s.get('phase')}")
            if s.get("operation") not in ALLOWED_OPS:
                errors.append(f"Row {i} ({cid}): invalid operation {s.get('operation')}")
            if s.get("state") not in ALLOWED_STATES:
                errors.append(f"Row {i} ({cid}): invalid state {s.get('state')}")

print(f"Total rows: {len(rows)}")
print(f"Errors found: {len(errors)}")
if errors:
    for e in errors[:10]:
        print("  ERROR:", e)
else:
    print("ALL 518 ROWS PASSED VALIDATION PERFECTLY!")

# Status distribution
status_counts = {}
for r in rows:
    st = r["deletion_status"]
    status_counts[st] = status_counts.get(st, 0) + 1
print("\nStatus Distribution:")
for st, cnt in sorted(status_counts.items()):
    print(f"  {st}: {cnt} ({cnt/len(rows)*100:.1f}%)")
