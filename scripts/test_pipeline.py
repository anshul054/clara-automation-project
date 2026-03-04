"""
test_pipeline.py
----------------
Standalone test runner — works IMMEDIATELY without any API key.
Uses the mock (rule-based) extractor.

Run this first to verify everything works, then switch to the real pipeline
once you add your Groq API key.

Usage:
  python scripts/test_pipeline.py
"""

import sys
import json
import copy
import re
import os
from pathlib import Path
from datetime import datetime

# Make sure we can import from scripts/
sys.path.insert(0, str(Path(__file__).parent))

from mock_extractor import extract_memo_from_demo, extract_updates_from_onboarding
from agent_generator import generate_agent_spec
from storage import save_memo, save_agent_spec, save_changelog, read_transcript
from task_tracker import create_task, print_task_summary


def deep_merge(base: dict, updates: dict) -> dict:
    result = copy.deepcopy(base)
    for key, new_val in updates.items():
        if new_val is None:
            continue
        elif isinstance(new_val, dict) and isinstance(result.get(key), dict):
            result[key] = deep_merge(result[key], new_val)
        else:
            result[key] = new_val
    return result


def build_changelog(v1_memo: dict, v2_memo: dict, account_id: str) -> dict:
    changes = []
    all_keys = set(list(v1_memo.keys()) + list(v2_memo.keys()))
    for key in sorted(all_keys):
        if key == "account_id":
            continue
        v1_val = v1_memo.get(key)
        v2_val = v2_memo.get(key)
        if v1_val != v2_val:
            changes.append({
                "field": key,
                "v1_value": v1_val,
                "v2_value": v2_val,
                "change_type": "added" if v1_val is None else "removed" if v2_val is None else "updated"
            })
    return {
        "account_id": account_id,
        "changelog_generated_at": datetime.utcnow().isoformat() + "Z",
        "summary": f"{len(changes)} field(s) changed from v1 to v2",
        "changes": changes,
        "change_source": "Onboarding call transcript (mock extraction)"
    }


def run_test_pipeline(demo_path: str, onboarding_path: str, account_id: str):
    print(f"\n{'='*60}")
    print(f"TEST RUN — {account_id}")
    print(f"{'='*60}")

    # ── Pipeline A ─────────────────────────────────────────────
    print(f"\n[Pipeline A] Demo → v1")
    transcript = read_transcript(demo_path)
    memo_v1 = extract_memo_from_demo(transcript, account_id)
    agent_v1 = generate_agent_spec(memo_v1, version="v1")
    save_memo(memo_v1, account_id, "v1")
    save_agent_spec(agent_v1, account_id, "v1")
    create_task(account_id, memo_v1.get("company_name"), "Pipeline A - Demo", "completed",
                f"Mock extraction. Questions: {memo_v1.get('questions_or_unknowns', [])}")

    # ── Pipeline B ─────────────────────────────────────────────
    print(f"\n[Pipeline B] Onboarding → v2")
    ob_transcript = read_transcript(onboarding_path)
    updates = extract_updates_from_onboarding(ob_transcript, memo_v1)
    memo_v2 = deep_merge(memo_v1, updates)
    memo_v2["account_id"] = account_id

    agent_v2 = generate_agent_spec(memo_v2, version="v2")
    changelog = build_changelog(memo_v1, memo_v2, account_id)

    save_memo(memo_v2, account_id, "v2")
    save_agent_spec(agent_v2, account_id, "v2")
    save_changelog(changelog, account_id)
    create_task(account_id, memo_v2.get("company_name"), "Pipeline B - Onboarding", "completed",
                changelog["summary"])

    print(f"\n✅ Done! {changelog['summary']}")
    return memo_v1, memo_v2, changelog


def main():
    print("="*60)
    print("CLARA AI — TEST PIPELINE (Mock Mode)")
    print("No API key needed. Uses rule-based extraction.")
    print("="*60)

    # Discover all demo+onboarding pairs
    demo_dir = Path("sample_data/demo")
    onboarding_dir = Path("sample_data/onboarding")

    if not demo_dir.exists():
        print(f"⚠  sample_data/demo/ not found. Run from project root.")
        sys.exit(1)

    demo_files = sorted(demo_dir.glob("*.txt"))
    results = []

    for demo_file in demo_files:
        account_id = demo_file.stem.replace("_demo", "")
        onboarding_file = onboarding_dir / f"{account_id}_onboarding.txt"

        if not onboarding_file.exists():
            print(f"\n⚠  No onboarding file for {account_id}, skipping Pipeline B")
            onboarding_file = None

        try:
            if onboarding_file:
                v1, v2, changelog = run_test_pipeline(str(demo_file), str(onboarding_file), account_id)
            else:
                transcript = read_transcript(str(demo_file))
                v1 = extract_memo_from_demo(transcript, account_id)
                agent_v1 = generate_agent_spec(v1, version="v1")
                save_memo(v1, account_id, "v1")
                save_agent_spec(agent_v1, account_id, "v1")
                changelog = {"summary": "No onboarding processed", "changes": []}

            results.append({"account_id": account_id, "status": "success", "company": v1.get("company_name")})
        except Exception as e:
            import traceback
            print(f"❌ Failed for {account_id}: {e}")
            traceback.print_exc()
            results.append({"account_id": account_id, "status": "failed", "error": str(e)})

    # Summary
    print("\n" + "="*60)
    print("TEST RESULTS SUMMARY")
    print("="*60)
    for r in results:
        icon = "✓" if r["status"] == "success" else "✗"
        print(f"  {icon} {r['account_id']} — {r.get('company', 'Unknown')} — {r['status']}")

    print_task_summary()

    # Show sample output
    if results and results[0]["status"] == "success":
        first_id = results[0]["account_id"]
        memo_path = Path(f"outputs/accounts/{first_id}/v1/memo.json")
        if memo_path.exists():
            print(f"\nSample output (v1 memo for {first_id}):")
            print("-"*40)
            with open(memo_path) as f:
                sample = json.load(f)
            print(f"  Company: {sample.get('company_name')}")
            print(f"  Hours:   {sample.get('business_hours')}")
            print(f"  Services: {sample.get('services_supported')}")
            print(f"  Unknowns: {sample.get('questions_or_unknowns')}")

    print(f"\n✅ All outputs saved to: outputs/accounts/")
    print(f"📊 Open dashboard: dashboard/index.html")


if __name__ == "__main__":
    main()
