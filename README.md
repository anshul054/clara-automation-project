# Clara AI — Automation Pipeline

A zero-cost automation pipeline that converts demo and onboarding call transcripts into structured Retell Agent configurations.

---

## Architecture Overview

```
Transcript (demo or onboarding)
        │
        ▼
  scripts/pipeline_a.py          ← Demo Call → v1 Agent
        │
        ├── extract_memo()       ← Pulls structured data from transcript
        ├── generate_agent()     ← Builds Retell Agent Spec JSON
        ├── save_outputs()       ← Writes to outputs/accounts/<id>/v1/
        └── create_task()        ← Logs task to tasks.json tracker
        
  scripts/pipeline_b.py          ← Onboarding Call → v2 Agent
        │
        ├── load_v1()            ← Loads existing memo + agent spec
        ├── extract_updates()    ← Extracts changes from onboarding transcript
        ├── merge_and_patch()    ← Merges updates, preserves unrelated fields
        ├── generate_agent_v2()  ← Rebuilds Retell Agent Spec
        ├── save_outputs()       ← Writes to outputs/accounts/<id>/v2/
        └── write_changelog()    ← Produces changes.json diff
        
  scripts/run_batch.py           ← Runs all 10 files end-to-end
  dashboard/index.html           ← Simple browser dashboard to view outputs
```

---

## Folder Structure

```
clara-ai-pipeline/
├── README.md
├── .env.example                  ← Environment variable template
├── requirements.txt              ← Python dependencies
├── scripts/
│   ├── pipeline_a.py             ← Demo → v1
│   ├── pipeline_b.py             ← Onboarding → v2
│   ├── extractor.py              ← LLM extraction logic (uses free Groq API)
│   ├── agent_generator.py        ← Builds Retell Agent Spec
│   ├── storage.py                ← File I/O helpers
│   ├── task_tracker.py           ← Local task log
│   └── run_batch.py              ← Batch runner for all 10 files
├── workflows/
│   └── n8n_workflow.json         ← n8n export (importable)
├── outputs/
│   └── accounts/
│       └── <account_id>/
│           ├── v1/
│           │   ├── memo.json
│           │   └── agent_spec.json
│           └── v2/
│               ├── memo.json
│               ├── agent_spec.json
│               └── changes.json
├── changelog/
│   └── tasks.json                ← Task tracker log
├── dashboard/
│   └── index.html                ← Visual diff viewer
└── sample_data/
    ├── demo/                     ← Put demo transcripts here (.txt)
    └── onboarding/               ← Put onboarding transcripts here (.txt)
```

---

## Setup Instructions (Step by Step)

### Step 1 — Install Python

Make sure Python 3.9+ is installed:
```bash
python3 --version
```
If not installed: https://www.python.org/downloads/

---

### Step 2 — Clone or create the repo

```bash
# Option A: If you have git
git clone <your-repo-url>
cd clara-ai-pipeline

# Option B: If starting fresh
mkdir clara-ai-pipeline
cd clara-ai-pipeline
```

---

### Step 3 — Install dependencies

```bash
pip install -r requirements.txt
```

---

### Step 4 — Set up your free LLM API key (Groq — 100% Free)

1. Go to https://console.groq.com
2. Sign up for free
3. Click "API Keys" → "Create API Key"
4. Copy the key

```bash
cp .env.example .env
# Now edit .env and paste your GROQ_API_KEY
```

---

### Step 5 — Add your transcript files

```
sample_data/demo/account_001_demo.txt
sample_data/demo/account_002_demo.txt
... (5 demo files)

sample_data/onboarding/account_001_onboarding.txt
sample_data/onboarding/account_002_onboarding.txt
... (5 onboarding files)
```

File naming format: `<account_id>_demo.txt` and `<account_id>_onboarding.txt`

---

### Step 6 — Run the full batch pipeline

```bash
python scripts/run_batch.py
```

This will:
- Process all 5 demo transcripts → generate v1 outputs
- Process all 5 onboarding transcripts → generate v2 outputs + changelogs

---

### Step 7 — View outputs

```
outputs/accounts/<account_id>/v1/memo.json
outputs/accounts/<account_id>/v1/agent_spec.json
outputs/accounts/<account_id>/v2/memo.json
outputs/accounts/<account_id>/v2/agent_spec.json
outputs/accounts/<account_id>/v2/changes.json
changelog/tasks.json
```

Open the dashboard:
```bash
open dashboard/index.html
# or just double-click it in your file explorer
```

---

### Step 8 — Run individual pipelines

**Demo only (Pipeline A):**
```bash
python scripts/pipeline_a.py --transcript sample_data/demo/account_001_demo.txt --account_id account_001
```

**Onboarding only (Pipeline B):**
```bash
python scripts/pipeline_b.py --transcript sample_data/onboarding/account_001_onboarding.txt --account_id account_001
```

---

## Retell Setup

1. Create account at https://www.retell.ai (free tier)
2. Go to Dashboard → Agents → Create Agent
3. Paste the `system_prompt` from your `agent_spec.json`
4. Set voice, timezone, and variables as listed in `key_variables`
5. The pipeline outputs a complete `agent_spec.json` that matches Retell's config format

If Retell API is inaccessible on free tier, the JSON output is structured to be copy-pasted directly.

---

## n8n Setup (Optional Visual Workflow)

```bash
# Using Docker:
docker run -it --rm \
  --name n8n \
  -p 5678:5678 \
  -v ~/.n8n:/home/node/.n8n \
  n8nio/n8n

# Open browser: http://localhost:5678
# Import: workflows/n8n_workflow.json
```

---

## Zero-Cost LLM Strategy

This pipeline uses **Groq API** (free tier):
- Model: `llama3-70b-8192`
- Free tier: 14,400 requests/day, 500,000 tokens/minute
- No credit card required
- More than sufficient for 10 transcripts

---

## Known Limitations

- Groq free tier has rate limits (handled with retry logic)
- Audio transcription not included — pipeline expects `.txt` transcripts
- Retell API agent creation requires manual copy-paste on free tier
- n8n workflow triggers webhooks locally only

---

## What I Would Improve With Production Access

- Use Retell API to programmatically create/update agents
- Use Whisper API or AssemblyAI for audio transcription
- Add Supabase as persistent storage with real-time sync
- Add Slack notifications when v2 is generated
- Add confidence scoring on extracted fields
