"""
Twilio Voice Routes - Phone-based Triage Intake
Person A: Twilio <Gather> speech recognition integration with staged protocol

Updated to use multi-agent orchestrator for DYNAMIC stage.
"""
import logging
import json
from datetime import datetime
from pathlib import Path
from xml.sax import saxutils
from fastapi import APIRouter, Request, Form, HTTPException, BackgroundTasks
from fastapi.responses import Response
from typing import Optional

from src.storage.session import get_storage
from src.shared.schemas import MessageRole
from src.llm.deepseek_client import get_deepseek_client
from src.orchestrator.orchestrator import get_orchestrator
from src.orchestrator.schemas import DispositionCategory
from src.storage.memory import get_orchestrator_storage

logger = logging.getLogger(__name__)
router = APIRouter()

# Create reports directory
REPORTS_DIR = Path("reports")
REPORTS_DIR.mkdir(exist_ok=True)


async def generate_handoff_report_background(session_id: str, session_metadata: dict, conversation_history: list, triage_result):
    """
    Background task to generate and save handoff report after TwiML response is sent.
    This prevents Twilio webhook timeout by moving slow operations out of request path.
    """
    try:
        logger.info(f"[BACKGROUND] Generating handoff report for session {session_id}")
        
        deepseek = get_deepseek_client()
        handoff_report = await deepseek.generate_handoff_report(
            session_id=session_id,
            session_metadata=session_metadata,
            conversation_history=conversation_history,
            triage_result=triage_result
        )
        
        # Save reports to files
        report_json_path = REPORTS_DIR / f"{session_id}.json"
        report_txt_path = REPORTS_DIR / f"{session_id}.txt"
        
        with open(report_json_path, "w") as f:
            json.dump(handoff_report["structured"], f, indent=2)
        
        with open(report_txt_path, "w") as f:
            f.write(f"Triage Handoff Report\n")
            f.write(f"Session ID: {session_id}\n")
            f.write(f"Generated: {datetime.now().isoformat()}\n")
            f.write(f"="*80 + "\n\n")
            f.write(handoff_report["sbar"])
        
        logger.info(f"[BACKGROUND] Handoff report saved: {report_json_path}")
        
        # Update session metadata
        storage = get_storage()
        session = storage.get_session(session_id)
        if session:
            session.metadata["handoff_report_generated"] = True
            
    except Exception as report_error:
        logger.error(f"[BACKGROUND] Failed to generate handoff report: {report_error}", exc_info=True)


async def _generate_orchestrator_report_background(
    session_id: str,
    orch_session,
    session_metadata: dict,
):
    """Background task to save orchestrator audit trace and SBAR report.

    This runs AFTER the TwiML response is returned to Twilio, so it
    does not block the caller experience.
    """
    try:
        logger.info(f"[BACKGROUND] Saving orchestrator report for session {session_id}")

        # If finalize hasn't run yet (escalation path), run it now
        if not orch_session.is_finalized or orch_session.finalize_output is None:
            orchestrator = get_orchestrator()
            await orchestrator.finalize(orch_session)

        finalize = orch_session.finalize_output

        # Build structured report
        structured = {
            "patient": {
                "name": session_metadata.get("patient_name", "Unknown"),
                "age": session_metadata.get("patient_age", "Unknown"),
                "sex": session_metadata.get("patient_sex", "Unknown"),
            },
            "chief_complaint": orch_session.intake_state.chief_complaint or "Not documented",
            "disposition": {
                "level": finalize.disposition.value if finalize else "HUMAN_REVIEW",
                "reasoning": finalize.disposition_reasoning if finalize else "Report generation unavailable",
            },
            "intake_state": orch_session.intake_state.model_dump(exclude_none=True),
            "safety_flags": [f.model_dump() for f in orch_session.safety_flags],
            "audit_trace": {
                "entries": [e.model_dump(mode="json") for e in orch_session.audit_trace.entries],
                "deterministic_rules_triggered": orch_session.audit_trace.deterministic_rules_triggered,
            },
        }

        sbar_text = finalize.sbar_report if finalize else "SBAR generation unavailable."

        report_json_path = REPORTS_DIR / f"{session_id}.json"
        report_txt_path = REPORTS_DIR / f"{session_id}.txt"

        with open(report_json_path, "w") as f:
            json.dump(structured, f, indent=2, default=str)

        with open(report_txt_path, "w") as f:
            f.write(f"Triage Handoff Report (Orchestrator)\n")
            f.write(f"Session ID: {session_id}\n")
            f.write(f"Generated: {datetime.now().isoformat()}\n")
            f.write(f"{'=' * 80}\n\n")
            f.write(sbar_text)
            if finalize and finalize.safety_net_instructions:
                f.write(f"\n\nSafety-Net Instructions:\n{finalize.safety_net_instructions}")

        logger.info(f"[BACKGROUND] Orchestrator report saved: {report_json_path}")

        storage = get_storage()
        session = storage.get_session(session_id)
        if session:
            session.metadata["handoff_report_generated"] = True

    except Exception as e:
        logger.error(f"[BACKGROUND] Failed to generate orchestrator report: {e}", exc_info=True)


