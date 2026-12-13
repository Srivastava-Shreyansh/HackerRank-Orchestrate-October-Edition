import csv
from typing import Dict, Set, Any, Optional

class IdentityResolver:
    """
    Resolves a user's complete identity profile (current and historical)
    from user_identities.csv and user_audit_log.csv.
    """
    def __init__(self, identities_path: str = "dataset/user_identities.csv", audit_log_path: str = "dataset/user_audit_log.csv"):
        self.users_by_id: Dict[str, Dict[str, Any]] = {}
        self.users_by_email: Dict[str, str] = {}  # email.lower() -> user_id
        self.historical_emails: Dict[str, str] = {}  # old_email.lower() -> user_id
        self.history_by_user_id: Dict[str, list] = {}
        
        self._load_identities(identities_path)
        self._load_audit_log(audit_log_path)

    def _load_identities(self, path: str):
        with open(path, mode="r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                uid = row["user_id"].strip()
                email = row["email"].strip().lower()
                self.users_by_id[uid] = {
                    "user_id": uid,
                    "name": row.get("name", "").strip(),
                    "email": email,
                    "phone": row.get("phone", "").strip(),
                    "email_hash": row.get("email_hash", "").strip(),
                    "updated_at": row.get("updated_at", "").strip(),
                }
                self.users_by_email[email] = uid

    def _load_audit_log(self, path: str):
        with open(path, mode="r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                uid = row["user_id"].strip()
                if uid not in self.history_by_user_id:
                    self.history_by_user_id[uid] = []
                self.history_by_user_id[uid].append(row)
                
                field_name = row.get("field_name", "").strip().lower()
                old_val = row.get("old_value", "").strip()
                if field_name == "email" and old_val:
                    self.historical_emails[old_val.lower()] = uid

    def resolve(self, request_email: str) -> Optional[Dict[str, Any]]:
        """
        Given a request email (current or historical), returns a unified profile:
        {
            'user_id': 'user_01',
            'current_email': '...',
            'current_name': '...',
            'current_phone': '...',
            'current_hash': '...',
            'all_emails': {'...', '...'},
            'all_phones': {'...', '...'},
            'all_hashes': {'...', '...'},
            'all_names': {'...', '...'}
        }
        """
        clean_email = request_email.strip().lower()
        uid = self.users_by_email.get(clean_email)
        if not uid:
            uid = self.historical_emails.get(clean_email)
            
        if not uid:
            # Fallback: exact match in audit log
            for u_id, rows in self.history_by_user_id.items():
                for r in rows:
                    if r.get("old_value", "").strip().lower() == clean_email or r.get("new_value", "").strip().lower() == clean_email:
                        uid = u_id
                        break
                if uid:
                    break

        if not uid or uid not in self.users_by_id:
            return None

        current = self.users_by_id[uid]
        all_emails: Set[str] = {current["email"]}
        all_phones: Set[str] = {current["phone"]} if current["phone"] else set()
        all_hashes: Set[str] = {current["email_hash"]} if current["email_hash"] else set()
        all_names: Set[str] = {current["name"]} if current["name"] else set()

        if uid in self.history_by_user_id:
            for r in self.history_by_user_id[uid]:
                fn = r.get("field_name", "").strip().lower()
                ov = r.get("old_value", "").strip()
                nv = r.get("new_value", "").strip()
                if fn == "email":
                    if ov: all_emails.add(ov.lower())
                    if nv: all_emails.add(nv.lower())
                elif fn == "phone":
                    if ov: all_phones.add(ov)
                    if nv: all_phones.add(nv)
                elif fn == "email_hash":
                    if ov: all_hashes.add(ov)
                    if nv: all_hashes.add(nv)
                elif fn == "name":
                    if ov: all_names.add(ov)
                    if nv: all_names.add(nv)

        return {
            "user_id": uid,
            "current_email": current["email"],
            "current_name": current["name"],
            "current_phone": current["phone"],
            "current_hash": current["email_hash"],
            "all_emails": all_emails,
            "all_phones": all_phones,
            "all_hashes": all_hashes,
            "all_names": all_names,
        }
