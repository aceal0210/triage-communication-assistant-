"""
Multi-Agent Orchestrator

Manages the triage flow through logical agent stages:
- Mode 1 (Questioning): deterministic safety check → single LLM call per turn
- Mode 2 (Finalize): deterministic safety check → 1-2 concurrent LLM calls

Design principles:
- One DeepSeek call per user turn during questioning (latency constraint)
- Deterministic safety rules always run first and always override
- All LLM outputs validated against Pydantic schemas
- Conservative defaults on any failure
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from typing import Optional

from src.llm.client import StructuredLLMClient, LLMCallError, get_structured_client
from src.orchestrator.prompts import INTAKE_TURN_SYSTEM_PROMPT, FINALIZE_SYSTEM_PROMPT
from src.orchestrator.schemas import (
    DispositionCategory,
    FinalizeOutput,
    IntakeTurnOutput,
    OrchestratorSession,
    RedFlagResult,
    SafetyFlag,
    SafetyLevel,
    StructuredIntakeState,
)
from src.orchestrator.validators import safe_finalize_default, safe_intake_turn_default
from src.safety.red_flags import check_all as check_red_flags

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

DEFAULT_MAX_TURNS = 12
DEFAULT_CONFIDENCE_THRESHOLD = 0.75
FALLBACK_QUESTIONS = [
    "Can you describe your main symptom or concern?",
    "How long have you been experiencing this?",
    "On a scale of 0 to 10, how severe is this symptom?",
    "Have you noticed anything that makes it better or worse?",
    "Are you taking any medications?",
    "Do you have any drug allergies?",
    "Is there anything else important I should know?",
]


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------

class Orchestrator:
    """Multi-agent orchestrator for phone triage.

    Stateless — all state lives in OrchestratorSession.
    """

    def __init__(self, llm_client: StructuredLLMClient | None = None) -> None:
        self._llm = llm_client or get_structured_client()

    # ------------------------------------------------------------------ #
    # Mode 1: Questioning turn
    # ------------------------------------------------------------------ #

    async def process_turn(
        self,
        session: OrchestratorSession,
        caller_utterance: str,
    ) -> dict:
        """Process one caller turn during the questioning loop.

        Flow:
        1. Run deterministic red-flag rules on utterance + state.
        2. If triggered → immediate escalation (no LLM call).
        3. Otherwise → single LLM call (IntakeTurnOutput).
        4. Update session state.
        5. Check stop conditions.

        Args:
            session: Current orchestrator session.
            caller_utterance: Raw STT text from the caller.

        Returns:
            Dict with keys:
            - "action": "escalate" | "ask" | "finalize"
            - "message": text to speak to caller
            - "red_flag_result": RedFlagResult (if escalation)
            - "intake_output": IntakeTurnOutput (if ask/finalize)
            - "finalize_output": FinalizeOutput (if finalize)
        """
        correlation_id = str(uuid.uuid4())[:8]
        t0 = time.monotonic()

        # Record the turn
        session.conversation.append({"role": "user", "content": caller_utterance})
        session.turn_count += 1

        session.audit_trace.add_entry(
            step="turn_start",
            agent="orchestrator",
            input_summary=f"Turn {session.turn_count}: {_redact(caller_utterance, 80)}",
            correlation_id=correlation_id,
        )

        # Step 1: Deterministic red-flag check
        red_flag_result = check_red_flags(
            utterance=caller_utterance,
            chief_complaint=session.intake_state.chief_complaint,
            red_flags_reported=session.intake_state.red_flags_reported,
            symptom_severity=session.intake_state.symptom_severity,
            confusion_score=session.intake_state.confusion_or_poor_historian_score,
        )

        if red_flag_result.triggered:
            logger.warning(
                f"[ORCH:{correlation_id}] Deterministic red flag triggered: "
                f"{red_flag_result.matched_rules}"
            )
            session.audit_trace.add_entry(
                step="deterministic_red_flag",
                agent="safety_rules",
                output_summary=f"Triggered: {red_flag_result.matched_rules}",
                correlation_id=correlation_id,
            )
            session.audit_trace.deterministic_rules_triggered.extend(
                red_flag_result.matched_rules
            )
            session.safety_flags.append(SafetyFlag(
                source="deterministic",
                level=SafetyLevel.EMERGENT,
                flag=", ".join(red_flag_result.matched_rules),
                reason_for_audit=red_flag_result.reason_for_audit or "Red flag rule triggered",
                script_to_say=red_flag_result.script_to_say,
            ))

            # Immediate escalation — but also trigger finalize in background for SBAR
            escalation_msg = red_flag_result.script_to_say or (
                "Based on what you've described, this may require emergency care. "
                "Please call 9 1 1 or go to the nearest emergency room immediately."
            )
            session.conversation.append({"role": "assistant", "content": escalation_msg})
            session.is_finalized = True

            return {
                "action": "escalate",
                "message": escalation_msg,
                "red_flag_result": red_flag_result,
            }

        # Step 2: Build LLM messages for intake turn
        messages = self._build_intake_messages(session)

        # Step 3: Single LLM call
        try:
            intake_output = await self._llm.call(
                messages=messages,
                output_schema=IntakeTurnOutput,
                max_tokens=500,
                temperature=0.3,
                correlation_id=correlation_id,
            )
            logger.info(
                f"[ORCH:{correlation_id}] IntakeTurn: confidence={intake_output.confidence:.2f}, "
                f"next_q={intake_output.next_question[:60]}..."
            )
        except LLMCallError as e:
            logger.error(f"[ORCH:{correlation_id}] LLM call failed: {e}")
            intake_output = self._get_fallback_intake(session)
            session.audit_trace.add_entry(
                step="llm_fallback",
                agent="intake_agent",
                output_summary="Using fallback question due to LLM failure",
                correlation_id=correlation_id,
            )

        elapsed = (time.monotonic() - t0) * 1000

        # Step 4: Update session state with extracted fields
        self._apply_extracted_fields(session, intake_output)

        # Record LLM safety flags
        for flag_text in intake_output.llm_safety_flags:
            session.safety_flags.append(SafetyFlag(
                source="llm",
                level=SafetyLevel.ADVISORY,
                flag=flag_text,
                reason_for_audit=f"LLM safety flag on turn {session.turn_count}",
            ))

        # Re-check deterministic rules after state update (LLM may have extracted red flags)
        post_update_check = check_red_flags(
            utterance="",  # already checked utterance above
            chief_complaint=session.intake_state.chief_complaint,
            red_flags_reported=session.intake_state.red_flags_reported,
            symptom_severity=session.intake_state.symptom_severity,
            confusion_score=session.intake_state.confusion_or_poor_historian_score,
        )
        if post_update_check.triggered:
            logger.warning(
                f"[ORCH:{correlation_id}] Post-update red flag triggered: "
                f"{post_update_check.matched_rules}"
            )
            session.audit_trace.deterministic_rules_triggered.extend(
                post_update_check.matched_rules
            )
            escalation_msg = post_update_check.script_to_say or (
                "Based on the information gathered, this may require emergency care. "
                "Please call 9 1 1 or go to the nearest emergency room immediately."
            )
            session.conversation.append({"role": "assistant", "content": escalation_msg})
            session.is_finalized = True
            return {
                "action": "escalate",
                "message": escalation_msg,
                "red_flag_result": post_update_check,
            }

        session.audit_trace.add_entry(
            step="intake_turn_complete",
            agent="intake_agent",
            output_summary=(
                f"confidence={intake_output.confidence:.2f}, "
                f"fields_updated={list(intake_output.extracted_fields_update.keys())}, "
                f"missing={intake_output.missing_fields_prioritized[:3]}"
            ),
            duration_ms=elapsed,
            correlation_id=correlation_id,
        )

        # Step 5: Check stop conditions
        should_finalize = self._should_finalize(session, intake_output)

        if should_finalize:
            # Run finalization
            finalize_result = await self.finalize(session, correlation_id=correlation_id)
            return {
                "action": "finalize",
                "message": finalize_result.patient_summary,
                "intake_output": intake_output,
                "finalize_output": finalize_result,
            }

        # Continue questioning
        session.conversation.append({
            "role": "assistant",
            "content": intake_output.next_question,
        })

        return {
            "action": "ask",
            "message": intake_output.next_question,
            "intake_output": intake_output,
        }

    # ------------------------------------------------------------------ #
    # Mode 2: Finalize
    # ------------------------------------------------------------------ #

    async def finalize(
        self,
        session: OrchestratorSession,
        correlation_id: str | None = None,
    ) -> FinalizeOutput:
        """Run finalization: clinical reasoning + SBAR generation.

        Uses 1 LLM call. If the session was already escalated by deterministic
        rules, produces an emergency SBAR.

        Args:
            session: Current orchestrator session.
            correlation_id: Optional correlation ID for logging.

        Returns:
            FinalizeOutput with disposition, SBAR, and patient summary.
        """
        cid = correlation_id or str(uuid.uuid4())[:8]
        t0 = time.monotonic()

        session.audit_trace.add_entry(
            step="finalize_start",
            agent="orchestrator",
            correlation_id=cid,
        )

        # If deterministic rules already triggered, produce emergency output directly
        if session.audit_trace.deterministic_rules_triggered:
            logger.info(
                f"[ORCH:{cid}] Deterministic rules were triggered — "
                "producing emergency SBAR via LLM"
            )

        messages = self._build_finalize_messages(session)

        try:
            finalize_output = await self._llm.call(
                messages=messages,
                output_schema=FinalizeOutput,
                max_tokens=800,
                temperature=0.3,
                correlation_id=cid,
            )
        except LLMCallError as e:
            logger.error(f"[ORCH:{cid}] Finalize LLM call failed: {e}")
            finalize_output = safe_finalize_default()

        # Deterministic override: if red flags were triggered, force ER_NOW
        if session.audit_trace.deterministic_rules_triggered:
            if finalize_output.disposition != DispositionCategory.ER_NOW:
                logger.warning(
                    f"[ORCH:{cid}] Overriding LLM disposition "
                    f"{finalize_output.disposition} → ER_NOW (deterministic rules)"
                )
                finalize_output.disposition = DispositionCategory.ER_NOW
                finalize_output.disposition_reasoning = (
                    f"Deterministic safety rules triggered: "
                    f"{', '.join(session.audit_trace.deterministic_rules_triggered)}. "
                    f"Original LLM reasoning: {finalize_output.disposition_reasoning}"
                )

        elapsed = (time.monotonic() - t0) * 1000

        session.is_finalized = True
        session.finalize_output = finalize_output
        session.audit_trace.final_disposition = finalize_output.disposition

        session.audit_trace.add_entry(
            step="finalize_complete",
            agent="clinical_reasoning",
            output_summary=(
                f"disposition={finalize_output.disposition.value}, "
                f"reasoning={finalize_output.disposition_reasoning[:80]}"
            ),
            duration_ms=elapsed,
            correlation_id=cid,
        )

        return finalize_output

    # ------------------------------------------------------------------ #
    # Message builders
    # ------------------------------------------------------------------ #

    def _build_intake_messages(self, session: OrchestratorSession) -> list[dict]:
        """Build the message list for an intake turn LLM call."""
        messages: list[dict] = [
            {"role": "system", "content": INTAKE_TURN_SYSTEM_PROMPT},
        ]

        # Add patient context
        state = session.intake_state
        context_parts = []
        if state.caller_name:
            context_parts.append(f"Name: {state.caller_name}")
        if state.caller_age is not None:
            context_parts.append(f"Age: {state.caller_age}")
        if state.caller_sex:
            context_parts.append(f"Sex: {state.caller_sex}")
        if state.chief_complaint:
            context_parts.append(f"Chief complaint: {state.chief_complaint}")

        if context_parts:
            messages.append({
                "role": "system",
                "content": f"Patient demographics: {', '.join(context_parts)}",
            })

        # Add current state summary
        state_dict = state.model_dump(exclude_none=True, exclude_defaults=True)
        if state_dict:
            messages.append({
                "role": "system",
                "content": (
                    f"Current intake state (already collected):\n"
                    f"{json.dumps(state_dict, indent=2)}"
                ),
            })

        # Turn count reminder
        messages.append({
            "role": "system",
            "content": (
                f"Turn {session.turn_count}/{session.max_turns}. "
                f"Stop early if you have enough information."
            ),
        })

        # Add conversation history (last 15 for context window)
        messages.extend(session.conversation[-15:])

        return messages

    def _build_finalize_messages(self, session: OrchestratorSession) -> list[dict]:
        """Build the message list for the finalize LLM call."""
        messages: list[dict] = [
            {"role": "system", "content": FINALIZE_SYSTEM_PROMPT},
        ]

        # Add full patient state
        state_dict = session.intake_state.model_dump(exclude_none=True)
        messages.append({
            "role": "system",
            "content": (
                f"Complete intake state:\n{json.dumps(state_dict, indent=2)}"
            ),
        })

        # Add safety flags if any
        if session.safety_flags:
            flags_text = "\n".join(
                f"- [{f.source}/{f.level.value}] {f.flag}" for f in session.safety_flags
            )
            messages.append({
                "role": "system",
                "content": f"Safety flags detected during intake:\n{flags_text}",
            })

        # Add deterministic rule triggers
        if session.audit_trace.deterministic_rules_triggered:
            messages.append({
                "role": "system",
                "content": (
                    f"CRITICAL: Deterministic safety rules were triggered: "
                    f"{', '.join(session.audit_trace.deterministic_rules_triggered)}. "
                    f"The disposition MUST be ER_NOW."
                ),
            })

        # Add conversation (full for finalize, up to 20)
        messages.extend(session.conversation[-20:])

        return messages

    # ------------------------------------------------------------------ #
    # Stop condition logic
    # ------------------------------------------------------------------ #

    def _should_finalize(
        self,
        session: OrchestratorSession,
        intake_output: IntakeTurnOutput,
    ) -> bool:
        """Determine whether to stop questioning and finalize.

        Stop if:
        - LLM confidence >= threshold
        - Max turns reached
        - No more missing fields

        Args:
            session: Current session.
            intake_output: Latest intake turn output.

        Returns:
            True if should finalize.
        """
        # Confidence threshold
        if intake_output.confidence >= session.confidence_threshold:
            logger.info(
                f"[ORCH] Finalizing: confidence {intake_output.confidence:.2f} "
                f">= threshold {session.confidence_threshold}"
            )
            return True

        # Max turns
        if session.turn_count >= session.max_turns:
            logger.info(f"[ORCH] Finalizing: max turns ({session.max_turns}) reached")
            return True

        # No missing fields
        if not intake_output.missing_fields_prioritized:
            logger.info("[ORCH] Finalizing: no missing fields reported by LLM")
            return True

        return False

    # ------------------------------------------------------------------ #
    # Fallback helpers
    # ------------------------------------------------------------------ #

    def _get_fallback_intake(self, session: OrchestratorSession) -> IntakeTurnOutput:
        """Get a fallback IntakeTurnOutput when the LLM fails."""
        idx = min(session.turn_count - 1, len(FALLBACK_QUESTIONS) - 1)
        question = FALLBACK_QUESTIONS[idx]
        return safe_intake_turn_default(fallback_question=question)

    def _apply_extracted_fields(
        self,
        session: OrchestratorSession,
        intake_output: IntakeTurnOutput,
    ) -> None:
        """Apply extracted field updates to the session intake state."""
        updates = intake_output.extracted_fields_update
        if not updates:
            return

        state = session.intake_state
        field_names = set(StructuredIntakeState.model_fields.keys())

        for key, value in updates.items():
            if key not in field_names:
                logger.warning(f"[ORCH] Ignoring unknown field from LLM: {key}")
                continue
            try:
                setattr(state, key, value)
            except (ValueError, TypeError) as e:
                logger.warning(f"[ORCH] Failed to set field {key}={value}: {e}")


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _redact(text: str, max_len: int = 100) -> str:
    """Redact/truncate text for logging."""
    if len(text) <= max_len:
        return text
    return text[:max_len] + "..."


# Singleton
_orchestrator: Orchestrator | None = None


def get_orchestrator() -> Orchestrator:
    """Get or create the singleton Orchestrator."""
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = Orchestrator()
    return _orchestrator
