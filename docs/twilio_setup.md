# EDGE CARE: Automated Phone Triage AI

## 1) Project Overview
EDGE CARE is an automated phone-style medical intake system that can be accessed via web application OR phone call (Twilio Voice). It guides patients through a structured triage conversation, captures key intake details, and produces a clinician-ready summary. The system is designed for patients, hospitals, and nurse triage lines such as Health Links in Winnipeg. It reduces wait times, alleviates ER congestion, and removes intake bottlenecks by collecting essential information before a clinician reviews the case.

## 2) Architecture
```
Web UI / Phone Call (Twilio) → Backend API → Triage Engine → DeepSeek LLM → Clinician Handoff Summary
```

Key components:
- **Web intake**: Streamlit UI for text-based chat
- **Voice intake**: Twilio Voice with speech recognition
- **Clinical reasoning**: DeepSeek LLM for triage decisions, patient summaries, and clinician SBAR
- **Safety guardrails**: Immediate EMERGENCY detection and escalation

## 3) Core Features
- **Multi-channel intake**: Web chat OR phone call
- **Scripted intake protocol**:
  1. Greeting + disclaimer
  2. Patient name (spelled)
  3. Age
  4. Sex
  5. Chief complaint
  6. Dynamic questioning based on complaint
- **Triage disposition**: SAFE, PCP, URGENT, EMERGENCY, HUMAN_REVIEW
- **Patient-friendly summary**: Generated via DeepSeek
- **Clinician SBAR summary**: Situation-Background-Assessment-Recommendation format
- **Safety guardrails**: Immediate 911 instruction for life-threatening emergencies

## 4) Tech Stack
- Frontend: Streamlit web UI
- Backend: FastAPI
- LLM: DeepSeek (deepseek-ai/DeepSeek-V3.2-Exp) for all reasoning, summaries, and decisions
- Voice: Twilio Voice API with speech recognition
- Tunneling: ngrok (for local Twilio webhook testing)

**IMPORTANT**: Gemma has been REMOVED. All LLM tasks now use DeepSeek only.

## 5) Quick Start (Local)

### Prerequisites
- Python 3.11+
- A working TELUS/OpenAI-compatible endpoint for DeepSeek
- (Optional) Twilio account for phone integration
- (Optional) ngrok for local webhook testing

### Web-only Setup
1) Create and activate a virtual environment
2) Install dependencies
3) Set environment variables
4) Start the backend API
5) Launch the web UI

Example commands (PowerShell):
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Set environment variables
$env:DEEPSEEK_BASE_URL = "https://your-deepseek-endpoint/v1"
$env:DEEPSEEK_API_KEY = "your-api-key"
$env:DEEPSEEK_MODEL = "deepseek-ai/DeepSeek-V3.2-Exp"

# Start backend
.\.venv\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload

# In another terminal, start UI
streamlit run ui\app.py
```

Open the UI at http://localhost:8501 and start a new intake session.

### Twilio Voice Setup (Phone Integration)

#### 1. Install ngrok
Download from https://ngrok.com and install.

#### 2. Start Backend Server
```powershell
.\.venv\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8000
```

#### 3. Start ngrok Tunnel
In a new terminal:
```powershell
ngrok http 8000
```

You'll see output like:
```
Forwarding    https://abc123.ngrok.io -> http://localhost:8000
```

Copy the HTTPS URL (e.g., `https://abc123.ngrok.io`).

#### 4. Configure Twilio Webhook

Go to your Twilio Console → Phone Numbers → Your Number → Voice Configuration:

- **A CALL COMES IN**: Webhook
- **URL**: `https://abc123.ngrok.io/api/v1/voice/incoming`
- **HTTP**: POST

Save the configuration.

#### 5. Test with a Phone Call

Call your Twilio number. You should hear:
1. **Greeting**: "Hello, welcome to the clinical triage assistant. This is a decision-support tool, not a diagnostic service. If you are experiencing a life-threatening emergency, please hang up and call 9 1 1 immediately."
2. **Name**: "Let's start with your name. Please spell your first name, then your last name."
3. **Age**: "Thank you. What is your age?"
4. **Sex**: "What is your biological sex? Please say male, female, or prefer not to say."
5. **Chief complaint**: "Thank you. Now, what brings you in today? Please describe your main symptom or concern."
6. **Dynamic questions**: Follow-up questions based on your complaint (e.g., "How severe is the chest pain on a scale from 1 to 10?")
7. **Summary**: When triage is complete, you'll hear a patient-friendly summary and the call ends

