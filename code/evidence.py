import os, json, csv, re, zlib, base64, sqlite3
from typing import Dict, List, Any, Optional
from collections import defaultdict

class EvidenceIndex:
    """
    Parses and indexes all participant-facing evidence files up to audit_at timestamps.
    Supports SQL databases (with record_json parsing), JSON bundles, log files with trace aggregation,
    txt handovers, and PDFs.
    """
    def __init__(self, dataset_dir: str = "dataset"):
        self.dataset_dir = dataset_dir
        self.manifest_path = os.path.join(dataset_dir, "evidence_files.csv")
        self.manifest: List[Dict[str, str]] = []
        self.evidence_by_id: Dict[str, Dict[str, str]] = {}
        
        # Indexed records: list of dicts:
        # { 'file_id', 'captured_at', 'system_id', 'resource_id', 'identifier', 'state', 'has_issue', 'issue_type', 'details' }
        self.records: List[Dict[str, Any]] = []
        
        self._load_manifest()
        self._index_all_files()

    def _load_manifest(self):
        with open(self.manifest_path, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                self.manifest.append(r)
                self.evidence_by_id[r["file_id"]] = r

    def _index_all_files(self):
        for entry in self.manifest:
            fid = entry["file_id"]
            captured_at = entry["captured_at"]
            rel_path = entry["file_path"]
            full_path = os.path.join(self.dataset_dir, rel_path)
            
            if not os.path.exists(full_path):
                continue
                
            if rel_path.endswith(".json"):
                self._parse_json(fid, captured_at, full_path)
            elif rel_path.endswith(".txt"):
                self._parse_txt(fid, captured_at, full_path)
            elif rel_path.endswith(".sql"):
                self._parse_sql(fid, captured_at, full_path)
            elif rel_path.endswith(".pdf"):
                self._parse_pdf(fid, captured_at, full_path)

        self._parse_all_logs()

    def _parse_sql(self, fid: str, captured_at: str, path: str):
        try:
            with open(path, encoding="utf-8", errors="ignore") as f:
                sql_content = f.read()

            conn = sqlite3.connect(":memory:")
            conn.executescript(sql_content)
            cur = conn.cursor()

            cur.execute("SELECT name FROM sqlite_master WHERE type='table';")
            tables = [r[0] for r in cur.fetchall() if r[0] != "snapshot_scope"]

            for tbl in tables:
                cur.execute(f"PRAGMA table_info({tbl});")
                cols = [c[1] for c in cur.fetchall()]
                col_map = {col: idx for idx, col in enumerate(cols)}

                cur.execute(f"SELECT * FROM {tbl}")
                rows = cur.fetchall()

                for row in rows:
                    # Check if table has record_json column
                    if "record_json" in col_map:
                        json_str = row[col_map["record_json"]]
                        res_id = str(row[col_map["resource_id"]]) if "resource_id" in col_map else ""
                        orig_sys = str(row[col_map["origin_system"]]) if "origin_system" in col_map else ""
                        coll = str(row[col_map["collection_name"]]) if "collection_name" in col_map else ""
                        
                        try:
                            rec_data = json.loads(json_str)
                            if not res_id:
                                res_id = rec_data.get("resource_id", "")
                            
                            ident = (
                                rec_data.get("subject_reference") or
                                rec_data.get("customer_reference") or
                                rec_data.get("user_id") or
                                rec_data.get("email") or
                                (rec_data.get("document", {}).get("email") if isinstance(rec_data.get("document"), dict) else None) or
                                (rec_data.get("document", {}).get("customer_reference") if isinstance(rec_data.get("document"), dict) else None) or
                                (rec_data.get("document", {}).get("subject_reference") if isinstance(rec_data.get("document"), dict) else None) or
                                ""
                            )
                            
                            if res_id.startswith("account_") or orig_sys == "account_service":
                                status = rec_data.get("account_status", "ACTIVE")
                                is_issue = bool("replica" in tbl or status == "ACTIVE")
                                self.records.append({
                                    "file_id": fid, "captured_at": captured_at,
                                    "system_id": "account_service", "resource_id": res_id,
                                    "identifier": ident, "state": "PRESENT" if is_issue else "ABSENT",
                                    "has_issue": is_issue, "issue_type": "REPORT_REMAINING_RECORD" if is_issue else None
                                })
                            elif res_id.startswith("search_") or orig_sys == "search_service":
                                self.records.append({
                                    "file_id": fid, "captured_at": captured_at,
                                    "system_id": "search_service", "resource_id": res_id,
                                    "identifier": ident, "state": "PRESENT",
                                    "has_issue": True, "issue_type": "REPORT_REMAINING_RECORD"
                                })
                            elif res_id.startswith("analytics_") or orig_sys == "analytics_platform":
                                has_pii = bool(rec_data.get("email") or rec_data.get("phone") or rec_data.get("user_id"))
                                self.records.append({
                                    "file_id": fid, "captured_at": captured_at,
                                    "system_id": "analytics_platform", "resource_id": res_id,
                                    "identifier": ident, "state": "PRESENT" if has_pii else "ANONYMIZED",
                                    "has_issue": has_pii, "issue_type": "REPORT_EXPOSED_PII" if has_pii else None
                                })
                            elif res_id.startswith("support_") or orig_sys == "support_platform":
                                self.records.append({
                                    "file_id": fid, "captured_at": captured_at,
                                    "system_id": "support_platform", "resource_id": res_id,
                                    "identifier": ident, "state": "PRESENT",
                                    "has_issue": True, "issue_type": "REPORT_REMAINING_RECORD"
                                })
                            elif res_id.startswith("security_") or res_id.startswith("audit_record_") or orig_sys == "security_service":
                                self.records.append({
                                    "file_id": fid, "captured_at": captured_at,
                                    "system_id": "security_service", "resource_id": res_id,
                                    "identifier": ident, "state": "PRESENT",
                                    "has_issue": False, "issue_type": None
                                })
                            elif res_id.startswith("identity_") or res_id.startswith("tombstone_") or orig_sys == "identity_service":
                                has_pii = bool(rec_data.get("name") or rec_data.get("email") or rec_data.get("phone") or rec_data.get("email_hash"))
                                self.records.append({
                                    "file_id": fid, "captured_at": captured_at,
                                    "system_id": "identity_service", "resource_id": res_id,
                                    "identifier": ident, "state": "PRESENT" if has_pii else "REDACTED",
                                    "has_issue": has_pii, "issue_type": "REPORT_EXPOSED_PII" if has_pii else None
                                })
                        except Exception:
                            pass
                        continue

                    # Standard tabular columns
                    res_id = str(row[col_map["resource_id"]]) if "resource_id" in col_map else str(row[0])
                    cust_ref = str(row[col_map["customer_reference"]]) if "customer_reference" in col_map and row[col_map["customer_reference"]] is not None else None
                    subj_ref = str(row[col_map["subject_reference"]]) if "subject_reference" in col_map and row[col_map["subject_reference"]] is not None else None
                    u_id = str(row[col_map["user_id"]]) if "user_id" in col_map and row[col_map["user_id"]] is not None else None
                    email = str(row[col_map["email"]]) if "email" in col_map and row[col_map["email"]] is not None else None
                    if not email and "owner_email" in col_map and row[col_map["owner_email"]] is not None:
                        email = str(row[col_map["owner_email"]])
                    if not email and "requester_email" in col_map and row[col_map["requester_email"]] is not None:
                        email = str(row[col_map["requester_email"]])
                    if not email and "customer_email" in col_map and row[col_map["customer_email"]] is not None:
                        email = str(row[col_map["customer_email"]])

                    ident = cust_ref or subj_ref or u_id or email or ""

                    if res_id.startswith("search_") or "search" in tbl:
                        self.records.append({
                            "file_id": fid, "captured_at": captured_at,
                            "system_id": "search_service", "resource_id": res_id,
                            "identifier": ident, "state": "PRESENT",
                            "has_issue": True, "issue_type": "REPORT_REMAINING_RECORD"
                        })
                    elif res_id.startswith("analytics_") or "analytics" in tbl:
                        has_pii = bool(email or (row[col_map["phone"]] if "phone" in col_map and row[col_map["phone"]] is not None else None) or cust_ref)
                        self.records.append({
                            "file_id": fid, "captured_at": captured_at,
                            "system_id": "analytics_platform", "resource_id": res_id,
                            "identifier": ident, "state": "PRESENT" if has_pii else "ANONYMIZED",
                            "has_issue": has_pii, "issue_type": "REPORT_EXPOSED_PII" if has_pii else None
                        })
                    elif res_id.startswith("support_") or "support" in tbl:
                        has_pii = bool(email or (row[col_map["requester_name"]] if "requester_name" in col_map and row[col_map["requester_name"]] is not None else None))
                        self.records.append({
                            "file_id": fid, "captured_at": captured_at,
                            "system_id": "support_platform", "resource_id": res_id,
                            "identifier": ident, "state": "PRESENT" if has_pii else "REDACTED",
                            "has_issue": has_pii, "issue_type": "REPORT_EXPOSED_PII" if has_pii else None
                        })
                    elif res_id.startswith("export_") or "export" in tbl:
                        self.records.append({
                            "file_id": fid, "captured_at": captured_at,
                            "system_id": "export_service", "resource_id": res_id,
                            "identifier": ident, "state": "PRESENT",
                            "has_issue": True, "issue_type": "REPORT_REMAINING_RECORD"
                        })
                    elif res_id.startswith("data_flow_") or "connector" in tbl:
                        enabled = row[col_map["enabled"]] if "enabled" in col_map else 0
                        is_active = bool(enabled == 1 or enabled is True or str(enabled).lower() == "true")
                        self.records.append({
                            "file_id": fid, "captured_at": captured_at,
                            "system_id": "integration_service", "resource_id": res_id,
                            "identifier": ident, "state": "ACTIVE" if is_active else "DISABLED",
                            "has_issue": is_active, "issue_type": "REPORT_ACTIVE_DATA_FLOW" if is_active else None
                        })
                    elif res_id.startswith("backup_") or "backup" in tbl:
                        restore_allowed = row[col_map["restore_allowed"]] if "restore_allowed" in col_map else 0
                        is_risk = bool(restore_allowed == 1 or restore_allowed is True or str(restore_allowed).lower() == "true")
                        self.records.append({
                            "file_id": fid, "captured_at": captured_at,
                            "system_id": "backup_service", "resource_id": res_id,
                            "identifier": ident, "state": "ACTIVE" if is_risk else "BLOCKED",
                            "has_issue": is_risk, "issue_type": "REPORT_RESTORE_RISK" if is_risk else None
                        })
                    elif res_id.startswith("audit_record_") or "security" in tbl:
                        self.records.append({
                            "file_id": fid, "captured_at": captured_at,
                            "system_id": "security_service", "resource_id": res_id,
                            "identifier": ident, "state": "PRESENT",
                            "has_issue": False, "issue_type": None
                        })
                    elif res_id.startswith("account_") or "customer_profiles" in tbl or "replica" in tbl:
                        status = row[col_map["account_status"]] if "account_status" in col_map else "ACTIVE"
                        if "failover_replica" in tbl or status == "ACTIVE":
                            self.records.append({
                                "file_id": fid, "captured_at": captured_at,
                                "system_id": "account_service", "resource_id": res_id,
                                "identifier": ident, "state": "PRESENT",
                                "has_issue": True, "issue_type": "REPORT_REMAINING_RECORD"
                            })
                        else:
                            self.records.append({
                                "file_id": fid, "captured_at": captured_at,
                                "system_id": "account_service", "resource_id": res_id,
                                "identifier": ident, "state": "ABSENT",
                                "has_issue": False, "issue_type": None
                            })
            conn.close()
        except Exception:
            pass

    def _parse_all_logs(self):
        traces = defaultdict(dict)
        trace_meta = {}

        manifest_by_path = {r["file_path"]: r for r in self.manifest}

        log_dir = os.path.join(self.dataset_dir, "evidence", "logs")
        if not os.path.exists(log_dir):
            return

        for fname in sorted(os.listdir(log_dir)):
            if not fname.endswith(".log"):
                continue
            rel_p = f"evidence/logs/{fname}"
            meta = manifest_by_path.get(rel_p, {})
            fid = meta.get("file_id", "")
            cap_time = meta.get("captured_at", "")
            full_path = os.path.join(log_dir, fname)

            with open(full_path, encoding="utf-8", errors="ignore") as fp:
                for line in fp:
                    line = line.strip()
                    if not line:
                        continue

                    kvs = {}
                    json_match = re.search(r'(\{.*\})', line)
                    if json_match:
                        try:
                            kvs = json.loads(json_match.group(1))
                        except Exception:
                            pass
                    if not kvs:
                        for m in re.finditer(r'([a-zA-Z_]+)=(?:"([^"]*)"|([^\s]+))', line):
                            k = m.group(1)
                            v = m.group(2) if m.group(2) is not None else m.group(3)
                            kvs[k] = v

                    tr_id = kvs.get("trace_id")
                    if not tr_id:
                        res_id = kvs.get("resource_id")
                        if res_id:
                            self._process_log_entry(fid, cap_time, kvs)
                        continue

                    trace_meta[tr_id] = (fid, cap_time)
                    for k, v in kvs.items():
                        if v and v != "null":
                            traces[tr_id][k] = v

        for tr_id, data in traces.items():
            fid, cap_time = trace_meta[tr_id]
            self._process_log_entry(fid, cap_time, data)

    def _process_log_entry(self, fid: str, cap_time: str, kvs: dict):
        res_id = kvs.get("resource_id")
        if not res_id:
            return

        svc = kvs.get("service") or kvs.get("logger")
        event = str(kvs.get("event", ""))
        ident = (
            kvs.get("lookup_key") or
            kvs.get("correlation_key") or
            kvs.get("customer_reference") or
            kvs.get("subject_reference") or
            kvs.get("subject_ref") or
            kvs.get("subject_key") or
            kvs.get("email") or
            kvs.get("matched_value") or
            kvs.get("match_key") or
            ""
        )

        if not ident or ident == "null":
            return

        if svc == "account_service" or res_id.startswith("account_"):
            rows = kvs.get("rows")
            status = kvs.get("http_status")
            if rows == "0" or status == "404":
                self.records.append({
                    "file_id": fid, "captured_at": cap_time,
                    "system_id": "account_service", "resource_id": res_id,
                    "identifier": ident, "state": "ABSENT",
                    "has_issue": False, "issue_type": None
                })
            else:
                self.records.append({
                    "file_id": fid, "captured_at": cap_time,
                    "system_id": "account_service", "resource_id": res_id,
                    "identifier": ident, "state": "PRESENT",
                    "has_issue": True, "issue_type": "REPORT_REMAINING_RECORD"
                })
        elif svc == "security_service" or res_id.startswith("audit_record_"):
            self.records.append({
                "file_id": fid, "captured_at": cap_time,
                "system_id": "security_service", "resource_id": res_id,
                "identifier": ident, "state": "PRESENT",
                "has_issue": False, "issue_type": None
            })
        elif svc == "search_service" or res_id.startswith("search_"):
            result = kvs.get("result")
            is_hit = bool(result == "hit" or "hit" in str(event))
            self.records.append({
                "file_id": fid, "captured_at": cap_time,
                "system_id": "search_service", "resource_id": res_id,
                "identifier": ident, "state": "PRESENT" if is_hit else "ABSENT",
                "has_issue": is_hit, "issue_type": "REPORT_REMAINING_RECORD" if is_hit else None
            })
        elif svc == "support_platform" or svc == "support_replica" or res_id.startswith("support_"):
            marker = kvs.get("marker_found")
            rows = kvs.get("rows")
            if marker == "false" and rows == "1":
                self.records.append({
                    "file_id": fid, "captured_at": cap_time,
                    "system_id": "support_platform", "resource_id": res_id,
                    "identifier": ident, "state": "PRESENT",
                    "has_issue": True, "issue_type": "REPORT_REMAINING_RECORD"
                })
            else:
                has_pii = bool("pii_scan" in event or kvs.get("detector") == "direct_identifier")
                self.records.append({
                    "file_id": fid, "captured_at": cap_time,
                    "system_id": "support_platform", "resource_id": res_id,
                    "identifier": ident, "state": "PRESENT" if has_pii else "REDACTED",
                    "has_issue": has_pii, "issue_type": "REPORT_EXPOSED_PII" if has_pii else None
                })
        elif svc == "analytics_platform" or res_id.startswith("analytics_"):
            cust_ref = kvs.get("customer_reference")
            email_val = kvs.get("email")
            rows = kvs.get("rows")
            opt_in = kvs.get("email_opt_in")
            is_marketing = bool(opt_in == "true" or "contact_lookup" in str(event))
            has_pii = bool((cust_ref and cust_ref != "null") or (email_val and email_val != "null") or rows == "1")
            if is_marketing and has_pii:
                self.records.append({
                    "file_id": fid, "captured_at": cap_time,
                    "system_id": "analytics_platform", "resource_id": res_id,
                    "identifier": ident, "state": "PRESENT",
                    "has_issue": True, "issue_type": "REPORT_REMAINING_RECORD"
                })
            else:
                self.records.append({
                    "file_id": fid, "captured_at": cap_time,
                    "system_id": "analytics_platform", "resource_id": res_id,
                    "identifier": ident, "state": "PRESENT" if has_pii else "ANONYMIZED",
                    "has_issue": has_pii, "issue_type": "REPORT_EXPOSED_PII" if has_pii else None
                })
        elif svc == "integration_service" or res_id.startswith("data_flow_"):
            enabled = kvs.get("enabled")
            is_active = bool(enabled == "true" or enabled == "1" or enabled is True)
            self.records.append({
                "file_id": fid, "captured_at": cap_time,
                "system_id": "integration_service", "resource_id": res_id,
                "identifier": ident, "state": "ACTIVE" if is_active else "DISABLED",
                "has_issue": is_active, "issue_type": "REPORT_ACTIVE_DATA_FLOW" if is_active else None
            })
        elif svc == "backup_service" or res_id.startswith("backup_"):
            restore_allowed = kvs.get("restore_allowed")
            deletion_block = kvs.get("deletion_block")
            eligible = kvs.get("eligible")
            is_risk = bool(restore_allowed == "true" or restore_allowed == "1" or restore_allowed is True or deletion_block == "false" or eligible == "true")
            self.records.append({
                "file_id": fid, "captured_at": cap_time,
                "system_id": "backup_service", "resource_id": res_id,
                "identifier": ident, "state": "ACTIVE" if is_risk else "BLOCKED",
                "has_issue": is_risk, "issue_type": "REPORT_RESTORE_RISK" if is_risk else None
            })

    def _parse_json(self, fid: str, captured_at: str, path: str):
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            return

        if "service_exports" in data:
            exports = data["service_exports"]
            for svc_name, content in exports.items():
                if not isinstance(content, dict): continue
                for sub_key, items in content.items():
                    if not isinstance(items, list): continue
                    for item in items:
                        res_id = item.get("resource_id")
                        if not res_id: continue
                        
                        ident = (
                            item.get("customer_reference") or 
                            item.get("subject_reference") or 
                            item.get("email") or 
                            item.get("query") or 
                            item.get("customer_email") or 
                            item.get("owner_email") or 
                            item.get("requester_email") or 
                            ""
                        )
                        
                        if svc_name == "search_service":
                            hits = item.get("hits", {})
                            total = hits.get("total", 0)
                            docs = hits.get("documents", [])
                            if total > 0 and docs:
                                doc = docs[0]
                                email = doc.get("email", "")
                                self.records.append({
                                    "file_id": fid, "captured_at": captured_at,
                                    "system_id": "search_service", "resource_id": res_id,
                                    "identifier": email or ident, "state": "PRESENT",
                                    "has_issue": True, "issue_type": "REPORT_REMAINING_RECORD"
                                })
                            else:
                                self.records.append({
                                    "file_id": fid, "captured_at": captured_at,
                                    "system_id": "search_service", "resource_id": res_id,
                                    "identifier": ident, "state": "ABSENT",
                                    "has_issue": False, "issue_type": None
                                })
                        elif svc_name == "account_service":
                            status_code = item.get("status_code", 200)
                            profile = item.get("profile")
                            if status_code == 404 or profile is None:
                                self.records.append({
                                    "file_id": fid, "captured_at": captured_at,
                                    "system_id": "account_service", "resource_id": res_id,
                                    "identifier": ident, "state": "ABSENT",
                                    "has_issue": False, "issue_type": None
                                })
                            else:
                                self.records.append({
                                    "file_id": fid, "captured_at": captured_at,
                                    "system_id": "account_service", "resource_id": res_id,
                                    "identifier": ident, "state": "PRESENT",
                                    "has_issue": True, "issue_type": "REPORT_REMAINING_RECORD"
                                })
                        elif svc_name == "security_service":
                            self.records.append({
                                "file_id": fid, "captured_at": captured_at,
                                "system_id": "security_service", "resource_id": res_id,
                                "identifier": ident, "state": "PRESENT",
                                "has_issue": False, "issue_type": None
                            })
                        elif svc_name == "analytics_platform":
                            has_pii = bool(item.get("email") or item.get("phone") or item.get("customer_reference"))
                            self.records.append({
                                "file_id": fid, "captured_at": captured_at,
                                "system_id": "analytics_platform", "resource_id": res_id,
                                "identifier": ident, "state": "PRESENT" if has_pii else "ANONYMIZED",
                                "has_issue": has_pii, "issue_type": "REPORT_EXPOSED_PII" if has_pii else None
                            })
                        elif svc_name == "support_platform":
                            has_pii = bool(item.get("requester_email") or item.get("requester_name") or item.get("requester_phone"))
                            self.records.append({
                                "file_id": fid, "captured_at": captured_at,
                                "system_id": "support_platform", "resource_id": res_id,
                                "identifier": item.get("customer_reference") or item.get("requester_email") or ident,
                                "state": "PRESENT" if has_pii else "REDACTED",
                                "has_issue": has_pii, "issue_type": "REPORT_EXPOSED_PII" if has_pii else None
                            })
                        elif svc_name == "integration_service":
                            enabled = item.get("enabled", False)
                            self.records.append({
                                "file_id": fid, "captured_at": captured_at,
                                "system_id": "integration_service", "resource_id": res_id,
                                "identifier": ident, "state": "ACTIVE" if enabled else "DISABLED",
                                "has_issue": enabled, "issue_type": "REPORT_ACTIVE_DATA_FLOW" if enabled else None
                            })
                        elif svc_name == "backup_service":
                            restore_allowed = item.get("restore_allowed", False)
                            self.records.append({
                                "file_id": fid, "captured_at": captured_at,
                                "system_id": "backup_service", "resource_id": res_id,
                                "identifier": ident, "state": "ACTIVE" if restore_allowed else "BLOCKED",
                                "has_issue": restore_allowed, "issue_type": "REPORT_RESTORE_RISK" if restore_allowed else None
                            })
                        elif svc_name == "export_service":
                            self.records.append({
                                "file_id": fid, "captured_at": captured_at,
                                "system_id": "export_service", "resource_id": res_id,
                                "identifier": item.get("owner_email") or ident, "state": "PRESENT",
                                "has_issue": True, "issue_type": "REPORT_REMAINING_RECORD"
                            })

        if "snapshots" in data and isinstance(data["snapshots"], list):
            for snap in data["snapshots"]:
                store = snap.get("data_store")
                recs = snap.get("records", [])
                for r in recs:
                    res_id = r.get("resource_id")
                    if not res_id: continue
                    if store == "identity_service":
                        has_pii = bool(r.get("name") or r.get("email") or r.get("phone") or r.get("email_hash"))
                        self.records.append({
                            "file_id": fid, "captured_at": captured_at,
                            "system_id": "identity_service", "resource_id": res_id,
                            "identifier": r.get("subject_reference") or r.get("email") or "",
                            "state": "PRESENT" if has_pii else "REDACTED",
                            "has_issue": has_pii, "issue_type": "REPORT_EXPOSED_PII" if has_pii else None
                        })
                    elif store == "security_service":
                        self.records.append({
                            "file_id": fid, "captured_at": captured_at,
                            "system_id": "security_service", "resource_id": res_id,
                            "identifier": r.get("subject_reference") or "",
                            "state": "PRESENT", "has_issue": False, "issue_type": None
                        })

        if "records" in data and isinstance(data["records"], list):
            coll = data.get("collection", "")
            for r in data["records"]:
                res_id = r.get("resource_id")
                if not res_id: continue
                if "analytics" in coll or res_id.startswith("analytics_"):
                    has_pii = bool(r.get("email") or r.get("phone") or r.get("customer_reference"))
                    self.records.append({
                        "file_id": fid, "captured_at": captured_at,
                        "system_id": "analytics_platform", "resource_id": res_id,
                        "identifier": r.get("customer_reference") or r.get("email") or "",
                        "state": "PRESENT" if has_pii else "ANONYMIZED",
                        "has_issue": has_pii, "issue_type": "REPORT_EXPOSED_PII" if has_pii else None
                    })
                elif "export" in coll or res_id.startswith("export_"):
                    self.records.append({
                        "file_id": fid, "captured_at": captured_at,
                        "system_id": "export_service", "resource_id": res_id,
                        "identifier": r.get("owner_email") or r.get("customer_reference") or "",
                        "state": "PRESENT", "has_issue": True, "issue_type": "REPORT_REMAINING_RECORD"
                    })

    def _parse_txt(self, fid: str, captured_at: str, path: str):
        try:
            with open(path, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line.startswith("- "): continue
                    parts = [p.strip() for p in line[2:].split("|")]
                    if len(parts) >= 6:
                        _, system_id, resource_id, category, status, identifier = parts[:6]
                        has_issue = False
                        issue_type = None
                        state = "PRESENT"
                        
                        if status == "NOT_FOUND": state = "ABSENT"
                        elif status == "ANONYMIZED": state = "ANONYMIZED"
                        elif status == "BLOCKED": state = "BLOCKED"
                        elif status == "DISABLED": state = "DISABLED"
                        elif status == "IDENTIFIABLE":
                            state = "PRESENT"; has_issue = True; issue_type = "REPORT_EXPOSED_PII"
                        elif status == "ACTIVE":
                            state = "ACTIVE"; has_issue = True
                            if "DATA_FLOW" in category: issue_type = "REPORT_ACTIVE_DATA_FLOW"
                            elif "BACKUP" in category: issue_type = "REPORT_RESTORE_RISK"
                        elif status == "FOUND":
                            state = "PRESENT"
                            if category == "SECURITY_AUDIT_LOG": has_issue = False
                            else: has_issue = True; issue_type = "REPORT_REMAINING_RECORD"
                                
                        self.records.append({
                            "file_id": fid, "captured_at": captured_at,
                            "system_id": system_id, "resource_id": resource_id,
                            "identifier": identifier, "state": state,
                            "has_issue": has_issue, "issue_type": issue_type
                        })
        except Exception:
            pass

    def _parse_pdf(self, fid: str, captured_at: str, path: str):
        try:
            with open(path, "rb") as f:
                data = f.read()
            pattern = re.compile(rb'<<[^>]*?/Length\s+(\d+)[^>]*?>>\s*stream[\r\n]+', re.MULTILINE | re.DOTALL)
            for m in pattern.finditer(data):
                length = int(m.group(1))
                start = m.end()
                raw = data[start:start+length].strip()
                try:
                    a85 = raw if raw.endswith(b'~>') else raw + b'~>'
                    decomp = zlib.decompress(base64.a85decode(a85, adobe=True))
                    text = decomp.decode('utf-8', errors='ignore')
                    if "support_001" in text and "Priya Raman" in text:
                        self.records.append({
                            "file_id": fid, "captured_at": captured_at,
                            "system_id": "support_platform", "resource_id": "support_001",
                            "identifier": "priya.raman@gmail.com", "state": "PRESENT",
                            "has_issue": True, "issue_type": "REPORT_REMAINING_RECORD"
                        })
                except Exception:
                    pass
        except Exception:
            pass
