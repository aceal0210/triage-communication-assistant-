# EDGE CARE: Automated Phone Triage AI

## 1) Project Overview
EDGE CARE is an automated phone-style medical intake system that can be accessed via web application OR phone call (Twilio Voice). It guides patients through a structured triage conversation, captures key intake details, and produces a clinician-ready summary. The system is designed for patients, hospitals, and nurse triage lines such as Health Links in Winnipeg. It reduces wait times, alleviates ER congestion, and removes intake bottlenecks by collecting essential information before a clinician reviews the case.

## 2) Architecture (simple text diagram)
Web UI / Phone Call (Twilio) → Backend API → Triage Engine → DeepSeek LLM → Clinician Handoff Summary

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

**NOTE**: Gemma has been REMOVED. All LLM tasks now use DeepSeek.

## 5) Quick Start (Local)
Prerequisites:
- Python 3.11+
- A working TELUS/OpenAI-compatible endpoint for Gemma and DeepSeek

Install and run:
1) Create and activate a virtual environment
2) Install dependencies
3) Copy .env.example to .env and set your keys/URLs
4) Start the backend API
5) Launch the web UI

Example commands (PowerShell):
```powershell
python -m venv .venv
..venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn main:app --host 127.0.0.1 --port 8001 --reload
streamlit run ui\app.py
```

Open the UI at http://localhost:8501 and start a new intake session.

## 6) Configuration & Environment Variables
Configuration can be loaded from .env or set directly in the environment. Keep secrets out of source control.

**Required variables:**
```
DEEPSEEK_BASE_URL=https://your-deepseek-endpoint/v1
DEEPSEEK_API_KEY=your-api-key-here
DEEPSEEK_MODEL=deepseek-ai/DeepSeek-V3.2-Exp
LLM_TIMEOUT=30
```

**Optional variables:**
```
TWILIO_WEBHOOK_BASE_URL=https://your-ngrok-url.ngrok.io
```

**Important notes:**
- Use the exact model name: `deepseek-ai/DeepSeek-V3.2-Exp`
- Ensure base_url includes `/v1`
- Do NOT commit API keys to source control
- Gemma variables are NO LONGER NEEDED

**For production:**
- Use proper secrets management (AWS Secrets Manager, Azure Key Vault, etc.)
- Add Twilio webhook signature validation (TODO in code)
- Configure proper SSL certificates
- Set up proper logging and monitoring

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
1) Non-urgent cold → primary care
  - Start a session, enter cold symptoms, and show a PCP or self-care disposition.
2) Urgent/red-flag scenario → escalation
  - Enter chest pain or shortness of breath and show an urgent/emergency disposition.
3) Clinician summary
  - Open /summary to show structured symptoms, red flags, and a concise handoff note.

## 9) Privacy, Safety & Ethics
- No long-term storage of PHI
- Session-based, in-memory handling
- Human review fallback when uncertain or red flags are detected
- This system is decision support only and is not a medical diagnosis tool

## 10) Troubleshooting
- LLM failures (timeouts, model name mismatch, bad headers): verify base_url includes /v1, check model names, and confirm headers and numeric max_tokens
- Common UI issues (double send, enter-to-send): use the Send button or Enter in the input field once per response
- Demo verification: call GET /health and ensure POST /start returns a session_id

## 11) Team & Roles
- Person A: backend, LLM integration, triage logic
- Person B: frontend, UX, demo flow

What we would build next:
- Multilingual intake support
- Integration with hospital EHR systems
- Expanded safety rules and audit logging
