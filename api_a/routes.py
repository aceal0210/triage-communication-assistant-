"""
API Routes - Intake Workflow Endpoints
Person A: Backend & LLM Integration
"""
import logging
import asyncio
import re
from fastapi import APIRouter, HTTPException, status
from typing import Optional

from shared.schemas import (
    StartIntakeRequest, StartIntakeResponse,
    AnswerRequest, AnswerResponse,
    SessionSummaryResponse,
    FinalizeRequest, FinalizeResponse,
    MessageRole, DispositionType, TriageResult, SymptomItem
)
from storage_a.session import get_storage
from LLM_a.deepseek_client import get_deepseek_client
from LLM_a.gemma_client import get_gemma_client
from shared.intake_state import IntakeState
from triage_b.engine import apply_answer as apply_rule_answer, triage_step

logger = logging.getLogger(__name__)
router = APIRouter()


def _detect_topic(text: str) -> Optional[str]:
    q = text.lower()
    if "name" in q:
        return "name"
    if "old are you" in q or "age" in q:
        return "age"
    if "sex" in q or "gender" in q:
        return "sex"
    if any(key in q for key in ["bring you", "chief complaint", "what's wrong", "what is wrong", "problem", "symptom"]):
        return "complaint"
    if "how long" in q or "duration" in q:
        return "duration"
    if "severity" in q or "scale" in q:
        return "severity"
    return None


def _is_symptom_like(text: str) -> bool:
    t = text.lower()
    keywords = [
        "pain", "ache", "hurt", "fever", "cough", "nausea", "vomit",
        "headache", "dizzy", "shortness of breath", "breathing",
        "chest", "stomach", "abdominal", "bleeding", "rash"
    ]
    return any(k in t for k in keywords)


def _normalize_sex(text: str) -> Optional[str]:
    t = text.strip().lower()
    if t in {"m", "male", "man"}:
        return "male"
    if t in {"f", "female", "woman"}:
        return "female"
    if t in {"intersex"}:
        return "intersex"
    if t in {"nonbinary", "non-binary", "nb", "other"}:
        return "other"
    if t in {"prefer not to say", "prefer not", "no"}:
        return "prefer not to say"
    return None


def _infer_user_topics(text: str) -> set[str]:
    lowered = text.lower().strip()
    topics: set[str] = set()

    # Age: explicit number that looks like age
    if re.search(r"\b(\d{1,3})\b", lowered):
        topics.add("age")

    # Sex/Gender
    if _normalize_sex(lowered):
        topics.add("sex")

    # Name: simple "i am" / "i'm" patterns with 1-3 tokens
    if re.search(r"\b(i am|i'm)\s+[a-zA-Z]{2,}(\s+[a-zA-Z]{2,}){0,2}\b", text):
        topics.add("name")

    # Duration: common time words
    if re.search(r"\b(day|days|week|weeks|month|months|hour|hours)\b", lowered):
        topics.add("duration")

    # Severity: 1-10 scale or severity words
    if re.search(r"\b([1-9]|10)\b", lowered) or any(k in lowered for k in ["mild", "moderate", "severe"]):
        topics.add("severity")

    # Complaint: symptom-like text
    if _is_symptom_like(lowered):
        topics.add("complaint")

    return topics


