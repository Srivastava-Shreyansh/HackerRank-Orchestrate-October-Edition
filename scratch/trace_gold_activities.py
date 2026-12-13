import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import csv, json
from datetime import datetime
from code.identity import IdentityResolver

resolver = IdentityResolver('dataset/user_identities.csv', 'dataset/user_audit_log.csv')

samples = {}
with open('dataset/sample_deletion_requests.csv', 'r', encoding='utf-8') as f:
    for row in csv.DictReader(f):
        samples[row['case_id']] = row

gold_accounts = {}
with open('dataset/sample_output.csv', 'r', encoding='utf-8') as f:
    for row in csv.DictReader(f):
        steps = json.loads(row['steps_json'])
        for s in steps:
            if s['system_id'] == 'account_service':
                gold_accounts[row['case_id']] = s['resource_id']
                break

activities = []
with open('dataset/system_activity.csv', 'r', encoding='utf-8') as f:
    for row in csv.DictReader(f):
        if row['target_system'] == 'account_service':
            activities.append(row)

for cid in ['case_21', 'case_23', 'case_24', 'case_25', 'case_26', 'case_27', 'case_28', 'case_29', 'case_30', 'case_31', 'case_32']:
    gold_acc = gold_accounts.get(cid)
    s = samples[cid]
    rep_at = s['reported_at']
    u = resolver.resolve(s['email'])
    uid = u['user_id'] if u else 'unknown'
    print(f"\n{cid} ({s['email']}) uid={uid} rep_at={rep_at} gold={gold_acc}:")
    for a in activities:
        if a['resource_id'] == gold_acc:
            print(f"   MATCH in activity: {a['event_time']} {a['source_system']} {a['event_type']} {a['resource_id']} {a['reported_result']} details={a['details']}")
