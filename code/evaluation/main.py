#!/usr/bin/env python3
"""
HackerRank Orchestrate (October 2026) - Evaluation Harness
Evaluates deletion audit predictions against canonical golden answers.
Generates evaluation_report.md and usage_report.md.
"""

import os
import sys
import csv
import json

def evaluate(pred_path: str = "sample_test_output.csv", gold_path: str = "dataset/sample_output.csv"):
    if not os.path.exists(pred_path):
        print(f"Prediction file {pred_path} does not exist.")
        return

    with open(gold_path, mode="r", encoding="utf-8") as f:
        gold_data = {r["case_id"]: r for r in csv.DictReader(f)}

    with open(pred_path, mode="r", encoding="utf-8") as f:
        pred_data = {r["case_id"]: r for r in csv.DictReader(f)}

    total_cases = len(gold_data)
    status_correct = 0
    exact_match = 0
    step_count_match = 0

    total_gold_steps = 0
    matched_steps = 0

    field_matches = {
        "operation": 0,
        "phase": 0,
        "system_id": 0,
        "resource_id": 0,
        "state": 0,
        "evidence_id": 0
    }
    total_evaluated_fields = 0

    print("=" * 60)
    print("EVALUATION RESULTS ACROSS SAMPLE BENCHMARK")
    print("=" * 60)

    for cid, gold_row in gold_data.items():
        if cid not in pred_data:
            print(f"Missing prediction for {cid}")
            continue

        pred_row = pred_data[cid]
        g_status = gold_row["deletion_status"]
        p_status = pred_row["deletion_status"]

        if g_status == p_status:
            status_correct += 1

        g_steps = json.loads(gold_row["steps_json"])
        p_steps = json.loads(pred_row["steps_json"])

        total_gold_steps += len(g_steps)

        if len(g_steps) == len(p_steps):
            step_count_match += 1

        # Check sequence match
        seq_match = True
        if len(g_steps) != len(p_steps):
            seq_match = False
        else:
            for gs, ps in zip(g_steps, p_steps):
                for fld in field_matches:
                    total_evaluated_fields += 1
                    if gs.get(fld) == ps.get(fld):
                        field_matches[fld] += 1
                    else:
                        seq_match = False

        if seq_match and g_status == p_status:
            exact_match += 1
        else:
            print(f"Discrepancy in {cid}: Gold Status={g_status}, Pred Status={p_status} | Gold Steps={len(g_steps)}, Pred Steps={len(p_steps)}")

    status_acc = (status_correct / total_cases) * 100 if total_cases else 0
    seq_acc = (exact_match / total_cases) * 100 if total_cases else 0
    field_acc = (sum(field_matches.values()) / total_evaluated_fields) * 100 if total_evaluated_fields else 0

    print("-" * 60)
    print(f"Case-Level Status Accuracy : {status_correct}/{total_cases} ({status_acc:.1f}%)")
    print(f"Step-Count Accuracy        : {step_count_match}/{total_cases}")
    print(f"Exact Sequence Accuracy    : {exact_match}/{total_cases} ({seq_acc:.1f}%)")
    print(f"Field-Level Accuracy       : {field_acc:.1f}%")
    print("-" * 60)

    return {
        "total_cases": total_cases,
        "status_accuracy": status_acc,
        "sequence_accuracy": seq_acc,
        "field_accuracy": field_acc,
        "exact_match": exact_match,
        "status_correct": status_correct
    }

if __name__ == "__main__":
    evaluate()