def _targeted_followup(messages: list) -> str:
    convo = " ".join(
        [
            (m.content if hasattr(m, "content") else m.get("content", ""))
            for m in messages
            if (m.role.value if hasattr(m, "role") else m.get("role")) in (MessageRole.USER.value, MessageRole.PATIENT.value)
        ]
    ).lower()

    assistant_history = {
        (m.get("content", "").strip().lower())
        for m in messages
        if (m.get("role") == MessageRole.ASSISTANT.value)
    }

    def _first_unasked(options: list[str]) -> Optional[str]:
        for option in options:
            if option.strip().lower() not in assistant_history:
                return option
        return None

    if "chest" in convo and "pain" in convo:
        pick = _first_unasked(
            [
                "Where exactly is the chest pain, and does it radiate to your arm, jaw, or back?",
                "How severe is the chest pain on a scale from 1 to 10?",
                "Do you have shortness of breath, sweating, nausea, or dizziness?",
                "What were you doing when it started, and does anything make it better or worse?",
            ]
        )
        if pick:
            return pick

    if "headache" in convo:
        pick = _first_unasked(
            [
                "How severe is the headache, and do you have vision changes, weakness, or numbness?",
                "Where is the headache located, and is it sudden or gradual?",
                "Do you have fever, neck stiffness, or confusion?",
            ]
        )
        if pick:
            return pick

    if "cough" in convo or "fever" in convo:
        pick = _first_unasked(
            [
                "Do you have shortness of breath, and what is your current temperature if known?",
                "Is the cough dry or productive, and what color is any phlegm?",
                "Do you have chest tightness or wheezing?",
            ]
        )
        if pick:
            return pick

    if "abdominal" in convo or "stomach" in convo or "belly" in convo:
        pick = _first_unasked(
            [
                "Where is the abdominal pain, and is it constant or comes and goes?",
                "Any nausea, vomiting, diarrhea, or blood in stool?",
                "Does eating make it better or worse?",
            ]
        )
        if pick:
            return pick

    pick = _first_unasked(
        [
            "Where is the pain located, and how severe is it on a scale from 1 to 10?",
            "When did it start, and has it been getting worse?",
            "Do you have any other symptoms like fever, shortness of breath, or dizziness?",
        ]
    )
    return pick or "Have you had this before, and do you have any medical conditions?"


def _parse_slot_answer(slot: str, user_text: str) -> tuple[Optional[object], float]:
    text = user_text.strip()
    lowered = text.lower()

    if slot == "name":
        parts = [p for p in re.split(r"\s+", text) if p]
        if 1 < len(parts) <= 3 and not _is_symptom_like(text):
            return text, 0.8
        return None, 0.2

    if slot == "age":
        match = re.search(r"\b(\d{1,3})\b", lowered)
        if match:
            age = int(match.group(1))
            if 0 <= age <= 120:
                return age, 0.9
        return None, 0.2

    if slot == "sex":
        normalized = _normalize_sex(lowered)
        if normalized:
            return normalized, 0.8
        return None, 0.2

    if slot == "chief_complaint":
        return text, 0.7

    if slot == "onset_duration":
        return text, 0.6

    return None, 0.0


def _get_next_slot(state: IntakeState) -> Optional[str]:
    if state.name is None:
        return "name"
    if state.age is None:
        return "age"
    if state.sex is None:
        return "sex"
    if state.chief_complaint is None:
        return "chief_complaint"
    if state.onset_duration is None:
        return "onset_duration"
    return None


def _intake_summary(state: IntakeState) -> dict:
    return {
        "name": state.name,
        "age": state.age,
        "sex": state.sex,
        "chief_complaint": state.chief_complaint,
        "onset_duration": state.onset_duration,
    }


def _build_symptoms_from_rule_state(rule_state) -> list[SymptomItem]:
    symptoms: list[SymptomItem] = []

    complaint = getattr(rule_state, "chief_complaint", None)
    severity = getattr(rule_state, "severity", None) or "unknown"

    if complaint:
        symptoms.append(
            SymptomItem(
                name=complaint,
                severity=severity,
                notes=f"category: {getattr(rule_state, 'symptom_category', 'unknown')}"
            )
        )
    elif getattr(rule_state, "symptom_category", None):
        symptoms.append(
            SymptomItem(
                name=getattr(rule_state, "symptom_category"),
                severity=severity,
            )
        )

    return symptoms


def _next_question_from_history(messages: list) -> str:
    answered = _answered_topics(messages)

    topic_questions = {
        "name": "May I have your name?",
        "age": "How old are you?",
        "sex": "What is your sex?",
        "complaint": "What brings you in today?",
        "duration": "How long have you been experiencing these symptoms?",
        "severity": "How severe is it on a scale from 1 to 10?",
    }

    for topic in ["name", "age", "sex", "complaint", "duration", "severity"]:
        if topic not in answered:
            return topic_questions[topic]

    return _targeted_followup(messages)


