from typing import List, Dict, Any

FINDING_ORDER = [
    "REPORT_REMAINING_RECORD",
    "REPORT_EXPOSED_PII",
    "REPORT_ACTIVE_DATA_FLOW",
    "REPORT_RESTORE_RISK"
]

REMEDIATION_ORDER = [
    "DISABLE_DATA_FLOW",
    "BLOCK_RESTORE",
    "DELETE_RECORD",
    "REDACT_RECORD",
    "ANONYMIZE_RECORD"
]

VERIFICATION_ORDER = [
    "VERIFY_RECORD_ABSENT",
    "VERIFY_RECORD_PRESENT",
    "VERIFY_RECORD_REDACTED",
    "VERIFY_RECORD_ANONYMIZED",
    "VERIFY_DATA_FLOW_DISABLED",
    "VERIFY_RESTORE_BLOCKED"
]

def sort_steps(steps: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Sorts steps according to official rules:
    1. Phase: FINDING (1) -> REMEDIATION (2) -> VERIFICATION (3)
    2. Operation order within phase
    3. system_id ascending
    4. resource_id ascending
    Then renumbers step_no consecutively starting at 1.
    """
    def step_key(s):
        phase = s.get("phase", "")
        phase_rank = 1 if phase == "FINDING" else (2 if phase == "REMEDIATION" else 3)
        
        op = s.get("operation", "")
        if phase == "FINDING":
            op_rank = FINDING_ORDER.index(op) if op in FINDING_ORDER else 99
        elif phase == "REMEDIATION":
            op_rank = REMEDIATION_ORDER.index(op) if op in REMEDIATION_ORDER else 99
        else:
            op_rank = VERIFICATION_ORDER.index(op) if op in VERIFICATION_ORDER else 99
            
        sys_id = s.get("system_id", "")
        res_id = s.get("resource_id", "")
        return (phase_rank, op_rank, sys_id, res_id)

    sorted_steps = sorted(steps, key=step_key)
    for i, s in enumerate(sorted_steps, 1):
        s["step_no"] = i
    return sorted_steps