#### 6. Retrieve Session Data

After the call, sessions are stored in memory and can be retrieved:
```powershell
# Check server is running
Invoke-WebRequest http://localhost:8000/health

# Session data is logged in the server console
# Look for lines like: "Created session abc123 for call CA1234567890"
```

To get the clinician SBAR summary, you would need to call the `/api/v1/intake/{session_id}/finalize` endpoint with the session_id from the logs.

#### Troubleshooting Twilio
- **No audio**: Check ngrok tunnel is active and URL is correct in Twilio console
- **Empty speech**: Twilio may not have detected speech - speak clearly and wait for the tone
- **Webhook errors**: Check server logs (console output) for Python errors
- **Session expired**: Sessions expire after 60 minutes (configurable in [storage_a/session.py](storage_a/session.py))
- **"Sorry, I didn't catch that"**: This is the fallback when no speech is detected - try speaking louder or more clearly

## 6) Configuration & Environment Variables
Configuration can be loaded from .env or set directly in the environment. Keep secrets out of source control.

### Required variables:
```bash
DEEPSEEK_BASE_URL=https://your-deepseek-endpoint/v1
DEEPSEEK_API_KEY=your-api-key-here
DEEPSEEK_MODEL=deepseek-ai/DeepSeek-V3.2-Exp
LLM_TIMEOUT=30
```

### Optional variables:
```bash
TWILIO_WEBHOOK_BASE_URL=https://your-ngrok-url.ngrok.io
```

### Important notes:
- Use the exact model name: `deepseek-ai/DeepSeek-V3.2-Exp`
- Ensure base_url includes `/v1`
- Do NOT commit API keys to source control
- Gemma variables are NO LONGER NEEDED

### For production:
- Use proper secrets management (AWS Secrets Manager, Azure Key Vault, etc.)
- Add Twilio webhook signature validation (marked as TODO in code)
- Configure proper SSL certificates
- Set up proper logging and monitoring
- Implement PHI data protection and retention policies

## 7) API Overview

### Text Intake (Web UI)
Base path: `/api/v1/intake`

- `POST /start` → Begin a session, returns session_id and first_question
- `POST /{session_id}/answer` → Send patient response, receive next question or disposition
- `GET /{session_id}/summary` → Get current session summary
- `POST /{session_id}/finalize` → Finalize triage and get patient + clinician summaries
- `DELETE /{session_id}` → Mark session for deletion (TTL cleanup)

### Voice Intake (Twilio)
Base path: `/api/v1/voice`

- `POST /incoming` → Twilio webhook for incoming call (initializes session, returns TwiML)
- `POST /gather` → Twilio webhook for speech recognition results (processes answer, returns TwiML)

**TwiML Response Format:**
All voice endpoints return XML (application/xml) with Twilio TwiML:
```xml
<Response>
  <Gather input="speech" speechTimeout="auto" timeout="6" action="/api/v1/voice/gather" method="POST">
    <Say voice="Polly.Joanna">Your question here</Say>
  </Gather>
  <Say>Sorry, I didn't catch that.</Say>
  <Hangup/>
</Response>
```

### Health Check
- `GET /health` → Returns service status and active session count

## 8) Demo Walkthrough (2–3 minutes)

### Scenario 1: Non-urgent cold → Primary care
1) Start a session via web UI or phone
2) Enter cold symptoms (runny nose, mild cough, 2 days)
3) Answer follow-up questions (no fever, can breathe normally)
4) **Expected disposition**: PCP or SAFE with self-care instructions

### Scenario 2: Urgent chest pain → Emergency
1) Start a session
2) Enter chest pain as chief complaint
3) Answer: severe pain (9/10), radiating to left arm, sweating, difficulty breathing
4) **Expected disposition**: EMERGENCY with immediate instruction to call 911

### Scenario 3: Clinician Summary
1) Complete a session via web UI
2) Call `GET /api/v1/intake/{session_id}/summary`
3) Then call `POST /api/v1/intake/{session_id}/finalize`
4) View the SBAR-formatted clinician summary with structured data

## 9) Privacy, Safety & Ethics
- **No long-term storage of PHI**: Sessions are in-memory and expire after 60 minutes
- **Session-based, in-memory handling**: No persistent database by default (MVP)
- **Human review fallback**: System defaults to HUMAN_REVIEW when uncertain or red flags detected
- **Non-diagnostic disclaimer**: Clearly stated at the start of every interaction
- **Emergency escalation**: Immediate 911 instruction for life-threatening presentations
- **This system is decision support only** and is NOT a medical diagnosis tool

