import json

for path in ['dataset/evidence/records/service_resource_export_20260915_114455.json', 'dataset/evidence/records/customer_data_snapshot_bundle_20260917.json']:
    print("=== Checking", path, "===")
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    s = json.dumps(data)
    for u in ['user_26', 'user_27', 'user_28', 'user_29', 'user_30']:
        if u in s:
            print(f"  Found {u} in {path}")
