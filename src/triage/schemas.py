from pydantic import BaseModel, Field
from typing import List, Optional, Literal, Dict, Any

Disposition = Literal["SAFE", "PCP", "URGENT", "EMERGENCY", "HUMAN_REVIEW"]

class IntakeState(BaseModel):
    age_group: Optional[str] = None  # child/adult/older_adult/unknown
    symptom_category: Optional[str] = None  # breathing/chest/injury/fever/stomach/other
    onset: Optional[str] = None  # sudden/gradual/unknown
    severity: Optional[str] = None  # mild/moderate/severe/unknown

    can_speak_full_sentences: Optional[bool] = None
    chest_pain_now: Optional[bool] = None
    fainted_or_altered: Optional[bool] = None
    heavy_bleeding: Optional[bool] = None

    fever_present: Optional[bool] = None
    dehydration_signs: Optional[bool] = None

    chief_complaint: Optional[str] = Field(default=None, max_length=280)

    def to_summary_dict(self) -> Dict[str, Any]:
        return self.model_dump()

class TriageDecision(BaseModel):
    next_question: str
    choices: Optional[List[str]] = None

    candidate_questions: Optional[List[str]] = None

    triage_disposition: Disposition = "HUMAN_REVIEW"
    confidence: float = Field(ge=0.0, le=1.0, default=0.0)
    red_flags: List[str] = Field(default_factory=list)
    rationale_bullets: List[str] = Field(default_factory=list)
    stop_intake: bool = False
