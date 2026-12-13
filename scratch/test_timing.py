import csv, json
from datetime import datetime

samples = {}
with open('dataset/sample_deletion_requests.csv', 'r', encoding='utf-8') as f:
    for row in csv.DictReader(f):
        samples[row['case_id']] = row

outputs = {}
with open('dataset/sample_output.csv', 'r', encoding='utf-8') as f:
    for row in csv.DictReader(f):
        outputs[row['case_id']] = json.loads(row['steps_json'])

activities = []
with open('dataset/system_activity.csv', 'r', encoding='utf-8') as f:
    for row in csv.DictReader(f):
        if row['source_system'] == 'deletion_worker':
            activities.append(row)

for cid, steps in outputs.items():
    gold_accounts = [s['resource_id'] for s in steps if s['system_id'] == 'account_service']
    s = samples[cid]
    if not s['reported_at']:
        print(f"{cid}: No reported_at, gold_accounts={gold_accounts}")
        continue
    rep_at = datetime.fromisoformat(s['reported_at'].replace('Z', '+00:00'))
    
    # find deletion worker activities on account_service sorted by distance to rep_at
    cands = []
    for a in activities:
        if a['target_system'] == 'account_service':
            ev_t = datetime.fromisoformat(a['event_time'].replace('Z', '+00:00'))
            diff = abs((ev_t - rep_at).total_seconds())
            if diff <= 1800: # within 30 mins
                cands.append((diff, a['resource_id'], a['event_time']))
    cands.sort(key=lambda x: x[0])
    best = cands[0] if cands else None
    print(f"{cid}: gold={gold_accounts} | closest={best}")
