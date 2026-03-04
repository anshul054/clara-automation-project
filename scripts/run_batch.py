"""
run_batch.py
------------
Batch runner for all 10 transcripts (5 demo + 5 onboarding).

How it works:
1. Scans sample_data/demo/ for files named <account_id>_demo.txt
2. Runs Pipeline A on each → generates v1 outputs
3. Scans sample_data/onboarding/ for files named <account_id>_onboarding.txt
4. Runs Pipeline B on each → generates v2 outputs + changelogs
5. Prints a final summary table

File naming convention:
  sample_data/demo/account_001_demo.txt
  sample_data/onboarding/account_001_onboarding.txt

Usage:
  python scripts/run_batch.py

  # Or with custom data directory:
  python scripts/run_batch.py --data_dir /path/to/your/data
"""

import sys
import os
import argparse
import time
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent))

from pipeline_a import run_pipeline_a
from pipeline_b import run_pipeline_b
from storage import get_output_summary
from task_tracker import print_task_summary


def discover_transcripts(data_dir: str) -> tuple:
    """
    Scans data directory and returns two lists:
    - demo_files: list of (account_id, filepath) tuples
    - onboarding_files: list of (account_id, filepath) tuples
    """
    data_path = Path(data_dir)
    demo_dir = data_path / "demo"
    onboarding_dir = data_path / "onboarding"

    demo_files = []
    onboarding_files = []

    if demo_dir.exists():
        for f in sorted(demo_dir.glob("*.txt")):
            # Extract account_id from filename: account_001_demo.txt → account_001
            account_id = f.stem.replace("_demo", "")
            demo_files.append((account_id, str(f)))
    
    if onboarding_dir.exists():
        for f in sorted(onboarding_dir.glob("*.txt")):
            account_id = f.stem.replace("_onboarding", "")
            onboarding_files.append((account_id, str(f)))

    return demo_files, onboarding_files


def print_summary(results_a: list, results_b: list):
    """Prints a clean summary table of all pipeline runs."""
    print("\n" + "="*70)
    print("BATCH RUN SUMMARY")
    print(f"Completed at: {datetime.utcnow().isoformat()}Z")
    print("="*70)

    print("\nPIPELINE A (Demo → v1):")
    print(f"  {'Account ID':<20} {'Company':<25} {'Status':<10} {'Issues'}")
    print(f"  {'-'*20} {'-'*25} {'-'*10} {'-'*20}")
    for r in results_a:
        icon = "✓" if r["status"] == "success" else "✗"
        company = r.get("company_name", "Unknown")[:24]
        issues = len(r.get("questions_or_unknowns", []))
        issues_str = f"{issues} open question(s)" if issues else "none"
        print(f"  {icon} {r['account_id']:<19} {company:<25} {r['status']:<10} {issues_str}")

    print("\nPIPELINE B (Onboarding → v2):")
    print(f"  {'Account ID':<20} {'Company':<25} {'Status':<10} {'Changes'}")
    print(f"  {'-'*20} {'-'*25} {'-'*10} {'-'*20}")
    for r in results_b:
        icon = "✓" if r["status"] == "success" else "✗"
        company = r.get("company_name", "Unknown")[:24]
        changes = r.get("changes_count", 0)
        print(f"  {icon} {r['account_id']:<19} {company:<25} {r['status']:<10} {changes} field(s) updated")

    total = len(results_a) + len(results_b)
    success = sum(1 for r in results_a + results_b if r["status"] == "success")
    failed = total - success

    print(f"\nTotal runs: {total}  |  Success: {success}  |  Failed: {failed}")
    print("="*70)

    if failed > 0:
        print("\nFailed runs:")
        for r in results_a + results_b:
            if r["status"] == "failed":
                print(f"  ✗ {r['account_id']}: {r.get('error', 'Unknown error')}")


def run_batch(data_dir: str = "sample_data", delay_between: float = 1.0):
    """
    Runs the full batch pipeline on all transcripts found in data_dir.
    
    Args:
        data_dir: Directory containing demo/ and onboarding/ subdirectories
        delay_between: Seconds to wait between API calls (rate limiting)
    """
    print("="*70)
    print("CLARA AI — BATCH PIPELINE RUNNER")
    print(f"Data directory: {data_dir}")
    print(f"Started at: {datetime.utcnow().isoformat()}Z")
    print("="*70)

    # Discover all transcript files
    demo_files, onboarding_files = discover_transcripts(data_dir)

    if not demo_files and not onboarding_files:
        print(f"\n⚠  No transcript files found in '{data_dir}'")
        print("   Expected structure:")
        print(f"   {data_dir}/demo/account_001_demo.txt")
        print(f"   {data_dir}/onboarding/account_001_onboarding.txt")
        print("\n   Please add your transcript files and try again.")
        return

    print(f"\nFound {len(demo_files)} demo transcript(s) and {len(onboarding_files)} onboarding transcript(s)")

    # ── Pipeline A: All demo calls ─────────────────────────────────────────
    print(f"\n{'─'*70}")
    print(f"RUNNING PIPELINE A ({len(demo_files)} demo transcripts)")
    print(f"{'─'*70}")

    results_a = []
    for i, (account_id, filepath) in enumerate(demo_files, 1):
        print(f"\n[{i}/{len(demo_files)}] Processing demo: {account_id}")
        result = run_pipeline_a(filepath, account_id)
        results_a.append(result)

        # Small delay to avoid hitting rate limits
        if i < len(demo_files):
            time.sleep(delay_between)

    # ── Pipeline B: All onboarding calls ──────────────────────────────────
    print(f"\n{'─'*70}")
    print(f"RUNNING PIPELINE B ({len(onboarding_files)} onboarding transcripts)")
    print(f"{'─'*70}")

    results_b = []
    for i, (account_id, filepath) in enumerate(onboarding_files, 1):
        print(f"\n[{i}/{len(onboarding_files)}] Processing onboarding: {account_id}")
        result = run_pipeline_b(filepath, account_id)
        results_b.append(result)

        if i < len(onboarding_files):
            time.sleep(delay_between)

    # ── Final summary ──────────────────────────────────────────────────────
    print_summary(results_a, results_b)
    print_task_summary()

    return results_a, results_b


def main():
    parser = argparse.ArgumentParser(
        description="Batch runner: Process all 10 transcripts (5 demo + 5 onboarding)"
    )
    parser.add_argument(
        "--data_dir",
        default="sample_data",
        help="Directory containing demo/ and onboarding/ subdirectories (default: sample_data)"
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=1.0,
        help="Delay in seconds between API calls (default: 1.0)"
    )
    args = parser.parse_args()
    run_batch(args.data_dir, args.delay)


if __name__ == "__main__":
    main()
