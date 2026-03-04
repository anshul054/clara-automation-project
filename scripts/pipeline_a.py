"""
pipeline_a.py
-------------
Pipeline A: Demo Call → Preliminary Agent (v1)

Steps:
1. Read demo call transcript
2. Extract structured account memo (JSON) via LLM
3. Generate Retell Agent Draft Spec (v1)
4. Save outputs to outputs/accounts/<account_id>/v1/
5. Log task to task tracker

Usage:
  python scripts/pipeline_a.py --transcript sample_data/demo/account_001_demo.txt --account_id account_001
"""

import argparse
import sys
import traceback
from pathlib import Path

# Add scripts dir to path so imports work
sys.path.insert(0, str(Path(__file__).parent))

from extractor import extract_memo_from_demo
from agent_generator import generate_agent_spec
from storage import save_memo, save_agent_spec, read_transcript
from task_tracker import create_task


def run_pipeline_a(transcript_path: str, account_id: str) -> dict:
    """
    Runs Pipeline A end-to-end.
    
    Args:
        transcript_path: Path to the demo call transcript (.txt file)
        account_id: Unique identifier for this account
    
    Returns:
        dict with paths to saved output files
    """
    print(f"\n{'='*60}")
    print(f"PIPELINE A — Demo Call → v1 Agent")
    print(f"Account: {account_id}")
    print(f"Transcript: {transcript_path}")
    print(f"{'='*60}")

    try:
        # Step 1: Read transcript
        print("\n[Step 1/4] Reading transcript...")
        transcript = read_transcript(transcript_path)

        # Step 2: Extract account memo
        print("\n[Step 2/4] Extracting account memo via LLM...")
        memo = extract_memo_from_demo(transcript, account_id)

        # Step 3: Generate agent spec
        print("\n[Step 3/4] Generating Retell Agent Spec (v1)...")
        agent_spec = generate_agent_spec(memo, version="v1")

        # Step 4: Save outputs
        print("\n[Step 4/4] Saving outputs...")
        memo_path = save_memo(memo, account_id, "v1")
        spec_path = save_agent_spec(agent_spec, account_id, "v1")

        # Log task
        company = memo.get("company_name") or "Unknown"
        create_task(
            account_id=account_id,
            company_name=company,
            pipeline="Pipeline A - Demo",
            status="completed",
            notes=f"v1 memo and agent spec generated. Questions: {memo.get('questions_or_unknowns', [])}"
        )

        print(f"\n✅ Pipeline A complete for {account_id}!")
        print(f"   Memo:       {memo_path}")
        print(f"   Agent Spec: {spec_path}")

        if memo.get("questions_or_unknowns"):
            print(f"\n⚠  Open questions flagged:")
            for q in memo["questions_or_unknowns"]:
                print(f"   - {q}")

        return {
            "account_id": account_id,
            "company_name": company,
            "memo_path": memo_path,
            "agent_spec_path": spec_path,
            "status": "success",
            "questions_or_unknowns": memo.get("questions_or_unknowns", [])
        }

    except Exception as e:
        print(f"\n❌ Pipeline A FAILED for {account_id}: {e}")
        traceback.print_exc()

        create_task(
            account_id=account_id,
            company_name="Unknown",
            pipeline="Pipeline A - Demo",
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
        description="Pipeline A: Demo Call Transcript → v1 Retell Agent Spec"
    )
    parser.add_argument(
        "--transcript",
        required=True,
        help="Path to demo call transcript (.txt file)"
    )
    parser.add_argument(
        "--account_id",
        required=True,
        help="Unique account ID (e.g. account_001)"
    )
    args = parser.parse_args()
    result = run_pipeline_a(args.transcript, args.account_id)
    sys.exit(0 if result["status"] == "success" else 1)


if __name__ == "__main__":
    main()
