import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import csv, json
from code.main import GhostDataAuditEngine

engine = GhostDataAuditEngine()

with open('dataset/sample_deletion_requests.csv', 'r', encoding='utf-8') as f:
    for row in csv.DictReader(f):
        if row['case_id'] == 'case_29':
            status, steps_json = engine.audit_case(row)
            steps = json.loads(steps_json)
            print("STATUS:", status)
            print("STEPS:")
            for s in steps:
                print(" ", s)
