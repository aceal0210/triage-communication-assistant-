"""
Shared Data Models
Person A & B: Common data structures for triage system
"""
from datetime import datetime
from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field

from src.shared.intake_state import IntakeState
from src.triage.schemas import IntakeState as IntakeStateB


class DispositionType(str, Enum):
    """Triage disposition categories"""
    SAFE = "SAFE"
    PCP = "PCP"
    URGENT = "URGENT"
    EMERGENCY = "EMERGENCY"
    HUMAN_REVIEW = "HUMAN_REVIEW"


class MessageRole(str, Enum):
    """Message roles in conversation"""
    SYSTEM = "system"
    ASSISTANT = "assistant"
    USER = "user"
    PATIENT = "user"  # Alias


class Message(BaseModel):
    """Single conversation message"""
    role: MessageRole
    content: str
    timestamp: datetime = Field(default_factory=datetime.now)


class SymptomItem(BaseModel):
    """Structured symptom summary"""
    name: str
    severity: str = "unknown"
    notes: Optional[str] = None


class TriageResult(BaseModel):
    """Triage decision from DeepSeek"""
    triage_disposition: DispositionType
    confidence: float = Field(ge=0.0, le=1.0)
    stop_intake: bool = False
    next_question: Optional[str] = None
    red_flags: List[str] = Field(default_factory=list)
    rationale_bullets: List[str] = Field(default_factory=list)
    symptoms: List[SymptomItem] = Field(default_factory=list)
    patient_summary: Optional[str] = None
    clinician_summary: Optional[str] = None


class SessionState(BaseModel):
    """Session state model"""
    session_id: str
    messages: List[Message] = Field(default_factory=list)
    triage_result: Optional[TriageResult] = None
    intake_state: IntakeState = Field(default_factory=IntakeState)
    triage_b_state: IntakeStateB = Field(default_factory=IntakeStateB)
    is_finalized: bool = False
    metadata: dict = Field(default_factory=dict)  # Holds stage, patient_name, patient_age, patient_sex, call_sid
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    expires_at: datetime


# API Request/Response Models

class StartIntakeRequest(BaseModel):
    """Request to start new intake session"""
    initial_complaint: Optional[str] = None


class StartIntakeResponse(BaseModel):
    """Response with session ID and first question"""
    session_id: str
    first_question: str


class AnswerRequest(BaseModel):
    """Patient answer submission"""
    answer: str = Field(min_length=1)


class AnswerResponse(BaseModel):
    """Response with next question or disposition"""
    next_question: Optional[str] = None
    disposition: Optional[DispositionType] = None
    confidence: Optional[float] = None
    red_flags: List[str] = Field(default_factory=list)
    rationale_bullets: List[str] = Field(default_factory=list)
    symptoms: List[SymptomItem] = Field(default_factory=list)
    continue_intake: bool = True
    message: Optional[str] = None


class SessionSummaryResponse(BaseModel):
    """Current session summary"""
    session_id: str
    message_count: int
    current_disposition: Optional[DispositionType] = None
    confidence: Optional[float] = None
    red_flags: List[str] = Field(default_factory=list)
    symptoms: List[SymptomItem] = Field(default_factory=list)
    rationale_bullets: List[str] = Field(default_factory=list)
    is_finalized: bool
    created_at: datetime
    updated_at: datetime


class FinalizeRequest(BaseModel):
    """Request to finalize session (can be empty)"""
    pass


class FinalizeResponse(BaseModel):
    """Final triage summary with patient & clinician summaries"""
    session_id: str
    disposition: DispositionType
    confidence: float
    red_flags: List[str]
    symptoms: List[SymptomItem]
    patient_summary: str
    clinician_summary: str
    rationale_bullets: List[str]
