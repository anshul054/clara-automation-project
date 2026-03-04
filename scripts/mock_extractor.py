"""
mock_extractor.py
-----------------
A rule-based extractor for testing WITHOUT any API key.
Uses regex and keyword matching to pull data from transcripts.
This is NOT as powerful as the LLM extractor, but lets you:
  1. Test the pipeline end-to-end immediately
  2. Verify output structure and file saving
  3. Develop without spending any money

The real extractor (extractor.py) with Groq API will give much better results.
"""

import re
import json
from datetime import datetime


def _find_pattern(text: str, patterns: list) -> str | None:
    """Try a list of regex patterns, return first match or None."""
    for pattern in patterns:
        m = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
        if m:
            return m.group(1).strip()
    return None


def _find_all_matches(text: str, patterns: list) -> list:
    """Try patterns and return all unique matches."""
    results = []
    for pattern in patterns:
        for m in re.finditer(pattern, text, re.IGNORECASE):
            val = m.group(1).strip()
            if val and val not in results:
                results.append(val)
    return results


def extract_memo_from_demo(transcript: str, account_id: str) -> dict:
    """
    Rule-based extraction from demo transcript.
    Pulls key fields using pattern matching.
    """
    print(f"  [MockExtractor] Running rule-based extraction for {account_id}")

    # Company name
    company = _find_pattern(transcript, [
        r"(?:company|business|organization)[:\s]+([A-Z][^\n,\.]+)",
        r"(?:calling about|from|for)\s+([A-Z][A-Za-z\s]+(?:Inc|LLC|Corp|Co|Solutions|Systems|Fire|Protection|Alarm|Sprinkler|Electric)[^\n,\.]*)",
        r"(?:Prospect|Client)[^:]*:\s*(.+?)(?:,|\n)",
        r"([A-Z][A-Za-z\s]+(?:Fire|Protection|Alarm|Sprinkler|Electrical|Solutions|Systems)[^\n,\.]{0,30})"
    ])

    # Business hours
    days = _find_pattern(transcript, [
        r"(Monday[^\n,\.]{0,50}(?:Friday|Saturday|Sunday))",
        r"(Mon(?:day)?[^\n,\.]{0,30}(?:Fri|Sat|Sun)(?:day)?)"
    ])
    start_time = _find_pattern(transcript, [
        r"(\d{1,2}(?::\d{2})?\s*(?:AM|am))\s*to",
        r"open\s+at\s+(\d{1,2}(?::\d{2})?\s*(?:AM|am))",
        r"from\s+(\d{1,2}(?::\d{2})?\s*(?:AM|am))"
    ])
    end_time = _find_pattern(transcript, [
        r"to\s+(\d{1,2}(?::\d{2})?\s*(?:PM|pm))",
        r"until\s+(\d{1,2}(?::\d{2})?\s*(?:PM|pm))",
        r"close\s+at\s+(\d{1,2}(?::\d{2})?\s*(?:PM|pm))"
    ])
    timezone = _find_pattern(transcript, [
        r"\b(Eastern|Central|Pacific|Mountain|EST|CST|PST|MST|ET|CT|PT)\b"
    ])

    # Address
    address = _find_pattern(transcript, [
        r"(\d+\s+[A-Z][^\n]{10,60}(?:Blvd|Ave|St|Dr|Way|Rd|Freeway|Pkwy)[^\n]{0,30})",
        r"address[:\s]+([^\n]{10,80})"
    ])

    # Services
    service_keywords = [
        "fire suppression", "fire protection", "sprinkler", "alarm monitoring",
        "fire alarm", "extinguisher", "electrical", "HVAC", "inspection"
    ]
    services = [s for s in service_keywords if re.search(s, transcript, re.IGNORECASE)]

    # Emergencies
    emergency_keywords = [
        "active.*(?:sprinkler|discharge|leak)",
        "fire alarm.*(?:triggered|won't reset|going off)",
        "carbon monoxide",
        "frozen pipe",
        "panel fault",
        "system failure",
        "active.*fire",
        "flood risk"
    ]
    emergencies = []
    for kw in emergency_keywords:
        m = re.search(kw, transcript, re.IGNORECASE)
        if m:
            emergencies.append(m.group(0).strip())

    # Integration constraints
    constraints = _find_all_matches(transcript, [
        r"never\s+(create[^\n\.]{0,80})",
        r"must not\s+([^\n\.]{0,80})",
        r"policy[:\s]+([^\n\.]{0,80})"
    ])
    constraints = [f"never {c}" if not c.startswith("never") else c for c in constraints]

    # ServiceTrade mention
    if re.search(r"ServiceTrade", transcript, re.IGNORECASE):
        for m in re.finditer(r"(never[a-zA-Z0-9 ,]+)", transcript, re.IGNORECASE):
            val = m.group(1).strip()
            if val and val not in constraints:
                constraints.append(val)
    constraints = list(set(constraints))[:5]  # Deduplicate

    # Emergency routing
    primary = _find_pattern(transcript, [
        r"(?:dispatch|on-call|first)\s+(?:line|number|contact)[:\s]+([^\n\.]{0,60})",
        r"goes to\s+(?:our\s+)?([^\n,\.]{5,50})\s+first"
    ])

    fallback = _find_pattern(transcript, [
        r"(?:fallback|if.*fails?|no answer)[:\s]+([^\n\.]{0,80})",
        r"(?:call back|callback)[^\n]{0,30}(?:within|in)\s+(\d+\s+(?:minutes?|hours?))"
    ])

    # Unknowns
    unknowns = []
    if not days:
        unknowns.append("Business hours (days) not confirmed")
    if not start_time or not end_time:
        unknowns.append("Exact business hours (start/end times) not confirmed")
    if not primary:
        unknowns.append("Primary emergency contact not specified")
    if re.search(r"haven't (decided|figured|finalized)|not (sure|decided|finalized)|need to (figure|work|decide)", transcript, re.IGNORECASE):
        unknowns.append("Some routing details mentioned as pending — to be confirmed in onboarding")

    memo = {
        "account_id": account_id,
        "company_name": company,
        "business_hours": {
            "days": days,
            "start": start_time,
            "end": end_time,
            "timezone": timezone
        },
        "office_address": address,
        "services_supported": services,
        "emergency_definition": emergencies if emergencies else None,
        "emergency_routing_rules": {
            "primary_contact": primary,
            "order": [primary] if primary else [],
            "fallback": fallback or "Log caller info and ensure follow-up"
        },
        "non_emergency_routing_rules": "Take message and follow up during business hours",
        "call_transfer_rules": {
            "timeout_seconds": None,
            "retries": None,
            "message_on_fail": "I was unable to reach our team directly. Your information has been logged and someone will call you back shortly."
        },
        "integration_constraints": constraints if constraints else [],
        "after_hours_flow_summary": "Greet caller, determine if emergency, collect name/number/address if emergency and attempt transfer. For non-emergency, collect info and confirm next-business-day follow-up.",
        "office_hours_flow_summary": "Greet caller, understand purpose, collect name and number, route or transfer based on urgency. Confirm next steps.",
        "questions_or_unknowns": unknowns,
        "notes": f"v1 extracted via rule-based mock extractor on {datetime.utcnow().date()}"
    }

    print(f"  [MockExtractor] ✓ Extracted memo (mock mode)")
    return memo


