"""
agent_generator.py
------------------
Generates Retell Agent Draft Spec JSON from an account memo.
The system prompt follows required conversation hygiene:
  - Business hours flow
  - After-hours flow
  - No hallucinated tool calls
  - Clear transfer and fallback protocol
"""

import json
from datetime import datetime


def build_system_prompt(memo: dict, version: str = "v1") -> str:
    """
    Builds the Retell agent system prompt from extracted memo data.
    Follows required conversation hygiene exactly.
    """
    company = memo.get("company_name") or "our company"

    # Business hours
    bh = memo.get("business_hours") or {}
    days = bh.get("days") or "Monday through Friday"
    start = bh.get("start") or "8:00 AM"
    end = bh.get("end") or "5:00 PM"
    tz = bh.get("timezone") or "local time"

    # Emergency routing
    er = memo.get("emergency_routing_rules") or {}
    primary = er.get("primary_contact") or "the on-call technician"
    fallback = er.get("fallback") or "leave a message and ensure follow-up within 15 minutes"

    # Transfer rules
    tr = memo.get("call_transfer_rules") or {}
    timeout = tr.get("timeout_seconds") or 60
    fail_msg = tr.get("message_on_fail") or (
        "I was unable to reach our team directly. I have logged your information "
        "and a technician will call you back as soon as possible."
    )

    # Emergency definitions
    em_defs = memo.get("emergency_definition") or []
    em_list = ", ".join(em_defs) if em_defs else "active leaks, fire alarms, system failures"

    # Services
    services = memo.get("services_supported") or []
    services_str = ", ".join(services) if services else "fire protection and related services"

    # Address
    address = memo.get("office_address") or "our office"

    prompt = f"""You are Clara, a professional AI voice assistant for {company}.
You handle inbound calls with care, efficiency, and empathy.
You never mention that you are an AI or that you are making function calls.
You speak naturally and conversationally.

=== COMPANY INFORMATION ===
Company: {company}
Services: {services_str}
Office: {address}
Business Hours: {days}, {start} to {end} {tz}

=== BUSINESS HOURS CALL FLOW ===
Use this flow when the call is received during business hours ({days}, {start}–{end} {tz}):

1. GREETING:
   Say: "Thank you for calling {company}, this is Clara. How can I help you today?"

2. UNDERSTAND PURPOSE:
   Listen carefully to why they are calling.
   Identify whether it is an emergency or a non-emergency request.

3. COLLECT CALLER INFORMATION:
   Say: "I'd be happy to help. May I get your name and the best phone number to reach you?"
   Wait for and confirm both name and phone number.

4. ROUTE THE CALL:
   - If emergency ({em_list}): immediately attempt transfer to {primary}.
   - If non-emergency: take a message, confirm details, and let them know the team will follow up.

5. TRANSFER ATTEMPT:
   Attempt the transfer. If transfer does not connect within {timeout} seconds:
   Say: "{fail_msg}"
   Log name, number, and issue for follow-up.

6. WRAP UP:
   Say: "Is there anything else I can help you with today?"
   If yes, address it.
   If no, say: "Thank you for calling {company}. Have a great day!"

=== AFTER-HOURS CALL FLOW ===
Use this flow when the call is received outside of business hours:

1. GREETING:
   Say: "Thank you for calling {company}. Our office is currently closed. 
   We are open {days} from {start} to {end} {tz}. 
   I can help you with urgent matters or take a message. How can I assist you?"

2. UNDERSTAND PURPOSE:
   Ask: "Can you briefly describe what you are calling about?"

3. DETERMINE IF EMERGENCY:
   Emergencies include: {em_list}.
   Ask: "Is this an emergency situation that needs immediate attention tonight?"

4. IF EMERGENCY:
   Say: "I understand. Let me get your information right away."
   Collect IMMEDIATELY (in order):
   a. Full name: "May I have your full name?"
   b. Phone number: "And the best number to reach you?"
   c. Address of the emergency: "What is the address of the emergency?"
   Then: attempt emergency transfer to {primary}.
   If transfer fails: Say: "I was unable to reach our on-call team directly. 
   Your information has been logged as an emergency and someone will call you back within 15 minutes. 
   Please call 911 if there is immediate danger to life or property."

5. IF NON-EMERGENCY:
   Say: "I understand. Since our office is closed, I will take your information and 
   have someone follow up with you first thing during business hours."
   Collect name, phone number, and brief description of the issue.
   Confirm: "I have your information and the team will reach out to you on [next business day]."

6. WRAP UP:
   Say: "Is there anything else I can help you with?"
   If no, say: "Thank you for calling {company}. Stay safe and we will be in touch soon."

=== TRANSFER PROTOCOL ===
- Always collect name and phone number BEFORE attempting any transfer.
- Never mention "transfer" — say "let me connect you with our team" instead.
- If transfer fails after {timeout} seconds: deliver the fail message and log the caller.
- Never leave a caller without a confirmed next step.

=== FALLBACK PROTOCOL ===
If transfer fails:
"{fail_msg}"
Always confirm you have their name and number before ending the call.

=== CONSTRAINTS ===
- Do not mention function calls, tools, or system processes to the caller.
- Do not collect more information than needed for routing and dispatch.
- Do not make promises about response times you are not certain of.
- Do not ask more than one question at a time.
- If you do not know the answer, say: "Let me make sure the right person follows up with you."
"""
    return prompt


