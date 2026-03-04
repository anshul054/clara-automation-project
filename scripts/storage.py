"""
storage.py
----------
Handles all file I/O for the Clara AI pipeline.
Outputs are stored as JSON files in outputs/accounts/<account_id>/<version>/
"""

import os
import json
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

OUTPUT_DIR = os.getenv("OUTPUT_DIR", "outputs/accounts")


def get_account_dir(account_id: str, version: str) -> Path:
    """Returns the output directory path for a given account and version."""
    base = Path(OUTPUT_DIR)
    path = base / account_id / version
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_memo(memo: dict, account_id: str, version: str) -> str:
    """Saves account memo JSON to the correct version directory."""
    path = get_account_dir(account_id, version) / "memo.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(memo, f, indent=2, ensure_ascii=False)
    print(f"  [Storage] ✓ Saved memo → {path}")
    return str(path)


def save_agent_spec(agent_spec: dict, account_id: str, version: str) -> str:
    """Saves Retell agent spec JSON to the correct version directory."""
    path = get_account_dir(account_id, version) / "agent_spec.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(agent_spec, f, indent=2, ensure_ascii=False)
    print(f"  [Storage] ✓ Saved agent spec → {path}")
    return str(path)


def save_changelog(changes: dict, account_id: str) -> str:
    """Saves changelog JSON to the v2 directory."""
    path = get_account_dir(account_id, "v2") / "changes.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(changes, f, indent=2, ensure_ascii=False)
    print(f"  [Storage] ✓ Saved changelog → {path}")
    return str(path)


def load_memo(account_id: str, version: str) -> dict:
    """Loads an account memo from a specific version directory."""
    path = get_account_dir(account_id, version) / "memo.json"
    if not path.exists():
        raise FileNotFoundError(
            f"No v1 memo found for account '{account_id}'. "
            f"Run Pipeline A first.\nExpected: {path}"
        )
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_agent_spec(account_id: str, version: str) -> dict:
    """Loads a Retell agent spec from a specific version directory."""
    path = get_account_dir(account_id, version) / "agent_spec.json"
    if not path.exists():
        raise FileNotFoundError(f"No agent spec found at {path}")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def read_transcript(filepath: str) -> str:
    """Reads a transcript file and returns its content as a string."""
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"Transcript not found: {filepath}")
    with open(path, "r", encoding="utf-8") as f:
        content = f.read().strip()
    if not content:
        raise ValueError(f"Transcript file is empty: {filepath}")
    print(f"  [Storage] ✓ Loaded transcript: {path.name} ({len(content)} chars)")
    return content


def list_all_accounts() -> list:
    """Returns list of all account_ids that have been processed."""
    base = Path(OUTPUT_DIR)
    if not base.exists():
        return []
    return [d.name for d in base.iterdir() if d.is_dir()]


def get_output_summary() -> dict:
    """Returns a summary dict of all processed accounts and their versions."""
    summary = {}
    for account_id in list_all_accounts():
        account_path = Path(OUTPUT_DIR) / account_id
        summary[account_id] = {
            "has_v1": (account_path / "v1" / "memo.json").exists(),
            "has_v2": (account_path / "v2" / "memo.json").exists(),
            "has_changelog": (account_path / "v2" / "changes.json").exists(),
        }
    return summary
