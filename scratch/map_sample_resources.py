import csv, json, os

sample_outputs = {}
with open('dataset/sample_output.csv', 'r', encoding='utf-8') as f:
    for row in csv.DictReader(f):
        steps = json.loads(row['steps_json'])
        for s in steps:
            sample_outputs[s['resource_id']] = (row['case_id'], s['system_id'])

print(f"Total unique resources in sample_output: {len(sample_outputs)}")

resource_locations = {}
for root, dirs, files in os.walk('dataset/evidence'):
    for f in files:
        p = os.path.join(root, f)
        try:
            with open(p, 'r', encoding='utf-8', errors='ignore') as fp:
                content = fp.read()
                for res_id in sample_outputs:
                    if res_id in content:
                        if res_id not in resource_locations:
                            resource_locations[res_id] = []
                        resource_locations[res_id].append(p)
        except Exception:
            pass

found = 0
for res_id, (cid, sys_id) in sample_outputs.items():
    locs = resource_locations.get(res_id, [])
    if locs:
        found += 1
        print(f"FOUND: {cid} | {sys_id} | {res_id} -> {len(locs)} files: {[os.path.basename(x) for x in locs]}")
    else:
        print(f"MISSING FROM EVIDENCE: {cid} | {sys_id} | {res_id}")

print(f"\nFound {found} / {len(sample_outputs)} resources directly in evidence files!")
