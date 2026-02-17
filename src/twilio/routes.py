"""
Twilio Voice Routes - Phone-based Triage Intake
Person A: Twilio <Gather> speech recognition integration with staged protocol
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
            session.metadata["llm_failure_count"] = 0  # Initialize failure tracking
            logger.info(f"[TWILIO] Session {session_id} entering DYNAMIC stage")
            logger.info(f"[TWILIO] Chief complaint stored: '{chief_complaint}'")
            # Fall through to dynamic processing
        
        # DYNAMIC stage - use DeepSeek for triage decisions
        if session.metadata.get("stage") == STAGE_DYNAMIC:
            # Build conversation history for LLM
            conversation = [
                {"role": msg.role.value, "content": msg.content}
                for msg in session.messages
                if msg.role != MessageRole.SYSTEM
            ]
            
            # Build patient facts including chief complaint
            patient_facts = {
                "patient_name": session.metadata.get("patient_name"),
                "patient_age": session.metadata.get("patient_age"),
                "patient_sex": session.metadata.get("patient_sex"),
                "chief_complaint": session.metadata.get("chief_complaint"),
            }
            
            logger.info(f"[TWILIO] Calling DeepSeek for triage decision, session {session_id}")
            logger.info(f"[TWILIO] Chief complaint being sent: '{patient_facts.get('chief_complaint')}'")
            
            # Check LLM failure count - use deterministic fallback if too many failures
            llm_failure_count = session.metadata.get("llm_failure_count", 0)
            
            if llm_failure_count >= 2:
                logger.warning(f"[TWILIO] LLM failure count {llm_failure_count}, using deterministic fallback")
                # Deterministic mini-flow: severity -> onset -> associated symptom -> wrap up
                fallback_questions = [
                    "On a scale of 0 to 10, how severe is your symptom?",
                    "When did this symptom start?",
                    "What is the worst part about this symptom?",
                ]
                
                # Count patient responses in dynamic stage
                dynamic_responses = len([m for m in conversation if m.get("role") == "user"])
                
                if dynamic_responses < len(fallback_questions):
                    next_question = fallback_questions[dynamic_responses]
                    storage.add_message(session.session_id, MessageRole.ASSISTANT, next_question)
                    twiml = generate_twiml_gather(next_question, "/api/v1/voice/gather")
                    return Response(content=twiml, media_type="application/xml")
                else:
                    # End with human review
                    from shared.schemas import TriageResult, DispositionType
                    triage_result = TriageResult(
                        triage_disposition=DispositionType.HUMAN_REVIEW,
                        confidence=0.7,
                        stop_intake=True,
                        next_question=None,
                        red_flags=["LLM service unavailable"],
                        rationale_bullets=[
                            "Unable to complete automated triage due to technical issues",
                            "Requires human clinician review"
                        ],
                        symptoms=[]
                    )
                    storage.set_triage_result(session.session_id, triage_result)
                    
                    summary = "Thank you for providing that information. Due to technical difficulties, I'm going to connect you with a clinician who can help you further. Please stay on the line."
                    storage.add_message(session.session_id, MessageRole.ASSISTANT, summary)
                    twiml = generate_twiml_say_and_hangup(summary)
                    return Response(content=twiml, media_type="application/xml")
            
            # Get triage decision from DeepSeek
            deepseek = get_deepseek_client()
            try:
                triage_result = await deepseek.get_triage_decision(conversation, patient_facts)
                # Reset failure count on success
                session.metadata["llm_failure_count"] = 0
            except Exception as e:
                logger.error(f"[TWILIO] DeepSeek call failed: {e}")
                # Increment failure count
                session.metadata["llm_failure_count"] = llm_failure_count + 1
                logger.warning(f"[TWILIO] LLM failure count now: {session.metadata['llm_failure_count']}")
                
                # Use fallback result
                from shared.schemas import TriageResult, DispositionType
                triage_result = TriageResult(
                    triage_disposition=DispositionType.HUMAN_REVIEW,
                    confidence=0.6,
                    stop_intake=False,
                    next_question="Can you tell me more about your symptoms?",
                    red_flags=[],
                    rationale_bullets=["Using fallback due to LLM error"],
                    symptoms=[]
                )
            
            storage.set_triage_result(session.session_id, triage_result)
            
            # Check if we should stop intake
            if triage_result.stop_intake:
                logger.info(f"[TWILIO] Stopping intake for session {session_id}: {triage_result.triage_disposition}")
                
                # ==========================================
                # CRITICAL: RESPOND-FIRST PATTERN
                # Return TwiML immediately to avoid Twilio webhook timeout (15s)
                # Move slow operations (handoff report generation) to background
                # ==========================================
                
                # Get final message from triage result (stored in next_question field when stop_intake=True)
                patient_summary = triage_result.next_question
                
                if not patient_summary or not isinstance(patient_summary, str) or len(patient_summary.strip()) == 0:
                    # Fallback if no message provided
                    logger.warning(f"[TWILIO] No final message in triage result, using fallback")
                    if triage_result.triage_disposition.value == "EMERGENCY":
                        patient_summary = "This may be a medical emergency. Please call 9 1 1 or go to the nearest emergency room immediately."
                    else:
                        patient_summary = ("Thank you for answering our questions."
                                           " All information has been securely recorded and will be passed on to a nurse for review." 
                                           " A nurse will contact you in promptly."
                                           " If your symptoms worsen, please go to the emergency room or call emergency services." 
                                           )
                
                # Sanitize final message (saxutils.escape handles XML special chars)
                logger.info(f"[TWILIO] Final message: {patient_summary[:150]}...")
                
                # Generate TwiML response FIRST
                twiml = generate_twiml_say_and_hangup(patient_summary)
                
                # Schedule background report generation AFTER response
                logger.info(f"[TWILIO] Scheduling background handoff report generation for {session_id}")
                background_tasks.add_task(
                    generate_handoff_report_background,
                    session_id=session_id,
                    session_metadata=session.metadata.copy(),
                    conversation_history=[{"role": m.role.value, "content": m.content} for m in session.messages],
                    triage_result=triage_result
                )
                
                # Finalize session
                logger.info(f"[TWILIO] Finalizing session {session_id}")
                storage.finalize_session(session.session_id)
                
                # Log response details for debugging
                logger.info(f"[TWILIO] Returning TwiML (length={len(twiml)}): {twiml[:300]}...")
                
                return Response(content=twiml, media_type="application/xml", status_code=200)
            
            # Continue with next question
            if triage_result.next_question:
                storage.add_message(session.session_id, MessageRole.ASSISTANT, triage_result.next_question)
                twiml = generate_twiml_gather(triage_result.next_question, "/api/v1/voice/gather", timeout=8)
                return Response(content=twiml, media_type="application/xml")
            else:
                # Fallback question if LLM doesn't provide one
                fallback = "Can you tell me more about your symptoms?"
                storage.add_message(session.session_id, MessageRole.ASSISTANT, fallback)
                twiml = generate_twiml_gather(fallback, "/api/v1/voice/gather")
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
