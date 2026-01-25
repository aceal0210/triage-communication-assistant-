#!/usr/bin/env python3
"""Script to recreate routes.py file"""

ROUTES_CONTENT = '''"""
API Routes - Intake Workflow Endpoints
Person A: Backend & LLM Integration
"""
import logging
import asyncio
from fastapi import APIRouter, HTTPException, status

from shared.schemas import (
    StartIntakeRequest, StartIntakeResponse,
    AnswerRequest, AnswerResponse,
    SessionSummaryResponse,
    FinalizeRequest, FinalizeResponse,
    MessageRole
)
from storage_a.session import get_storage
from LLM_a.deepseek_client import get_deepseek_client
from LLM_a.gemma_client import get_gemma_client

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/start", response_model=StartIntakeResponse, status_code=status.HTTP_201_CREATED)
async def start_intake(request: StartIntakeRequest):
    """Start new triage session"""
    try:
        storage = get_storage()
        session = storage.create_session(initial_message=request.initial_complaint)
        
        first_question = "Can you describe what brought you to contact us today?"
        storage.add_message(session.session_id, MessageRole.ASSISTANT, first_question)
        
        logger.info(f"Started session {session.session_id}")
        
        return StartIntakeResponse(
            session_id=session.session_id,
            first_question=first_question
        )
    except Exception as e:
        logger.error(f"Error starting intake: {e}")
        raise HTTPException(status_code=500, detail="Failed to start intake")


@router.post("/{session_id}/answer", response_model=AnswerResponse)
async def submit_answer(session_id: str, request: AnswerRequest):
    """Submit patient answer and get next question or disposition"""
    try:
        storage = get_storage()
        session = storage.get_session(session_id)
        
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
        
        if session.is_finalized:
            raise HTTPException(status_code=400, detail="Session already finalized")
        
        # Add patient answer
        storage.add_message(session.session_id, MessageRole.PATIENT, request.answer)
        
        # Get updated session
        session = storage.get_session(session_id)
        
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
        
        # Build conversation for LLM
        conversation = [
            {"role": msg.role.value, "content": msg.content}
            for msg in session.messages
            if msg.role != MessageRole.SYSTEM
        ]
        
        # Get triage decision from DeepSeek
        deepseek = get_deepseek_client()
        triage_result = await deepseek.get_triage_decision(conversation)
        
        # Store result
        storage.set_triage_result(session.session_id, triage_result)
        
        # Generate patient message if stopping
        patient_message = None
        if triage_result.stop_intake:
            gemma = get_gemma_client()
            snippet = "\\n".join([f"{msg.role.value}: {msg.content}" for msg in session.messages[-3:]])
            patient_message = await gemma.generate_patient_summary(
                disposition=triage_result.triage_disposition.value,
                confidence=triage_result.confidence,
                red_flags=triage_result.red_flags,
                rationale=triage_result.rationale_bullets,
                conversation_snippet=snippet
            )
        
        # Add next question if continuing
        if not triage_result.stop_intake and triage_result.next_question:
            storage.add_message(session.session_id, MessageRole.ASSISTANT, triage_result.next_question)
        
        logger.info(f"Session {session.session_id}: {triage_result.triage_disposition}, stop={triage_result.stop_intake}")
        
        return AnswerResponse(
            next_question=triage_result.next_question,
            disposition=triage_result.triage_disposition if triage_result.stop_intake else None,
            confidence=triage_result.confidence if triage_result.stop_intake else None,
            red_flags=triage_result.red_flags,
            continue_intake=not triage_result.stop_intake,
            message=patient_message
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing answer: {e}")
        raise HTTPException(status_code=500, detail="Failed to process answer")


@router.get("/{session_id}/summary", response_model=SessionSummaryResponse)
async def get_session_summary(session_id: str):
    """Get current session summary"""
    try:
        storage = get_storage()
        session = storage.get_session(session_id)
        
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
        
        return SessionSummaryResponse(
            session_id=session.session_id,
            message_count=len(session.messages),
            current_disposition=session.triage_result.triage_disposition if session.triage_result else None,
            confidence=session.triage_result.confidence if session.triage_result else None,
            red_flags=session.triage_result.red_flags if session.triage_result else [],
            is_finalized=session.is_finalized,
            created_at=session.created_at,
            updated_at=session.updated_at
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting summary: {e}")
        raise HTTPException(status_code=500, detail="Failed to get summary")


@router.post("/{session_id}/finalize", response_model=FinalizeResponse)
async def finalize_session(session_id: str, request: FinalizeRequest):
    """Finalize session and generate summaries"""
    try:
        storage = get_storage()
        session = storage.get_session(session_id)
        
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
        
        if session.is_finalized:
            raise HTTPException(status_code=400, detail="Already finalized")
        
        if not session.triage_result:
            raise HTTPException(status_code=400, detail="No triage result available")
        
        # Generate summaries
        gemma = get_gemma_client()
        
        conversation = [{"role": msg.role.value, "content": msg.content} for msg in session.messages]
        snippet = "\\n".join([f"{msg.role.value}: {msg.content}" for msg in session.messages[-5:]])
        
        patient_summary_task = gemma.generate_patient_summary(
            disposition=session.triage_result.triage_disposition.value,
            confidence=session.triage_result.confidence,
            red_flags=session.triage_result.red_flags,
            rationale=session.triage_result.rationale_bullets,
            conversation_snippet=snippet
        )
        
        clinician_summary_task = gemma.generate_clinician_summary(
            disposition=session.triage_result.triage_disposition.value,
            confidence=session.triage_result.confidence,
            red_flags=session.triage_result.red_flags,
            rationale=session.triage_result.rationale_bullets,
            conversation_history=conversation
        )
        
        patient_summary, clinician_summary = await asyncio.gather(
            patient_summary_task, clinician_summary_task
        )
        
        storage.finalize_session(session.session_id)
        
        logger.info(f"Finalized session {session.session_id}")
        
        return FinalizeResponse(
            session_id=session.session_id,
            disposition=session.triage_result.triage_disposition,
            confidence=session.triage_result.confidence,
            red_flags=session.triage_result.red_flags,
            patient_summary=patient_summary,
            clinician_summary=clinician_summary,
            rationale_bullets=session.triage_result.rationale_bullets
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error finalizing: {e}")
        raise HTTPException(status_code=500, detail="Failed to finalize")


@router.delete("/{session_id}")
async def delete_session(session_id: str):
    """Delete session (privacy)"""
    try:
        storage = get_storage()
        session = storage.get_session(session_id)
        
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
        
        logger.info(f"Delete requested for {session_id}")
        
        return {"message": "Session will expire via TTL"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting: {e}")
        raise HTTPException(status_code=500, detail="Failed to delete")
'''

# Write the file
with open('api_a/routes.py', 'w', encoding='utf-8') as f:
    f.write(ROUTES_CONTENT)

print("routes.py file created successfully")