# Stage definitions for scripted intake
STAGE_GREETING = "GREET"
STAGE_NAME = "NAME"
STAGE_AGE = "AGE"
STAGE_SEX = "SEX"
STAGE_CHIEF_COMPLAINT = "CHIEF_COMPLAINT"
STAGE_DYNAMIC = "DYNAMIC"


def generate_twiml_say(text: str) -> str:
    """Generate TwiML <Say> with voice settings"""
    return f'<Say voice="Polly.Joanna">{text}</Say>'


def generate_twiml_gather(prompt: str, action_url: str, timeout: int = 6) -> str:
    """Generate TwiML with <Gather> for speech input"""
    escaped_prompt = saxutils.escape(prompt)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Gather input="speech" speechTimeout="auto" timeout="{timeout}" action="{action_url}" method="POST">
        <Say voice="Polly.Joanna">{escaped_prompt}</Say>
    </Gather>
    <Say voice="Polly.Joanna">Sorry, I didn't catch that. Can you please repeat your answer?</Say>
    <Redirect method="POST">{action_url}</Redirect>
</Response>"""


def generate_twiml_say_and_hangup(text: str) -> str:
    """Generate TwiML that says something and hangs up"""
    escaped_text = saxutils.escape(text)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Say voice="Polly.Joanna">{escaped_text}</Say>
    <Hangup/>
</Response>"""


@router.post("/incoming")
async def handle_incoming_call(request: Request, CallSid: str = Form(...)):
    """
    Handle incoming Twilio call - initialize session and start scripted intake
    """
    try:
        logger.info(f"[TWILIO] Incoming call: {CallSid}")
        
        storage = get_storage()
        session = storage.get_or_create_session_for_call(CallSid)
        
        # Initialize stage if not set
        if "stage" not in session.metadata:
            session.metadata["stage"] = STAGE_GREETING
        
        # Generate greeting 
        greeting = (
            "Hello, this is Astra. A clinical triage assistant. "
            "This is a decision-support tool, not a diagnostic service. "
            "If you are experiencing a life-threatening emergency, please hang up and call 9 1 1 immediately. "
            "I will be asking you a series of questions to help assess your symptoms and determine the appropriate level of care. "
        )
        
        # Store greeting as system message
        storage.add_message(session.session_id, MessageRole.SYSTEM, greeting)
        
        # Move to NAME stage and ask first question
        session.metadata["stage"] = STAGE_NAME
        first_question = "Can I please first start with your full name?"
        
        storage.add_message(session.session_id, MessageRole.ASSISTANT, first_question)
        
        # Return TwiML with greeting + gather for name
        full_prompt = greeting + first_question
        twiml = generate_twiml_gather(full_prompt, "/api/v1/voice/gather", timeout=8)
        
        logger.info(f"[TWILIO] Session {session.session_id} started for call {CallSid}")
        return Response(content=twiml, media_type="application/xml")
        
    except Exception as e:
        logger.error(f"[TWILIO] Error in incoming call: {e}", exc_info=True)
        error_twiml = generate_twiml_say_and_hangup("Sorry, we encountered a technical error. Please try again later.")
        return Response(content=error_twiml, media_type="application/xml")


