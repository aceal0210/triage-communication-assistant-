"""
Orchestrator Pydantic Schemas

Defines all structured data models for the multi-agent orchestration flow.
Every LLM output is validated against these schemas.
"""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class DispositionCategory(str, Enum):
    """Triage disposition levels, ordered by urgency."""
    ER_NOW = "ER_NOW"
    URGENT_CARE = "URGENT_CARE"
    SAME_DAY = "SAME_DAY"
    ROUTINE = "ROUTINE"
    SELF_CARE = "SELF_CARE"
    HUMAN_REVIEW = "HUMAN_REVIEW"


class SafetyLevel(str, Enum):
    """Severity level for safety flags."""
    EMERGENT = "EMERGENT"
    URGENT = "URGENT"
    ADVISORY = "ADVISORY"


# ---------------------------------------------------------------------------
# Structured Intake State (accumulated across turns)
# ---------------------------------------------------------------------------

class StructuredIntakeState(BaseModel):
    """Tracked fields accumulated from caller utterances across all turns."""
    caller_name: Optional[str] = None
    caller_age: Optional[int] = None
    caller_sex: Optional[str] = None
    chief_complaint: Optional[str] = None
    onset_time: Optional[str] = None
    symptom_severity: Optional[str] = None
    red_flags_reported: List[str] = Field(default_factory=list)
    relevant_history: List[str] = Field(default_factory=list)
    meds: List[str] = Field(default_factory=list)
    allergies: List[str] = Field(default_factory=list)
    pregnancy_status: Optional[str] = None
    vitals_if_known: Optional[str] = None
    confusion_or_poor_historian_score: float = Field(default=0.0, ge=0.0, le=1.0)
    language_or_comms_barriers: List[str] = Field(default_factory=list)
    location: Optional[str] = None
    notes: Optional[str] = None

    def filled_field_count(self) -> int:
        """Count how many optional fields have been filled."""
        count = 0
        for name in [
            "caller_age", "caller_sex", "chief_complaint", "onset_time",
            "symptom_severity", "pregnancy_status", "vitals_if_known", "location",
        ]:
            if getattr(self, name) is not None:
                count += 1
        for name in ["red_flags_reported", "relevant_history", "meds", "allergies"]:
            if getattr(self, name):
                count += 1
        return count


# ---------------------------------------------------------------------------
# Safety Flag (shared between deterministic + LLM)
# ---------------------------------------------------------------------------

class SafetyFlag(BaseModel):
    """A single safety concern detected by rules or LLM."""
    source: str = Field(description="'deterministic' or 'llm'")
    level: SafetyLevel
    flag: str = Field(description="Short description of the safety concern")
    reason_for_audit: str = Field(description="Why this flag was raised, for audit trail")
    script_to_say: Optional[str] = Field(
        default=None,
        description="Voice-friendly script to say to the caller if this flag triggers escalation",
    )


# ---------------------------------------------------------------------------
# LLM Output: Intake Turn (Mode 1 — one call per user turn)
# ---------------------------------------------------------------------------

class IntakeTurnOutput(BaseModel):
    """Schema for the LLM response during each questioning turn.

    The LLM MUST return valid JSON matching this schema.
    """
    extracted_fields_update: dict = Field(
        default_factory=dict,
        description="Partial update to StructuredIntakeState fields from the caller's latest answer",
    )
    missing_fields_prioritized: List[str] = Field(
        default_factory=list,
        description="List of StructuredIntakeState field names still missing, in priority order",
    )
    next_question: str = Field(
        description="Short, voice-friendly question to ask the caller next",
    )
    llm_safety_flags: List[str] = Field(
        default_factory=list,
        description="Safety concerns detected by the LLM in this turn",
    )
    confidence: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="LLM's confidence (0-1) that enough information has been gathered to finalize",
    )


# ---------------------------------------------------------------------------
# LLM Output: Finalize (Mode 2 — clinical reasoning + SBAR)
# ---------------------------------------------------------------------------

class FinalizeOutput(BaseModel):
    """Schema for the finalization LLM response.

    Contains disposition, SBAR, safety-net instructions, and patient summary.
    """
    disposition: DispositionCategory = Field(
        description="Triage disposition category",
    )
    disposition_reasoning: str = Field(
        description="Brief reasoning for the chosen disposition",
    )
    safety_net_instructions: str = Field(
        description="Voice-friendly instructions for the caller on when to seek further care",
    )
    sbar_report: str = Field(
        description="SBAR-formatted clinical handoff report",
    )
    patient_summary: str = Field(
        description="Patient-friendly summary to speak over the phone (2-4 sentences)",
    )
    llm_safety_flags: List[str] = Field(
        default_factory=list,
        description="Any additional safety concerns detected during finalization",
    )


# ---------------------------------------------------------------------------
# Deterministic Rule Result
# ---------------------------------------------------------------------------

class RedFlagResult(BaseModel):
    """Result from the deterministic red-flag engine."""
    triggered: bool = False
    level: Optional[SafetyLevel] = None
    script_to_say: Optional[str] = None
    reason_for_audit: Optional[str] = None
    matched_rules: List[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Audit Trace (per call)
# ---------------------------------------------------------------------------

class AuditTraceEntry(BaseModel):
    """A single step in the audit trail."""
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    step: str
    agent: str
    input_summary: Optional[str] = None
    output_summary: Optional[str] = None
    duration_ms: Optional[float] = None
    correlation_id: Optional[str] = None


class AuditTrace(BaseModel):
    """Full audit trail for a call session."""
    session_id: str
    call_sid: Optional[str] = None
    entries: List[AuditTraceEntry] = Field(default_factory=list)
    final_disposition: Optional[DispositionCategory] = None
    deterministic_rules_triggered: List[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)

    def add_entry(
        self,
        step: str,
        agent: str,
        input_summary: Optional[str] = None,
        output_summary: Optional[str] = None,
        duration_ms: Optional[float] = None,
        correlation_id: Optional[str] = None,
    ) -> None:
        """Append a new audit entry."""
        self.entries.append(AuditTraceEntry(
            step=step,
            agent=agent,
            input_summary=input_summary,
            output_summary=output_summary,
            duration_ms=duration_ms,
            correlation_id=correlation_id,
        ))


# ---------------------------------------------------------------------------
# Orchestrator Session (wraps everything for one call)
# ---------------------------------------------------------------------------

class OrchestratorSession(BaseModel):
    """Orchestrator-level session state for one call."""
    session_id: str
    call_sid: Optional[str] = None
    turn_count: int = 0
    max_turns: int = 12
    confidence_threshold: float = 0.75
    intake_state: StructuredIntakeState = Field(default_factory=StructuredIntakeState)
    conversation: List[dict] = Field(default_factory=list)
    safety_flags: List[SafetyFlag] = Field(default_factory=list)
    audit_trace: AuditTrace = Field(default_factory=lambda: AuditTrace(session_id="pending"))
    is_finalized: bool = False
    finalize_output: Optional[FinalizeOutput] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

    def model_post_init(self, __context: object) -> None:
        """Sync audit trace IDs with session after construction."""
        if self.audit_trace.session_id == "pending":
            self.audit_trace.session_id = self.session_id
            self.audit_trace.call_sid = self.call_sid
