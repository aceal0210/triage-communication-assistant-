"""
Deterministic intake state for slot-filling workflow.
"""
from typing import List, Optional
from pydantic import BaseModel, Field


class IntakeState(BaseModel):
    name: Optional[str] = None
    age: Optional[int] = None
    sex: Optional[str] = None
    chief_complaint: Optional[str] = None
    onset_duration: Optional[str] = None
    red_flags: List[str] = Field(default_factory=list)
    asked_slots: List[str] = Field(default_factory=list)
    current_slot: Optional[str] = None
    completed: bool = False
