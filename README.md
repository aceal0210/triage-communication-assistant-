# EDGE CARE: Automated Phone Triage AI

## 1) Project Overview
EDGE CARE is an automated phone-style medical intake system delivered as a web application. It guides patients through a structured triage conversation, captures key intake details, and produces a clinician-ready summary. The system is designed for patients, hospitals, and nurse triage lines such as Health Links in Winnipeg. It reduces wait times, alleviates ER congestion, and removes intake bottlenecks by collecting essential information before a clinician reviews the case.

## 2) Architecture (simple text diagram)
Web UI → Backend API → Safety & Triage Engine → LLM Reasoning → Clinician Handoff Summary

Separation of responsibilities:
- Conversational intake (Gemma): patient-facing dialogue and question flow
- Clinical reasoning (DeepSeek): triage disposition and clinician summary

## 3) Core Features
- Guided patient intake chat
- Patient profile creation (name, age, sex)
- Symptom capture and clarification
- Triage disposition (self-care, PCP, urgent, emergency, human review)
- Structured clinician-ready handoff summary
- Safety guardrails and fallback to human review

## 4) Tech Stack
- Frontend: Streamlit web UI
- Backend: FastAPI
- LLMs:
  - google/gemma-3-27b-it — patient-facing intake
  - deepseek-ai/DeepSeek-V3.2-Exp — triage reasoning and decision logic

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
Configuration is loaded from .env. Keep secrets out of source control.

Required variables (high level):
- DEEPSEEK_BASE_URL
- DEEPSEEK_API_KEY
- DEEPSEEK_MODEL
- GEMMA_BASE_URL
- GEMMA_API_KEY
- GEMMA_MODEL
- LLM_TIMEOUT (seconds)

TELUS endpoint pitfalls to avoid:
- Use the exact model names: deepseek-ai/DeepSeek-V3.2-Exp and google/gemma-3-27b-it
- Ensure base_url includes /v1
- Set max_tokens as a numeric value
- Use correct headers (Authorization: Bearer <key>, Content-Type: application/json)

## 7) API Overview
Base path: /api/v1/intake

- POST /start → begin a session
- POST /{session_id}/answer → send a user response and receive the next question or final result
- GET /{session_id}/summary → clinician-ready summary
- POST /{session_id}/finalize → finalize triage decision
- GET /health → service health check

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
