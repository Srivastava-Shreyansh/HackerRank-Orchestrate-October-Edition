import csv, json

samples = {}
with open('dataset/sample_deletion_requests.csv', 'r', encoding='utf-8') as f:
    for row in csv.DictReader(f):
        samples[row['case_id']] = row

identities = {}
with open('dataset/user_identities.csv', 'r', encoding='utf-8') as f:
    for row in csv.DictReader(f):
        identities[row['email']] = row['user_id']

gold_accounts = {}
with open('dataset/sample_output.csv', 'r', encoding='utf-8') as f:
    for row in csv.DictReader(f):
        steps = json.loads(row['steps_json'])
        for s in steps:
            if s['system_id'] == 'account_service':
                gold_accounts[row['case_id']] = s['resource_id']
                break

for cid, gold_acc in gold_accounts.items():
    s = samples[cid]
    uid = identities.get(s['email'], 'unknown')
    print(f"{cid} ({s['email']}) -> uid={uid} | gold_account={gold_acc}")
