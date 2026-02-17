# Nurse Triage Assistant

An AI-powered automated triage system that conducts patient intake through phone calls (Twilio Voice) or API integrations. The system guides patients through a structured medical intake conversation, captures symptoms and key information, and produces clinician-ready summaries with triage recommendations.

## Overview

Designed for hospitals, nurse triage lines (like Health Links in Winnipeg), and healthcare providers to:
- Reduce wait times and ER congestion
- Automate initial intake before clinician review  
- Provide structured, consistent patient assessments
- Generate SBAR-formatted handoff summaries for healthcare professionals

## Architecture

```
Phone Call (Twilio)  FastAPI Backend  Triage Engine  DeepSeek LLM  Clinical Summary + Disposition
```

### Key Components

- **Voice Intake:** Twilio Voice API with speech recognition and TwiML responses
- **Backend API:** FastAPI with session-based intake management
- **Triage Engine:** Rule-based and LLM-powered clinical reasoning
- **LLM Integration:** DeepSeek (deepseek-ai/DeepSeek-V3.2-Exp) for conversational flow, symptom analysis, and summary generation
- **Safety Guards:** Immediate emergency detection and escalation protocols

## Features

### Intake Protocol
1. Greeting and medical disclaimer
2. Patient information collection (name, age, sex)
3. Chief complaint capture
4. Dynamic symptom questioning based on complaint
5. Red flag detection (chest pain, breathing difficulty, severe bleeding, etc.)
6. Duration and severity assessment

### Triage Dispositions
- **SAFE:** Self-care advice appropriate
- **PCP:** Schedule with primary care physician
- **URGENT:** Urgent care or ER within hours
- **EMERGENCY:** Immediate 911/ER instruction
- **HUMAN_REVIEW:** Unclear case requiring nurse review

### Output
- **Patient Summary:** Plain-language recap of conversation
- **Clinician SBAR:** Situation-Background-Assessment-Recommendation format
- **Structured Data:** JSON session summaries with symptoms, flags, and disposition

## Tech Stack

- **Backend:** FastAPI with async/await
- **LLM:** DeepSeek V3.2 (via OpenAI-compatible API)
- **Voice:** Twilio Voice API + Speech Recognition
- **Storage:** In-memory session storage (ephemeral, no persistent PHI)
- **Development:** Python 3.11+, uvicorn, pydantic

## Quick Start

### Prerequisites
- Python 3.11+
- DeepSeek API endpoint access (OpenAI-compatible)
- (Optional) Twilio account for voice integration
- (Optional) ngrok for local webhook testing

### Installation

1. **Clone and navigate to the project:**
   ```powershell
   cd Nurse-Triage-Assistant
   ```

2. **Create and activate virtual environment:**
   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   ```

3. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```

4. **Configure environment variables:**
   Create a `.env` file in the project root (see Configuration section below)

5. **Start the server:**
   ```powershell
   python run.py
   ```
   
   Or directly with uvicorn:
   ```powershell
   uvicorn src.main:app --host 127.0.0.1 --port 8000 --reload
   ```

6. **Verify the server is running:**
   - Open http://127.0.0.1:8000 in your browser
   - Check health: http://127.0.0.1:8000/health
   - View API docs: http://127.0.0.1:8000/docs

## Configuration

### Required Environment Variables

Create a `.env` file in the project root:

```bash
# DeepSeek LLM Configuration
DEEPSEEK_BASE_URL=https://your-deepseek-endpoint/v1
DEEPSEEK_API_KEY=your-api-key-here
DEEPSEEK_MODEL=deepseek-ai/DeepSeek-V3.2-Exp
LLM_TIMEOUT=30

# Optional: Twilio Configuration (for voice integration)
TWILIO_ACCOUNT_SID=your-account-sid
TWILIO_AUTH_TOKEN=your-auth-token
TWILIO_PHONE_NUMBER=+1234567890
TWILIO_WEBHOOK_BASE_URL=https://your-ngrok-url.ngrok.io
```

### Important Notes
- **Base URL:** Must end with `/v1` (no trailing slash after)
- **Model Name:** Must be exact: `deepseek-ai/DeepSeek-V3.2-Exp`
- **Security:** Never commit `.env` or credentials to git (already in `.gitignore`)
- **Production:** Use proper secrets management (AWS Secrets Manager, Azure Key Vault, etc.)

## API Reference

### Base URL
`http://127.0.0.1:8000`

### Endpoints

#### Health Check
```
GET /health
```
Returns service status and active session count.

#### Text-Based Intake

**Base Path:** `/api/v1/intake`

- **Start Session**
  ```
  POST /api/v1/intake/start
  Body: { "channel": "text" }
  Returns: { "session_id": "uuid", "first_question": "..." }
  ```

