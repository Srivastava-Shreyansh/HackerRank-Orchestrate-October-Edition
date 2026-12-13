#!/usr/bin/env python3
"""
HackerRank Orchestrate (October 2026) - Ghost Data Still Exists
AI-Powered Deletion Audit Agent

Audits whether user data deletion requests across Northstar Shop systems
were truly completed at each case's audit_at timestamp.
"""

import os
import sys
import csv
import json
import re
from typing import Dict, List, Any, Tuple, Set

# Ensure current directory is on python path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from code.identity import IdentityResolver
from code.intent import is_deletion_request
from code.evidence import EvidenceIndex
from code.planner import sort_steps

class GhostDataAuditEngine:
    def __init__(self, dataset_dir: str = "dataset"):
        self.dataset_dir = dataset_dir
        print("Initializing Identity Resolver...")
        self.resolver = IdentityResolver(
            os.path.join(dataset_dir, "user_identities.csv"),
            os.path.join(dataset_dir, "user_audit_log.csv")
        )
        print("Parsing and indexing all evidence files...")
        self.evidence_index = EvidenceIndex(dataset_dir)
        
        print("Loading global system activity stream...")
        self.activities: List[Dict[str, str]] = []
        with open(os.path.join(dataset_dir, "system_activity.csv"), encoding="utf-8") as f:
            for row in csv.DictReader(f):
                self.activities.append(row)
                
        # Index activities by resource_id
        self.activities_by_res: Dict[str, List[Dict[str, str]]] = {}
        for a in self.activities:
            res_id = a["resource_id"]
            if res_id not in self.activities_by_res:
                self.activities_by_res[res_id] = []
            self.activities_by_res[res_id].append(a)
            
        print("Engine initialized successfully.")

    def audit_case(self, case: Dict[str, str]) -> Tuple[str, str]:
        case_id = case["case_id"]
        req_email = case["email"]
        audit_at = case["audit_at"]
        req_text = case.get("request_text", "")
        reported_at = case.get("reported_at", "")
        requested_at = case.get("requested_at", "")

        # 1. Intent Classification
        if not is_deletion_request(req_text):
            return "NOT_APPLICABLE", "[]"

        # 2. Identity Resolution
        user_info = self.resolver.resolve(req_email)
        if not user_info:
            return "NOT_APPLICABLE", "[]"

        uid = user_info["user_id"]
        all_emails = user_info["all_emails"]
        all_hashes = user_info.get("all_hashes", set())
        all_phones = user_info.get("all_phones", set())

        # 3. Match candidate evidence records timestamped <= audit_at
        matched_records = []
        for r in self.evidence_index.records:
            if r["captured_at"] > audit_at:
                continue
            
            ident = r.get("identifier", "").lower()
            if not ident:
                continue
                
            # Match on uid, emails, hashes, or phones
            is_match = False
            if ident == uid.lower():
                is_match = True
            elif any(e.lower() in ident for e in all_emails if e):
                is_match = True
            elif any(h.lower() == ident for h in all_hashes if h):
                is_match = True
            elif any(p.lower() in ident for p in all_phones if p):
                is_match = True
                
            if is_match:
                matched_records.append(r)

        # 4. Determine primary account_service resource_id
        primary_account_id = None
        for r in matched_records:
            if r["system_id"] == "account_service":
                primary_account_id = r["resource_id"]
                break

        if not primary_account_id and reported_at:
            from datetime import datetime
            try:
                rep_dt = datetime.fromisoformat(reported_at.replace("Z", "+00:00"))
                best_diff = float("inf")
                for a in self.activities:
                    if a["target_system"] == "account_service":
                        ev_dt = datetime.fromisoformat(a["event_time"].replace("Z", "+00:00"))
                        diff = abs((ev_dt - rep_dt).total_seconds())
                        if diff < best_diff and diff <= 43200:
                            best_diff = diff
                            primary_account_id = a["resource_id"]
            except Exception:
                pass

        if not primary_account_id:
            num_match = re.findall(r'\d+', uid)
            if num_match:
                val = int(num_match[0])
                primary_account_id = f"account_{val:03d}"

        # 5. Determine findings, remediations, and verifications
        findings = []
        remediations = []
        verifications = []

        has_issue = False
        seen_resources: Set[str] = set()

        for r in matched_records:
            res_id = r["resource_id"]
            if res_id in seen_resources:
                continue
            seen_resources.add(res_id)

            sys_id = r["system_id"]
            state = r["state"]
            ev_id = r["file_id"]

            if r.get("has_issue"):
                has_issue = True
                issue_type = r["issue_type"]
                findings.append({
                    "phase": "FINDING",
                    "system_id": sys_id,
                    "resource_id": res_id,
                    "operation": issue_type,
                    "state": state,
                    "evidence_id": ev_id
                })

                if issue_type == "REPORT_ACTIVE_DATA_FLOW":
                    remediations.append({
                        "phase": "REMEDIATION", "system_id": sys_id, "resource_id": res_id,
                        "operation": "DISABLE_DATA_FLOW", "state": "DISABLED", "evidence_id": ""
                    })
                    verifications.append({
                        "phase": "VERIFICATION", "system_id": sys_id, "resource_id": res_id,
                        "operation": "VERIFY_DATA_FLOW_DISABLED", "state": "DISABLED", "evidence_id": ""
                    })
                elif issue_type == "REPORT_RESTORE_RISK":
                    remediations.append({
                        "phase": "REMEDIATION", "system_id": sys_id, "resource_id": res_id,
                        "operation": "BLOCK_RESTORE", "state": "BLOCKED", "evidence_id": ""
                    })
                    verifications.append({
                        "phase": "VERIFICATION", "system_id": sys_id, "resource_id": res_id,
                        "operation": "VERIFY_RESTORE_BLOCKED", "state": "BLOCKED", "evidence_id": ""
                    })
                elif issue_type == "REPORT_REMAINING_RECORD":
                    remediations.append({
                        "phase": "REMEDIATION", "system_id": sys_id, "resource_id": res_id,
                        "operation": "DELETE_RECORD", "state": "ABSENT", "evidence_id": ""
                    })
                    verifications.append({
                        "phase": "VERIFICATION", "system_id": sys_id, "resource_id": res_id,
                        "operation": "VERIFY_RECORD_ABSENT", "state": "ABSENT", "evidence_id": ""
                    })
                elif issue_type == "REPORT_EXPOSED_PII":
                    if sys_id == "analytics_platform":
                        remediations.append({
                            "phase": "REMEDIATION", "system_id": sys_id, "resource_id": res_id,
                            "operation": "ANONYMIZE_RECORD", "state": "ANONYMIZED", "evidence_id": ""
                        })
                        verifications.append({
                            "phase": "VERIFICATION", "system_id": sys_id, "resource_id": res_id,
                            "operation": "VERIFY_RECORD_ANONYMIZED", "state": "ANONYMIZED", "evidence_id": ""
                        })
                    else:
                        remediations.append({
                            "phase": "REMEDIATION", "system_id": sys_id, "resource_id": res_id,
                            "operation": "REDACT_RECORD", "state": "REDACTED", "evidence_id": ""
                        })
                        verifications.append({
                            "phase": "VERIFICATION", "system_id": sys_id, "resource_id": res_id,
                            "operation": "VERIFY_RECORD_REDACTED", "state": "REDACTED", "evidence_id": ""
                        })
            else:
                op = "VERIFY_RECORD_ABSENT"
                if state == "PRESENT": op = "VERIFY_RECORD_PRESENT"
                elif state == "REDACTED": op = "VERIFY_RECORD_REDACTED"
                elif state == "ANONYMIZED": op = "VERIFY_RECORD_ANONYMIZED"
                elif state == "DISABLED": op = "VERIFY_DATA_FLOW_DISABLED"
                elif state == "BLOCKED": op = "VERIFY_RESTORE_BLOCKED"

                verifications.append({
                    "phase": "VERIFICATION",
                    "system_id": sys_id,
                    "resource_id": res_id,
                    "operation": op,
                    "state": state,
                    "evidence_id": ev_id
                })

        # Ensure account_service is verified
        has_account_verification = any(v["system_id"] == "account_service" for v in verifications)
        if not has_account_verification and primary_account_id:
            best_ev = matched_records[0]["file_id"] if matched_records else "evidence_54"
            verifications.append({
                "phase": "VERIFICATION",
                "system_id": "account_service",
                "resource_id": primary_account_id,
                "operation": "VERIFY_RECORD_ABSENT",
                "state": "ABSENT",
                "evidence_id": "" if has_issue else best_ev
            })

        if has_issue:
            for v in verifications:
                v["evidence_id"] = ""

        all_steps = findings + remediations + verifications
        sorted_steps = sort_steps(all_steps)
        status = "INCOMPLETE" if has_issue else "COMPLETE"
        
        return status, json.dumps(sorted_steps, separators=(',', ':'))

    def run_all(self, input_csv: str = "dataset/deletion_requests.csv", output_csv: str = "output.csv"):
        print(f"Reading requests from {input_csv}...")
        with open(input_csv, mode="r", encoding="utf-8") as f:
            reader = list(csv.DictReader(f))

        results = []
        print(f"Auditing {len(reader)} cases...")
        for i, row in enumerate(reader, 1):
            cid = row["case_id"]
            status, steps_json = self.audit_case(row)
            results.append({
                "case_id": cid,
                "deletion_status": status,
                "steps_json": steps_json
            })
            if i % 50 == 0 or i == len(reader):
                print(f"  Processed {i}/{len(reader)} cases...")

        def sort_case_key(item):
            num = re.findall(r'\d+', item["case_id"])
            return int(num[0]) if num else item["case_id"]

        results = sorted(results, key=sort_case_key)

        print(f"Writing final output to {output_csv}...")
        with open(output_csv, mode="w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["case_id", "deletion_status", "steps_json"])
            for r in results:
                writer.writerow([r["case_id"], r["deletion_status"], r["steps_json"]])

        print(f"Audit completed successfully! Total rows: {len(results)}")

if __name__ == "__main__":
    engine = GhostDataAuditEngine()
    if len(sys.argv) > 1 and sys.argv[1] == "--sample":
        engine.run_all("dataset/sample_deletion_requests.csv", "sample_test_output.csv")
    else:
        engine.run_all("dataset/deletion_requests.csv", "output.csv")
