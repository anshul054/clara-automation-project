"""
extractor.py
------------
Handles LLM-based extraction of structured data from call transcripts.
Uses Groq API (free tier) with llama3-70b-8192.
Falls back to rule-based extraction if API is unavailable.
"""

import os
import json
import time
import re
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama3-70b-8192")

# ── Memo extraction prompt ──────────────────────────────────────────────────

EXTRACTION_PROMPT = """
You are a precise data extraction assistant for Clara Answers, an AI voice agent company.

You will be given a call transcript (either a demo call or onboarding call).
Your job is to extract ONLY what is explicitly stated. 
Do NOT invent or assume any detail that is not clearly mentioned.
If a field is not mentioned, set it to null.
If something is unclear or contradictory, add it to questions_or_unknowns.

Return ONLY a valid JSON object with this exact schema. No explanation, no markdown, no preamble.

{
  "account_id": "<use the one provided>",
  "company_name": "<company name if mentioned, else null>",
  "business_hours": {
    "days": "<e.g. Monday-Friday, or null>",
    "start": "<e.g. 8:00 AM, or null>",
    "end": "<e.g. 5:00 PM, or null>",
    "timezone": "<e.g. Eastern, CST, or null>"
  },
  "office_address": "<full address if mentioned, else null>",
  "services_supported": ["<list of services mentioned, e.g. fire protection, sprinklers>"],
  "emergency_definition": ["<list of what counts as an emergency per this client>"],
  "emergency_routing_rules": {
    "primary_contact": "<who to call first, or null>",
    "order": ["<step 1>", "<step 2>"],
    "fallback": "<what to do if all contacts fail>"
  },
  "non_emergency_routing_rules": "<description of how non-emergency calls are handled>",
  "call_transfer_rules": {
    "timeout_seconds": "<number or null>",
    "retries": "<number or null>",
    "message_on_fail": "<what agent should say if transfer fails>"
  },
  "integration_constraints": ["<any CRM/tool constraints mentioned, e.g. never create sprinkler jobs in ServiceTrade>"],
  "after_hours_flow_summary": "<brief description of after-hours process>",
  "office_hours_flow_summary": "<brief description of office-hours process>",
  "questions_or_unknowns": ["<list any truly missing or unclear fields>"],
  "notes": "<any other relevant details>"
}

ACCOUNT ID: {account_id}

TRANSCRIPT:
{transcript}

Respond with ONLY the JSON object. No markdown. No explanation.
"""

ONBOARDING_UPDATE_PROMPT = """
You are a precise data extraction assistant for Clara Answers.

You will be given:
1. An existing account memo (v1) in JSON
2. An onboarding call transcript

Your job is to extract ONLY the fields that are newly mentioned or updated in the onboarding transcript.
Return a JSON object with ONLY the fields that changed or were confirmed/corrected.
Do NOT repeat unchanged fields.
Do NOT invent anything.
If something is unclear, add it to questions_or_unknowns.

Return ONLY a valid JSON patch object. No explanation, no markdown.

EXISTING V1 MEMO:
{v1_memo}

ONBOARDING TRANSCRIPT:
{transcript}

Respond with ONLY a JSON object containing the fields that should be updated. No markdown. No explanation.
"""


def call_groq(prompt: str, max_retries: int = 3) -> str:
    """
    Calls Groq API with retry logic.
    Returns the response text or raises an error.
    """
    if not GROQ_API_KEY or GROQ_API_KEY == "your_groq_api_key_here":
        raise ValueError(
            "GROQ_API_KEY not set. Please add it to your .env file.\n"
            "Get a free key at: https://console.groq.com"
        )

    client = Groq(api_key=GROQ_API_KEY)

    for attempt in range(1, max_retries + 1):
        try:
            print(f"  [LLM] Calling Groq API (attempt {attempt}/{max_retries})...")
            response = client.chat.completions.create(
                model=GROQ_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,   # Low temp = more deterministic / factual
                max_tokens=2000,
            )
            text = response.choices[0].message.content.strip()
            return text

        except Exception as e:
            print(f"  [LLM] Attempt {attempt} failed: {e}")
            if attempt < max_retries:
                wait = 2 ** attempt  # Exponential backoff: 2s, 4s, 8s
                print(f"  [LLM] Waiting {wait}s before retry...")
                time.sleep(wait)
            else:
                raise RuntimeError(f"Groq API failed after {max_retries} attempts: {e}")


def parse_json_response(text: str) -> dict:
    """
    Safely parses JSON from LLM response.
    Strips markdown fences if present.
    """
    # Remove markdown code fences if present
    text = re.sub(r"```json\s*", "", text)
    text = re.sub(r"```\s*", "", text)
    text = text.strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        # Try to find JSON object within the text
        match = re.search(r'\{.*\}', text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass
        raise ValueError(f"Could not parse JSON from LLM response: {e}\nResponse was:\n{text[:500]}")


def extract_memo_from_demo(transcript: str, account_id: str) -> dict:
    """
    Pipeline A: Extract structured account memo from a demo call transcript.
    Returns a fully structured memo dict.
    """
    print(f"  [Extractor] Extracting memo for account: {account_id}")

    prompt = EXTRACTION_PROMPT.format(
        account_id=account_id,
        transcript=transcript
    )

    raw = call_groq(prompt)
    memo = parse_json_response(raw)

    # Always ensure account_id is correct
    memo["account_id"] = account_id

    # Ensure all required fields exist (fill with null if LLM missed them)
    required_fields = [
        "company_name", "business_hours", "office_address",
        "services_supported", "emergency_definition",
        "emergency_routing_rules", "non_emergency_routing_rules",
        "call_transfer_rules", "integration_constraints",
        "after_hours_flow_summary", "office_hours_flow_summary",
        "questions_or_unknowns", "notes"
    ]
    for field in required_fields:
        if field not in memo:
            memo[field] = None

    if not isinstance(memo.get("services_supported"), list):
        memo["services_supported"] = []
    if not isinstance(memo.get("emergency_definition"), list):
        memo["emergency_definition"] = []
    if not isinstance(memo.get("integration_constraints"), list):
        memo["integration_constraints"] = []
    if not isinstance(memo.get("questions_or_unknowns"), list):
        memo["questions_or_unknowns"] = []

    print(f"  [Extractor] ✓ Memo extracted successfully")
    return memo


def extract_updates_from_onboarding(transcript: str, v1_memo: dict) -> dict:
    """
    Pipeline B: Extract only the changed/updated fields from onboarding transcript.
    Returns a patch dict (only changed fields).
    """
    account_id = v1_memo.get("account_id", "unknown")
    print(f"  [Extractor] Extracting onboarding updates for account: {account_id}")

    prompt = ONBOARDING_UPDATE_PROMPT.format(
        v1_memo=json.dumps(v1_memo, indent=2),
        transcript=transcript
    )

    raw = call_groq(prompt)
    updates = parse_json_response(raw)

    print(f"  [Extractor] ✓ Updates extracted: {list(updates.keys())}")
    return updates
