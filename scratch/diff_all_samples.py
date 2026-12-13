import csv, json

gold_cases = {}
with open('dataset/sample_output.csv', 'r', encoding='utf-8') as f:
    for row in csv.DictReader(f):
        gold_cases[row['case_id']] = (row['deletion_status'], json.loads(row['steps_json']))

pred_cases = {}
with open('sample_test_output.csv', 'r', encoding='utf-8') as f:
    for row in csv.DictReader(f):
        pred_cases[row['case_id']] = (row['deletion_status'], json.loads(row['steps_json']))

for cid, (gs, gsteps) in sorted(gold_cases.items()):
    ps, psteps = pred_cases[cid]
    if gs != ps or gsteps != psteps:
        print(f"==================== {cid} ====================")
        if gs != ps:
            print(f"STATUS MISMATCH: GOLD={gs} vs PRED={ps}")
        print(f"GOLD ({len(gsteps)} steps):")
        for s in gsteps:
            print(f"  {s['phase']:<12} {s['system_id']:<20} {s['resource_id']:<15} {s['operation']:<25} {s['state']:<10} {s['evidence_id']}")
        print(f"PRED ({len(psteps)} steps):")
        for s in psteps:
            print(f"  {s['phase']:<12} {s['system_id']:<20} {s['resource_id']:<15} {s['operation']:<25} {s['state']:<10} {s['evidence_id']}")