### For Production:
- Implement HIPAA/PHIPA-compliant data handling
- Add audit logging for all patient interactions
- Implement proper consent and authorization workflows
- Add clinician review queue for HUMAN_REVIEW cases
- Implement secure data storage with encryption at rest and in transit

## 10) Troubleshooting

### LLM Issues
- **Timeouts**: Increase `LLM_TIMEOUT` env var (default 30 seconds)
- **Model name mismatch**: Verify exact model name `deepseek-ai/DeepSeek-V3.2-Exp`
- **Bad headers**: Ensure Authorization header format: `Bearer <api-key>`
- **Empty responses**: Check DeepSeek endpoint is reachable and API key is valid

### Twilio Issues
- **No webhook hits**: Check ngrok tunnel is active (`ngrok http 8000`)
- **404 errors**: Verify webhook URL in Twilio console is correct
- **Empty speech results**: Patient didn't speak or Twilio didn't detect audio
- **Call drops immediately**: Check for Python exceptions in server logs

### Common Errors
- **"python-multipart not installed"**: Run `pip install python-multipart`
- **"Session not found"**: Session may have expired (60 minute TTL)
- **Duplicate questions**: LLM may repeat - this is handled by anti-repetition logic
- **Server won't start**: Check port 8000 is not already in use

### Demo Verification
```powershell
# Health check
Invoke-WebRequest http://localhost:8000/health

# Start a session
Invoke-WebRequest http://localhost:8000/api/v1/intake/start -Method POST -ContentType "application/json" -Body '{"initial_complaint": "test"}'

# Check ngrok is working
Invoke-WebRequest https://your-ngrok-url.ngrok.io/health
```

## 11) Project Structure
```
├── main.py                    # FastAPI app entry point
├── api_a/                     # Text intake endpoints
│   └── routes.py
├── twilio_a/                  # NEW: Twilio Voice integration
│   └── routes.py              # Voice webhooks (/incoming, /gather)
├── LLM_a/                     # LLM client
│   ├── config.py              # Environment config (Gemma REMOVED)
│   └── deepseek_client.py     # NEW: Single LLM provider
├── shared/                    # Shared models
│   └── schemas.py             # SessionState with metadata field
├── storage_a/                 # Session storage
│   └── session.py             # In-memory sessions + CallSid index
├── triage_b/                  # Rule-based triage (legacy)
│   └── engine.py
└── ui/                        # Streamlit web UI
    └── app.py
```

## 12) Key Changes in This Version

### ✅ Removed Gemma Completely
- All LLM tasks now use DeepSeek
- `LLM_a/config.py` no longer requires Gemma env vars
- App boots successfully without Gemma configuration

### ✅ Refactored DeepSeek Client
New functions in `LLM_a/deepseek_client.py`:
- `get_triage_decision(conversation_history, patient_facts)` → TriageResult with next_question OR stop_intake
- `generate_patient_summary(triage_result, patient_facts, recent_snippet)` → Patient-friendly summary
- `generate_clinician_sbar(triage_result, patient_facts, conversation_history)` → SBAR-formatted clinician summary

### ✅ Added Twilio Voice Integration
New router: `twilio_a/routes.py`
- `POST /api/v1/voice/incoming` → Initialize call session with greeting
- `POST /api/v1/voice/gather` → Process speech input and advance through stages
- Scripted intake protocol: GREET → NAME → AGE → SEX → CHIEF_COMPLAINT → DYNAMIC
- Returns TwiML XML for Twilio Voice API

### ✅ Updated Data Models
- `SessionState.metadata` field added (stores: stage, patient_name, patient_age, patient_sex, call_sid)
- `SessionStorage._call_index` mapping for CallSid → session_id lookups
- `get_or_create_session_for_call(call_sid)` helper for Twilio integration

### ✅ Safety & Clinical Protocol
- Non-diagnostic disclaimer in greeting
- Life-threatening emergency detection → immediate 911 instruction
- One question at a time (voice-optimized)
- Structured SBAR output for clinician handoff
- Red flag detection built into prompts

## 13) Team & Roles
- **Person A**: Backend, LLM integration, Twilio Voice, triage logic, refactoring
- **Person B**: Frontend, UX, demo flow, rule-based triage engine

## 14) License & Disclaimer
This is a hackathon prototype for demonstration purposes. Not approved for clinical use.

**DO NOT USE FOR ACTUAL MEDICAL DECISIONS WITHOUT PROPER CLINICAL VALIDATION AND REGULATORY APPROVAL.**
