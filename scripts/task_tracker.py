"""
task_tracker.py
---------------
Creates and manages a local task tracker (changelog/tasks.json).
This simulates what Asana or a task tool would do.
Each pipeline run creates a logged task entry.
"""

import json
import os
from pathlib import Path
from datetime import datetime


TASKS_FILE = Path("changelog/tasks.json")


def _load_tasks() -> list:
    """Load existing tasks or return empty list."""
    TASKS_FILE.parent.mkdir(parents=True, exist_ok=True)
    if TASKS_FILE.exists():
        with open(TASKS_FILE, "r", encoding="utf-8") as f:
            try:
                return json.load(f)
            except json.JSONDecodeError:
                return []
    return []


def _save_tasks(tasks: list):
    """Save tasks to file."""
    with open(TASKS_FILE, "w", encoding="utf-8") as f:
        json.dump(tasks, f, indent=2, ensure_ascii=False)


def create_task(account_id: str, company_name: str, pipeline: str, status: str = "completed", notes: str = "") -> dict:
    """
    Creates a task entry and saves it to the tracker.
    
    Args:
        account_id: The account ID
        company_name: Company name (may be null for demo calls)
        pipeline: "Pipeline A - Demo" or "Pipeline B - Onboarding"
        status: "completed", "failed", "pending"
        notes: Any additional notes
    
    Returns:
        The created task dict
    """
    tasks = _load_tasks()

    task_id = f"TASK-{len(tasks) + 1:04d}"
    task = {
        "task_id": task_id,
        "account_id": account_id,
        "company_name": company_name or "Unknown",
        "pipeline": pipeline,
        "status": status,
        "created_at": datetime.utcnow().isoformat() + "Z",
        "notes": notes
    }

    tasks.append(task)
    _save_tasks(tasks)

    print(f"  [Tracker] ✓ Task logged: {task_id} | {account_id} | {pipeline} | {status}")
    return task


def update_task_status(account_id: str, pipeline: str, status: str, notes: str = ""):
    """Updates an existing task's status."""
    tasks = _load_tasks()
    for task in reversed(tasks):  # Most recent first
        if task["account_id"] == account_id and task["pipeline"] == pipeline:
            task["status"] = status
            task["updated_at"] = datetime.utcnow().isoformat() + "Z"
            if notes:
                task["notes"] = notes
            _save_tasks(tasks)
            print(f"  [Tracker] ✓ Task updated: {task['task_id']} → {status}")
            return task
    print(f"  [Tracker] ⚠ No task found for {account_id} / {pipeline}")
    return None


def get_all_tasks() -> list:
    """Returns all tracked tasks."""
    return _load_tasks()


def print_task_summary():
    """Prints a summary of all tasks to console."""
    tasks = _load_tasks()
    print("\n" + "="*60)
    print("TASK TRACKER SUMMARY")
    print("="*60)
    for task in tasks:
        status_icon = "✓" if task["status"] == "completed" else "✗" if task["status"] == "failed" else "⏳"
        print(f"  {status_icon} [{task['task_id']}] {task['account_id']} | {task['pipeline']} | {task['status']}")
    print("="*60 + "\n")
