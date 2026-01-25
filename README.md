# Automated Phone Triage Communication Assistant

Hackathon prototype for a **decision-support only** healthcare intake assistant.

## Purpose
- Improve clarity from patient → provider
- Support safe care routing (NOT diagnosis)
- Reduce unnecessary ER congestion
- Escalate to humans on red flags or uncertainty

## Safety
- Decision support only not a diagnosis
- Always escalates on red flags or low confidence
- Includes clear disclaimers

## Team Roles
- **QLIRIM**: Backend, FastAPI, LLM integration, sessions
- **VANCE**: Clinical logic, triage rules, safety escalation
- **ZAINAB**: Data Generation, Data Design, ML Model implementation, Research

## Tech (prototype)
- Python 3.11
- FastAPI
- Streamlit UI
- In-memory storage
- LLMs: deepseekv32 (reasoning), gemma-3-27b (communication)