def extract_updates_from_onboarding(transcript: str, v1_memo: dict) -> dict:
    """
    Rule-based extraction of updates from onboarding transcript.
    Returns only changed/new fields.
    """
    account_id = v1_memo.get("account_id", "unknown")
    print(f"  [MockExtractor] Extracting onboarding updates for {account_id} (mock mode)")

    updates = {}

    # Check for corrected business hours
    days = _find_pattern(transcript, [
        r"(Monday[^\n,\.]{0,50}(?:Friday|Saturday|Sunday))",
    ])
    start_time = _find_pattern(transcript, [
        r"(\d{1,2}(?::\d{2})?\s*(?:AM|am))\s*to",
        r"open\s+at\s+(\d{1,2}(?::\d{2})?\s*(?:AM|am))",
    ])
    end_time = _find_pattern(transcript, [
        r"to\s+(\d{1,2}(?::\d{2})?\s*(?:PM|pm))",
    ])
    timezone = _find_pattern(transcript, [
        r"\b(Eastern|Central|Pacific|Mountain|EST|CST|PST|MST)\b"
    ])

    if days or start_time or end_time:
        bh_update = dict(v1_memo.get("business_hours") or {})
        if days: bh_update["days"] = days
        if start_time: bh_update["start"] = start_time
        if end_time: bh_update["end"] = end_time
        if timezone: bh_update["timezone"] = timezone
        updates["business_hours"] = bh_update

    # Phone numbers mentioned
    phones = re.findall(r'\d{3}-\d{3}-\d{4}', transcript)

    # Transfer timeout
    timeout = _find_pattern(transcript, [
        r"(\d+)\s+seconds?\s+(?:before|if|timeout)",
        r"(?:timeout|within|after)\s+(\d+)\s+seconds?"
    ])
    fallback_time = _find_pattern(transcript, [
        r"(?:call back|callback)[^\n]{0,20}(?:within|in)\s+(\d+)\s+minutes?"
    ])
    if timeout or fallback_time:
        updates["call_transfer_rules"] = {
            "timeout_seconds": int(timeout) if timeout else None,
            "retries": 1,
            "message_on_fail": f"Emergency dispatch notified, someone will call you back within {fallback_time or '30'} minutes."
        }

    # New constraints
    new_constraints = _find_all_matches(transcript, [
        r"never\s+([^\n\.]{10,80})",
        r"must not\s+([^\n\.]{10,80})"
    ])
    if new_constraints:
        existing = list(v1_memo.get("integration_constraints") or [])
        for c in new_constraints:
            full = f"never {c}" if not c.lower().startswith("never") else c
            if full not in existing:
                existing.append(full)
        updates["integration_constraints"] = existing

    # Routing order from phone numbers
    if len(phones) >= 2:
        updates["emergency_routing_rules"] = {
            "primary_contact": f"Primary at {phones[0]}",
            "order": [f"Contact at {p}" for p in phones[:3]],
            "fallback": f"Log emergency and notify ops. Callback within {fallback_time or '30'} minutes."
        }

    # Clear resolved unknowns
    updates["questions_or_unknowns"] = []
    updates["notes"] = f"Updated via onboarding call on {datetime.utcnow().date()}"

    print(f"  [MockExtractor] ✓ Updates extracted: {list(updates.keys())} (mock mode)")
    return updates