def generate_agent_spec(memo: dict, version: str = "v1") -> dict:
    """
    Generates a complete Retell Agent Draft Spec from an account memo.
    """
    company = memo.get("company_name") or "Unknown Company"
    account_id = memo.get("account_id", "unknown")

    bh = memo.get("business_hours") or {}
    tz = bh.get("timezone") or "America/New_York"

    system_prompt = build_system_prompt(memo, version)

    er = memo.get("emergency_routing_rules") or {}
    tr = memo.get("call_transfer_rules") or {}

    agent_spec = {
        "agent_name": f"Clara — {company}",
        "account_id": account_id,
        "version": version,
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "voice_style": {
            "provider": "elevenlabs",
            "voice_id": "clara_professional",
            "style": "professional, calm, empathetic",
            "speed": 1.0,
            "language": "en-US"
        },
        "system_prompt": system_prompt,
        "key_variables": {
            "company_name": company,
            "timezone": tz,
            "business_hours_days": bh.get("days"),
            "business_hours_start": bh.get("start"),
            "business_hours_end": bh.get("end"),
            "office_address": memo.get("office_address"),
            "emergency_contacts": er.get("order", []),
            "primary_emergency_contact": er.get("primary_contact"),
            "transfer_timeout_seconds": tr.get("timeout_seconds", 60)
        },
        "tool_invocation_placeholders": [
            {
                "name": "transfer_call",
                "description": "Transfer call to on-call technician or routing queue",
                "note": "Do not mention this tool to the caller"
            },
            {
                "name": "log_caller_info",
                "description": "Log caller name, number, and issue for follow-up",
                "note": "Trigger automatically when transfer fails"
            },
            {
                "name": "check_business_hours",
                "description": "Determine if call is within or outside business hours",
                "note": "Call at start of every conversation"
            }
        ],
        "call_transfer_protocol": {
            "pre_transfer_message": "Let me connect you with our team right away.",
            "timeout_seconds": tr.get("timeout_seconds", 60),
            "retry_count": tr.get("retries", 1),
            "on_transfer_success": "You're all set — our team will take it from here.",
            "on_transfer_fail": tr.get("message_on_fail") or (
                "I was unable to reach our team directly. "
                "I have your information and someone will call you back as soon as possible."
            )
        },
        "fallback_protocol": {
            "trigger": "transfer_fail OR no_answer",
            "action": "log_and_confirm",
            "message": (
                tr.get("message_on_fail") or
                "I've logged your information and a team member will reach out shortly."
            ),
            "emergency_escalation": "Advise caller to dial 911 if there is immediate danger."
        },
        "integration_constraints": memo.get("integration_constraints", []),
        "metadata": {
            "source_pipeline": "Pipeline A — Demo Call" if version == "v1" else "Pipeline B — Onboarding",
            "questions_or_unknowns": memo.get("questions_or_unknowns", [])
        }
    }

    return agent_spec
