import csv, json
from datetime import datetime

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
        if row['source_system'] == 'deletion_worker' and row['target_system'] == 'account_service':
            activities.append(row)

for cid, gold_acc in gold_accounts.items():
    s = samples[cid]
    rep_at = s['reported_at']
    if not rep_at:
        print(f"{cid}: gold={gold_acc} (no reported_at)")
        continue
    rep_dt = datetime.fromisoformat(rep_at.replace('Z', '+00:00'))
    
    # Check matching activities
    matches = []
    for a in activities:
        ev_dt = datetime.fromisoformat(a['event_time'].replace('Z', '+00:00'))
        diff_s = (ev_dt - rep_dt).total_seconds()
        # Look for activities within 2 hours of reported_at
        if -7200 <= diff_s <= 7200:
            matches.append((abs(diff_s), diff_s, a['resource_id'], a['reported_result'], a['event_time']))
    
    matches.sort(key=lambda x: x[0])
    print(f"{cid} (rep={rep_at}): gold={gold_acc} | matches={[(m[2], m[3], f'{m[1]/60:.1f}m') for m in matches[:3]]}")