def _answered_topics(messages: list) -> set[str]:
    answered: set[str] = set()
    pending_topic: Optional[str] = None

    for msg in messages:
        role = msg.role.value if hasattr(msg, "role") else msg.get("role", "")
        content = msg.content if hasattr(msg, "content") else msg.get("content", "")

        if role == MessageRole.ASSISTANT.value:
            topic = _detect_topic(content)
            if topic:
                pending_topic = topic
        elif role in (MessageRole.USER.value, MessageRole.PATIENT.value):
            if pending_topic:
                answered.add(pending_topic)
                pending_topic = None
            answered.update(_infer_user_topics(content))

    return answered


def _apply_repetition_guard(conversation: list, question: str) -> str:
    last_assistant = next((m for m in reversed(conversation) if m.get("role") == MessageRole.ASSISTANT.value), None)
    next_topic = _detect_topic(question)
    answered_topics = _answered_topics(conversation)
    next_question = _next_question_from_history(conversation)

    assistant_history = {
        (m.get("content", "").strip().lower())
        for m in conversation
        if m.get("role") == MessageRole.ASSISTANT.value
    }
    normalized_next = question.strip().lower()

    if last_assistant and last_assistant.get("content", "").strip().lower() == normalized_next:
        return _targeted_followup(conversation)
    if normalized_next in assistant_history:
        return _targeted_followup(conversation)
    if next_topic and next_topic in answered_topics:
        return _targeted_followup(conversation)

    return question


def _update_rule_state(state, answer: str) -> None:
    low = (answer or "").strip().lower()

    if getattr(state, "age_group", None) in (None, "unknown"):
        if "child" in low:
            state.age_group = "child"
        elif "older" in low or "65" in low or "elder" in low:
            state.age_group = "older_adult"
        elif "adult" in low or re.search(r"\b(1[89]|[2-5]\d|6[0-4])\b", low):
            state.age_group = "adult"
        else:
            state.age_group = "unknown"

    if getattr(state, "chief_complaint", None) is None and _is_symptom_like(answer):
        state.chief_complaint = answer[:280]

    if getattr(state, "symptom_category", None) is None:
        if "chest" in low:
            state.symptom_category = "chest"
        elif "breath" in low or "shortness of breath" in low:
            state.symptom_category = "breathing"
        elif "stomach" in low or "abdominal" in low or "belly" in low:
            state.symptom_category = "stomach"
        elif "fever" in low or "temperature" in low:
            state.symptom_category = "fever"

    if getattr(state, "onset", None) is None:
        if "sudden" in low or "suddenly" in low or "minutes" in low:
            state.onset = "sudden"
        elif "gradual" in low or "slow" in low or "days" in low or "weeks" in low:
            state.onset = "gradual"

    if getattr(state, "severity", None) is None:
        if "sever" in low:
            state.severity = "severe"
        elif "moder" in low:
            state.severity = "moderate"
        elif "mild" in low:
            state.severity = "mild"
        else:
            match = re.search(r"\b([1-9]|10)\b", low)
            if match:
                score = int(match.group(1))
                if score >= 8:
                    state.severity = "severe"
                elif score >= 4:
                    state.severity = "moderate"
                else:
                    state.severity = "mild"

    if getattr(state, "symptom_category", None) == "chest" and getattr(state, "chest_pain_now", None) is None:
        if "chest pain" in low or "crushing" in low or "pressure" in low:
            state.chest_pain_now = True

    if getattr(state, "symptom_category", None) == "breathing" and getattr(state, "can_speak_full_sentences", None) is None:
        if "cannot" in low or "can't" in low or "struggling" in low:
            state.can_speak_full_sentences = False

    apply_rule_answer(state, answer)