@router.post("/gather")
async def handle_gather(
    request: Request,
    background_tasks: BackgroundTasks,
    CallSid: str = Form(...),
    SpeechResult: Optional[str] = Form(None)
):
    """
    Handle Twilio <Gather> results - process speech input and advance through stages
    """
    try:
        logger.info(f"[TWILIO] Gather from {CallSid}: '{SpeechResult}'")
        
        storage = get_storage()
        
        # Get session by call_sid
        if CallSid not in storage._call_index:
            logger.error(f"[TWILIO] No session found for call {CallSid}")
            twiml = generate_twiml_say_and_hangup("Sorry, your session has expired. Please call back.")
            return Response(content=twiml, media_type="application/xml")
        
        session_id = storage._call_index[CallSid]
        session = storage.get_session(session_id)
        
        if not session:
            logger.error(f"[TWILIO] Session {session_id} expired")
            twiml = generate_twiml_say_and_hangup("Sorry, your session has expired. Please call back.")
            return Response(content=twiml, media_type="application/xml")
        
        # Handle empty speech result
        if not SpeechResult or SpeechResult.strip() == "":
            logger.warning(f"[TWILIO] Empty speech result from {CallSid}")
            # Reprompt based on current stage
            stage = session.metadata.get("stage", STAGE_NAME)
            reprompt = _get_stage_question(stage)
            twiml = generate_twiml_gather(f"Sorry, I didn't hear that. {reprompt}", "/api/v1/voice/gather")
            return Response(content=twiml, media_type="application/xml")
        
        # Store patient's answer
        storage.add_message(session.session_id, MessageRole.PATIENT, SpeechResult)
        
        # Get current stage
        current_stage = session.metadata.get("stage", STAGE_NAME)
        logger.info(f"[TWILIO] Session {session_id} current stage: {current_stage}")
        
        # Process based on stage
        if current_stage == STAGE_NAME:
            # Store name
            session.metadata["patient_name"] = SpeechResult.strip()
            session.metadata["stage"] = STAGE_AGE
            next_question = "Thank you. What is your age?"
            storage.add_message(session.session_id, MessageRole.ASSISTANT, next_question)
            twiml = generate_twiml_gather(next_question, "/api/v1/voice/gather")
            return Response(content=twiml, media_type="application/xml")
        
        elif current_stage == STAGE_AGE:
            # Store age
            session.metadata["patient_age"] = SpeechResult.strip()
            session.metadata["stage"] = STAGE_SEX
            next_question = "What is your biological sex?"
            storage.add_message(session.session_id, MessageRole.ASSISTANT, next_question)
            twiml = generate_twiml_gather(next_question, "/api/v1/voice/gather")
            return Response(content=twiml, media_type="application/xml")
        
        elif current_stage == STAGE_SEX:
            # Store sex
            session.metadata["patient_sex"] = SpeechResult.strip()
            session.metadata["stage"] = STAGE_CHIEF_COMPLAINT
            next_question = "Thank you. Now, what brings you in today? Please describe your main symptom or concern."
            storage.add_message(session.session_id, MessageRole.ASSISTANT, next_question)
            twiml = generate_twiml_gather(next_question, "/api/v1/voice/gather", timeout=10)
            return Response(content=twiml, media_type="application/xml")
        
        elif current_stage == STAGE_CHIEF_COMPLAINT:
            # Store chief complaint directly from patient's response
            chief_complaint = SpeechResult.strip()
            session.metadata["chief_complaint"] = chief_complaint
            session.metadata["stage"] = STAGE_DYNAMIC
            logger.info(f"[TWILIO] Session {session_id} entering DYNAMIC stage")
            logger.info(f"[TWILIO] Chief complaint stored: '{chief_complaint}'")

            # Initialize orchestrator session for DYNAMIC stage
            orch_storage = get_orchestrator_storage()
            orch_session = orch_storage.create_session(call_sid=CallSid)
            session.metadata["orch_session_id"] = orch_session.session_id

            # Seed orchestrator state with demographics collected so far
            orch_session.intake_state.caller_name = session.metadata.get("patient_name")
            try:
                orch_session.intake_state.caller_age = int(session.metadata.get("patient_age", "0"))
            except (ValueError, TypeError):
                pass
            orch_session.intake_state.caller_sex = session.metadata.get("patient_sex")
            orch_session.intake_state.chief_complaint = chief_complaint

            # Seed conversation history so LLM has context
            for msg in session.messages:
                if msg.role != MessageRole.SYSTEM:
                    orch_session.conversation.append({
                        "role": msg.role.value,
                        "content": msg.content,
                    })

            orch_storage.save_session(orch_session)
            # Fall through to dynamic processing

        # DYNAMIC stage — multi-agent orchestrator
        if session.metadata.get("stage") == STAGE_DYNAMIC:
            orch_storage = get_orchestrator_storage()
            orch_session_id = session.metadata.get("orch_session_id")

            if not orch_session_id:
                logger.error(f"[TWILIO] No orchestrator session for {session_id}")
                twiml = generate_twiml_say_and_hangup(
                    "Sorry, your session could not be found. Please call back."
                )
                return Response(content=twiml, media_type="application/xml")

            orch_session = orch_storage.load_session(orch_session_id)
            if not orch_session:
                logger.error(f"[TWILIO] Orchestrator session {orch_session_id} expired")
                twiml = generate_twiml_say_and_hangup(
                    "Sorry, your session has expired. Please call back."
                )
                return Response(content=twiml, media_type="application/xml")

            # Run orchestrator turn
            orchestrator = get_orchestrator()
            result = await orchestrator.process_turn(orch_session, SpeechResult.strip())
            orch_storage.save_session(orch_session)

            action = result["action"]
            spoken_message = result["message"]

            # Also log to legacy session for report generation
            storage.add_message(session.session_id, MessageRole.PATIENT, SpeechResult.strip())

            if action == "escalate":
                logger.info(f"[TWILIO] Deterministic escalation for session {session_id}")
                storage.add_message(session.session_id, MessageRole.ASSISTANT, spoken_message)
                storage.finalize_session(session.session_id)

                # Schedule background finalization for SBAR report
                background_tasks.add_task(
                    _generate_orchestrator_report_background,
                    session_id=session_id,
                    orch_session=orch_session,
                    session_metadata=session.metadata.copy(),
                )

                twiml = generate_twiml_say_and_hangup(spoken_message)
                return Response(content=twiml, media_type="application/xml")

            elif action == "finalize":
                logger.info(f"[TWILIO] Finalizing session {session_id}")
                storage.add_message(session.session_id, MessageRole.ASSISTANT, spoken_message)
                storage.finalize_session(session.session_id)

                # Save report in background
                background_tasks.add_task(
                    _generate_orchestrator_report_background,
                    session_id=session_id,
                    orch_session=orch_session,
                    session_metadata=session.metadata.copy(),
                )

                twiml = generate_twiml_say_and_hangup(spoken_message)
                return Response(content=twiml, media_type="application/xml")

            else:
                # action == "ask" — continue with next question
                storage.add_message(session.session_id, MessageRole.ASSISTANT, spoken_message)
                twiml = generate_twiml_gather(spoken_message, "/api/v1/voice/gather", timeout=8)
                return Response(content=twiml, media_type="application/xml")
        
        # Should not reach here
        logger.error(f"[TWILIO] Unexpected state for session {session_id}")
        twiml = generate_twiml_say_and_hangup("Thank you for answering our questions. All information has been securely recorded and will be passed on to a nurse for review. A nurse will contact you promptly. If your symptoms worsen, please go to the emergency room or call emergency services.")
        return Response(content=twiml, media_type="application/xml")
        
    except Exception as e:
        logger.error(f"[TWILIO] Error in gather: {e}", exc_info=True)
        error_twiml = generate_twiml_say_and_hangup("Sorry, we encountered an error. Please try again later.")
        return Response(content=error_twiml, media_type="application/xml")


