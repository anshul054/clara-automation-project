"""
pipeline_b.py
-------------
Pipeline B: Onboarding Call → Updated Agent (v2)

Steps:
1. Load existing v1 memo for the account
2. Read onboarding call transcript
3. Extract updates/changes from transcript via LLM
4. Merge updates into v1 memo (without overwriting unrelated fields)
5. Generate updated Retell Agent Spec (v2)
6. Save outputs to outputs/accounts/<account_id>/v2/
7. Generate changelog (changes.json)
8. Log task to task tracker

Usage:
  python scripts/pipeline_b.py --transcript sample_data/onboarding/account_001_onboarding.txt --account_id account_001
"""

import argparse
import sys
import copy
import traceback
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent))

from extractor import extract_updates_from_onboarding
from agent_generator import generate_agent_spec
from storage import (
    save_memo, save_agent_spec, save_changelog,
    load_memo, read_transcript
)
from task_tracker import create_task


def deep_merge(base: dict, updates: dict) -> dict:
    """
    Merges updates into base dict without overwriting unrelated fields.
    - If update value is None, keeps the base value.
    - If update is a dict, recursively merges.
    - If update is a list, replaces the list (new info from onboarding overrides).
    """
    result = copy.deepcopy(base)

    for key, new_val in updates.items():
        if new_val is None:
            # Don't overwrite existing data with null
            continue
        elif isinstance(new_val, dict) and isinstance(result.get(key), dict):
            # Recursively merge nested dicts
            result[key] = deep_merge(result[key], new_val)
        else:
            # Overwrite with confirmed onboarding data
            result[key] = new_val

    return result


def build_changelog(v1_memo: dict, v2_memo: dict, account_id: str) -> dict:
    """
    Builds a structured changelog comparing v1 and v2 memos.
    """
    changes = []
    all_keys = set(list(v1_memo.keys()) + list(v2_memo.keys()))

    for key in sorted(all_keys):
        v1_val = v1_memo.get(key)
        v2_val = v2_memo.get(key)

        if key in ("account_id",):
            continue  # Skip metadata fields

        if v1_val != v2_val:
            changes.append({
                "field": key,
                "v1_value": v1_val,
                "v2_value": v2_val,
                "change_type": (
                    "added" if v1_val is None else
                    "removed" if v2_val is None else
                    "updated"
                )
            })

    return {
        "account_id": account_id,
        "changelog_generated_at": datetime.utcnow().isoformat() + "Z",
        "summary": f"{len(changes)} field(s) changed from v1 to v2",
        "changes": changes,
        "change_source": "Onboarding call transcript"
    }


def run_pipeline_b(transcript_path: str, account_id: str) -> dict:
    """
    Runs Pipeline B end-to-end.
    
    Args:
        transcript_path: Path to the onboarding call transcript (.txt file)
        account_id: Must match an existing account_id from Pipeline A
    
    Returns:
        dict with paths to saved output files
    """
    print(f"\n{'='*60}")
    print(f"PIPELINE B — Onboarding Call → v2 Agent")
    print(f"Account: {account_id}")
    print(f"Transcript: {transcript_path}")
    print(f"{'='*60}")

    try:
        # Step 1: Load v1 memo
        print("\n[Step 1/5] Loading v1 memo...")
        v1_memo = load_memo(account_id, "v1")
        print(f"  ✓ Loaded v1 memo for: {v1_memo.get('company_name', 'Unknown')}")

        # Step 2: Read onboarding transcript
        print("\n[Step 2/5] Reading onboarding transcript...")
        transcript = read_transcript(transcript_path)

        # Step 3: Extract updates from onboarding
        print("\n[Step 3/5] Extracting onboarding updates via LLM...")
        updates = extract_updates_from_onboarding(transcript, v1_memo)

        # Step 4: Merge updates into v1 to create v2 memo
        print("\n[Step 4/5] Merging updates into v1 memo...")
        v2_memo = deep_merge(v1_memo, updates)
        v2_memo["account_id"] = account_id  # Always preserve

        # Generate changelog
        changelog = build_changelog(v1_memo, v2_memo, account_id)
        print(f"  ✓ {changelog['summary']}")
        for change in changelog["changes"]:
            print(f"    → [{change['change_type'].upper()}] {change['field']}")

        # Step 5: Generate v2 agent spec
        print("\n[Step 5/5] Generating Retell Agent Spec (v2)...")
        agent_spec_v2 = generate_agent_spec(v2_memo, version="v2")

        # Save all outputs
        memo_path = save_memo(v2_memo, account_id, "v2")
        spec_path = save_agent_spec(agent_spec_v2, account_id, "v2")
        changelog_path = save_changelog(changelog, account_id)

        company = v2_memo.get("company_name") or "Unknown"
        create_task(
            account_id=account_id,
            company_name=company,
            pipeline="Pipeline B - Onboarding",
            status="completed",
            notes=f"{changelog['summary']}. Questions remaining: {v2_memo.get('questions_or_unknowns', [])}"
        )

        print(f"\n✅ Pipeline B complete for {account_id}!")
        print(f"   v2 Memo:    {memo_path}")
        print(f"   v2 Spec:    {spec_path}")
        print(f"   Changelog:  {changelog_path}")

        if v2_memo.get("questions_or_unknowns"):
            print(f"\n⚠  Still open questions:")
            for q in v2_memo["questions_or_unknowns"]:
                print(f"   - {q}")

        return {
            "account_id": account_id,
            "company_name": company,
            "memo_path": memo_path,
            "agent_spec_path": spec_path,
            "changelog_path": changelog_path,
            "changes_count": len(changelog["changes"]),
            "status": "success"
        }

    except Exception as e:
        print(f"\n❌ Pipeline B FAILED for {account_id}: {e}")
        traceback.print_exc()

        create_task(
            account_id=account_id,
            company_name="Unknown",
            pipeline="Pipeline B - Onboarding",
            status="failed",
            notes=str(e)
        )

        return {
            "account_id": account_id,
            "status": "failed",
            "error": str(e)
        }


def main():
    parser = argparse.ArgumentParser(
        description="Pipeline B: Onboarding Call Transcript → v2 Retell Agent Spec"
    )
    parser.add_argument(
        "--transcript",
        required=True,
        help="Path to onboarding call transcript (.txt file)"
    )
    parser.add_argument(
        "--account_id",
        required=True,
        help="Account ID (must match an existing v1 from Pipeline A)"
    )
    args = parser.parse_args()
    result = run_pipeline_b(args.transcript, args.account_id)
    sys.exit(0 if result["status"] == "success" else 1)


if __name__ == "__main__":
    main()
