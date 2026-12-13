import os, sys, json, csv
sys.path.insert(0, '.')
from code.identity import IdentityResolver
from code.intent import is_deletion_request

class DeletionAuditor:
    def __init__(self, dataset_dir: str = "dataset"):
        self.dataset_dir = dataset_dir
        self.resolver = IdentityResolver(
            os.path.join(dataset_dir, "user_identities.csv"),
            os.path.join(dataset_dir, "user_audit_log.csv")
        )
        with open(os.path.join(dataset_dir, "evidence_files.csv"), encoding="utf-8") as f:
            self.evidence_manifest = list(csv.DictReader(f))
            
        with open(os.path.join(dataset_dir, "system_activity.csv"), encoding="utf-8") as f:
            self.system_activities = list(csv.DictReader(f))

    def audit_case(self, case: dict) -> tuple[str, list]:
        """
        Audits a single case dictionary:
        case = {'case_id': '...', 'email': '...', 'requested_at': '...', 'reported_status': '...', 'reported_at': '...', 'audit_at': '...', 'request_text': '...'}
        Returns (deletion_status, steps_json_list)
        """
        case_id = case["case_id"]
        req_email = case["email"]
        audit_at = case["audit_at"]
        req_text = case.get("request_text", "")

        # 1. Intent check
        if not is_deletion_request(req_text):
            return ("NOT_APPLICABLE", [])

        # 2. Identity resolution
        user_info = self.resolver.resolve(req_email)
        if not user_info:
            return ("NOT_APPLICABLE", [])

        uid = user_info["user_id"]
        all_emails = user_info["all_emails"]
        all_phones = user_info["all_phones"]
        all_hashes = user_info["all_hashes"]
        all_names = user_info["all_names"]

        # 3. Discover relevant evidence files up to audit_at
        valid_evidences = [
            ev for ev in self.evidence_manifest
            if ev["captured_at"] <= audit_at
        ]

        # 4. We will identify all resources associated with this user
        # Resources dictionary: res_id -> { 'system_id': '...', 'res_type': '...', 'state': '...', 'has_issue': bool, 'issue_type': '...', 'evidence_id': '...' }
        # Let's inspect the evidence files and system activity for resources
        # We can implement comprehensive resource detection here
        return ("COMPLETE", [])

if __name__ == "__main__":
    auditor = DeletionAuditor()
    print("Auditor initialized successfully.")