def _get_stage_question(stage: str) -> str:
    """Get the question for a given stage"""
    questions = {
        STAGE_NAME: "What is your full name?",
        STAGE_AGE: "What is your age?",
        STAGE_SEX: "What is your biological sex? Please say male, female, or prefer not to say.",
        STAGE_CHIEF_COMPLAINT: "What brings you in today? Please describe your main symptom or concern.",
        STAGE_DYNAMIC: "Can you tell me more about your symptoms?"
    }
    return questions.get(stage, "Can you tell me more?")


@router.get("/reports/{session_id}")
async def get_report(session_id: str):
    """
    Retrieve handoff report for a completed triage session
    Returns both SBAR text and structured JSON
    """
    try:
        report_json_path = REPORTS_DIR / f"{session_id}.json"
        report_txt_path = REPORTS_DIR / f"{session_id}.txt"
        
        if not report_json_path.exists():
            raise HTTPException(
                status_code=404,
                detail=f"Report not found for session {session_id}"
            )
        
        with open(report_json_path, "r") as f:
            structured_data = json.load(f)
        
        sbar_text = ""
        if report_txt_path.exists():
            with open(report_txt_path, "r") as f:
                sbar_text = f.read()
        
        return {
            "session_id": session_id,
            "structured": structured_data,
            "sbar": sbar_text,
            "report_files": {
                "json": str(report_json_path),
                "txt": str(report_txt_path)
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[REPORTS] Error retrieving report for {session_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error retrieving report")
