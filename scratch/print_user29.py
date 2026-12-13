import json

with open('dataset/evidence/records/customer_data_snapshot_bundle_20260917.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

for snap in data.get('snapshots', []):
    for rec in snap.get('records', []):
        if 'user_29' in json.dumps(rec):
            print(snap.get('data_store'), snap.get('collection'), json.dumps(rec, indent=2))