- **Submit Answer**
  ```
  POST /api/v1/intake/{session_id}/answer
  Body: { "text": "patient response" }
  Returns: { "next_question": "...", "done": false, ... }
  ```

- **Get Summary**
  ```
  GET /api/v1/intake/{session_id}/summary
  Returns: { "patient_name": "...", "symptoms": [...], ... }
  ```

- **Finalize Session**
  ```
  POST /api/v1/intake/{session_id}/finalize
  Returns: { "patient_summary": "...", "clinician_sbar": "...", "disposition": "..." }
  ```

- **Delete Session**
  ```
  DELETE /api/v1/intake/{session_id}
  ```

#### Voice Intake (Twilio)

**Base Path:** `/api/v1/voice`

- **Incoming Call**
  ```
  POST /api/v1/voice/incoming
  Returns: TwiML response with initial greeting
  ```

- **Gather Speech Input**
  ```
  POST /api/v1/voice/gather
  Returns: TwiML response with next question or final message
  ```

All voice endpoints return `application/xml` with Twilio TwiML format.

### API Documentation

Interactive API documentation available at:
- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc

## Project Structure

```
Nurse-Triage-Assistant/
 src/
    api/              # FastAPI routes and endpoints
    llm/              # LLM client integration (DeepSeek)
    triage/           # Triage engine and rules
    twilio/           # Twilio voice integration
    shared/           # Schemas and intake state
    storage/          # Session storage management
    main.py           # FastAPI application entry point
 tests/                # Test files
 archive/              # Legacy code and experiments
 docs/                 # Documentation
 reports/              # Generated session reports
 run.py               # Server startup script
 requirements.txt     # Python dependencies
 .env                 # Environment variables (local, not in git)
 README.md            # This file
```

## Development

### Running Tests

```powershell
pytest tests/
```

### Setting Up Twilio Webhooks

1. **Start ngrok:**
   ```powershell
   ngrok http 8000
   ```

2. **Update `.env` with ngrok URL:**
   ```
   TWILIO_WEBHOOK_BASE_URL=https://abc123.ngrok.io
   ```

3. **Configure Twilio phone number:**
   - Voice webhook URL: `https://abc123.ngrok.io/api/v1/voice/incoming`
   - Method: POST

### Monitoring Sessions

Check active sessions:
```powershell
curl http://127.0.0.1:8000/health
```

View session details via API docs: http://127.0.0.1:8000/docs

## Privacy & Safety

- **No Persistent PHI:** Sessions are stored in-memory only, cleared on server restart
- **Ephemeral Storage:** No long-term patient data retention
- **Human Review Fallback:** Uncertain or high-risk cases flagged for nurse review
- **Emergency Detection:** Immediate escalation for life-threatening symptoms
- **Disclaimer:** This is a decision support tool, not a replacement for medical diagnosis

## Troubleshooting

### LLM Connection Issues

**Problem:** 404 Not Found or connection errors
- Verify `DEEPSEEK_BASE_URL` ends with `/v1`
- Check model name is exactly: `deepseek-ai/DeepSeek-V3.2-Exp`
- Confirm API key is valid

**Problem:** Timeout errors
- Increase `LLM_TIMEOUT` in `.env`
- Check network connectivity to LLM endpoint

### Twilio Issues

**Problem:** Webhook not receiving calls
- Verify ngrok is running and URL is current
- Check Twilio phone number configuration
- Ensure webhook URL includes `/api/v1/voice/incoming`

**Problem:** Speech recognition issues
- Speak clearly and wait for the beep
- Check Twilio console for transcription results

### Server Issues

**Problem:** Port already in use
- Change port in `run.py` or use: `uvicorn src.main:app --port 8001`

**Problem:** Module import errors
- Ensure you're in the project root directory
- Verify virtual environment is activated
- Run `pip install -r requirements.txt`

## Roadmap

Future enhancements:
- [ ] Multilingual support (French, other languages)
- [ ] Integration with EHR systems (HL7 FHIR)
- [ ] Persistent storage with database backend
- [ ] Advanced analytics and reporting dashboard
- [ ] Expanded symptom coverage and clinical protocols
- [ ] SMS-based intake option
- [ ] Patient callback scheduling

## Contributing

This project was developed for a hackathon focused on healthcare innovation. Contributions should prioritize patient safety, privacy compliance, and clinical accuracy.

## Team

Developed by healthcare innovation team focused on improving patient access and reducing wait times.

---

**Disclaimer:** This software is for demonstration and research purposes. It is not FDA-approved and should not be used as a substitute for professional medical advice, diagnosis, or treatment. Always seek the advice of qualified health providers with questions about medical conditions.