@router.post("/start", response_model=StartIntakeResponse, status_code=status.HTTP_201_CREATED)
async def start_intake(request: StartIntakeRequest):
    """Start new triage session"""
    try:
        storage = get_storage()
        session = storage.create_session(initial_message=request.initial_complaint)
        
        first_question = "What brings you in today?"
        if session.triage_b_state.age_group is None:
            session.triage_b_state.age_group = "unknown"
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
    """Submit patient answer and get LLM-generated next question"""
    try:
        storage = get_storage()
        session = storage.get_session(session_id)
        
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
        
        if session.is_finalized:
            raise HTTPException(status_code=400, detail="Session already finalized")
        
        # Add user message
        storage.add_message(session.session_id, MessageRole.PATIENT, request.answer)
        session = storage.get_session(session_id)
        
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
        
        # Build conversation history for LLM
        conversation = [
            {"role": msg.role.value, "content": msg.content}
            for msg in session.messages
            if msg.role != MessageRole.SYSTEM
        ]
        
        logger.info(f"[SESSION={session_id[:8]}] Calling LLM with {len(conversation)} messages")
        
        # Update Person B rule-based state
        _update_rule_state(session.triage_b_state, request.answer)
        rule_decision = triage_step(session.triage_b_state)

        # DeepSeek handles flow + triage decision
        deepseek = get_deepseek_client()
        triage_result = await deepseek.get_triage_decision(conversation)

        if rule_decision.stop_intake:
            disposition = DispositionType[rule_decision.triage_disposition]
            triage_result = TriageResult(
                triage_disposition=disposition,
                confidence=rule_decision.confidence,
                stop_intake=True,
                next_question=None,
                red_flags=rule_decision.red_flags,
                rationale_bullets=rule_decision.rationale_bullets,
            )

        if (
            not triage_result.rationale_bullets
            or rule_decision.triage_disposition in ("PCP", "SAFE")
        ):
            triage_result.rationale_bullets = rule_decision.rationale_bullets

        if not triage_result.symptoms:
            triage_result.symptoms = _build_symptoms_from_rule_state(session.triage_b_state)

        if not triage_result.stop_intake:
            candidate_question = triage_result.next_question or rule_decision.next_question
            if candidate_question:
                candidate_question = _apply_repetition_guard(conversation, candidate_question)

                assistant_history = {
                    (m.get("content", "").strip().lower())
                    for m in conversation
                    if m.get("role") == MessageRole.ASSISTANT.value
                }
                normalized_candidate = candidate_question.strip().lower()
                if normalized_candidate in assistant_history or not normalized_candidate:
                    candidate_question = rule_decision.next_question

            triage_result.next_question = candidate_question

        logger.info(
            f"[SESSION={session_id[:8]}] LLM response: stop={triage_result.stop_intake}, next_q='"
            f"{triage_result.next_question[:50] if triage_result.next_question else None}'"
        )

        storage.set_triage_result(session.session_id, triage_result)

        patient_message = None
        if triage_result.stop_intake:
            if triage_result.patient_summary:
                patient_message = triage_result.patient_summary
            else:
                gemma = get_gemma_client()
                snippet = "\n".join([f"{msg.role.value}: {msg.content}" for msg in session.messages[-3:]])
                patient_message = await gemma.generate_patient_summary(
                    disposition=triage_result.triage_disposition.value,
                    confidence=triage_result.confidence,
                    red_flags=triage_result.red_flags,
                    rationale=triage_result.rationale_bullets,
                    conversation_snippet=snippet
                )

        if not triage_result.stop_intake and triage_result.next_question:
            storage.add_message(session.session_id, MessageRole.ASSISTANT, triage_result.next_question)
        
        return AnswerResponse(
            next_question=triage_result.next_question,
            disposition=triage_result.triage_disposition if triage_result.stop_intake else None,
            confidence=triage_result.confidence if triage_result.stop_intake else None,
            red_flags=triage_result.red_flags,
            rationale_bullets=triage_result.rationale_bullets if triage_result.stop_intake else [],
            symptoms=triage_result.symptoms if triage_result.stop_intake else [],
            continue_intake=not triage_result.stop_intake,
            message=patient_message
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in submit_answer: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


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
            symptoms=session.triage_result.symptoms if session.triage_result else [],
            rationale_bullets=session.triage_result.rationale_bullets if session.triage_result else [],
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
        
        conversation = [{"role": msg.role.value, "content": msg.content} for msg in session.messages]
        snippet = "\n".join([f"{msg.role.value}: {msg.content}" for msg in session.messages[-5:]])

        if session.triage_result.patient_summary and session.triage_result.clinician_summary:
            patient_summary = session.triage_result.patient_summary
            clinician_summary = session.triage_result.clinician_summary
        else:
            gemma = get_gemma_client()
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
            symptoms=session.triage_result.symptoms,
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
