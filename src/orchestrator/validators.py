"""
JSON Validators

Utilities for validating LLM outputs against orchestrator schemas,
and for building validated objects with safe defaults when needed.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Optional, Type, TypeVar

from pydantic import BaseModel, ValidationError

from src.orchestrator.schemas import IntakeTurnOutput, FinalizeOutput

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


def extract_json(raw: str) -> Optional[dict]:
    """Extract a JSON object from raw LLM text output.

    Handles:
    - Clean JSON
    - Markdown fenced JSON (```json ... ```)
    - JSON embedded in surrounding text

    Args:
        raw: Raw string output from the LLM.

    Returns:
        Parsed dict, or None if no valid JSON found.
    """
    if not raw or not raw.strip():
        return None

    text = raw.strip()

    # Strip markdown fences
    if text.startswith("```"):
        text = re.sub(r"^```[a-z]*\n?", "", text)
        text = re.sub(r"\n?```$", "", text)
        text = text.strip()

    # Try direct parse first
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Find largest JSON object
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass

    return None


def validate_against_schema(
    data: dict,
    schema: Type[T],
) -> tuple[Optional[T], Optional[str]]:
    """Validate a dict against a Pydantic schema.

    Args:
        data: Parsed JSON dict.
        schema: Pydantic model class.

    Returns:
        Tuple of (validated_object, error_message).
        If valid, error_message is None.
    """
    try:
        obj = schema.model_validate(data)
        return obj, None
    except ValidationError as e:
        return None, str(e)


def parse_and_validate(
    raw: str,
    schema: Type[T],
) -> tuple[Optional[T], Optional[str]]:
    """Extract JSON from raw text and validate against schema.

    Args:
        raw: Raw LLM output.
        schema: Pydantic model class.

    Returns:
        Tuple of (validated_object, error_string).
    """
    data = extract_json(raw)
    if data is None:
        return None, "No valid JSON found in LLM output"
    return validate_against_schema(data, schema)


def safe_intake_turn_default(fallback_question: str = "Can you tell me more about what you're experiencing?") -> IntakeTurnOutput:
    """Return a safe default IntakeTurnOutput for when LLM fails.

    Args:
        fallback_question: Question to ask the caller.

    Returns:
        IntakeTurnOutput with conservative defaults.
    """
    return IntakeTurnOutput(
        extracted_fields_update={},
        missing_fields_prioritized=["chief_complaint", "symptom_severity", "onset_time"],
        next_question=fallback_question,
        llm_safety_flags=[],
        confidence=0.0,
    )


def safe_finalize_default() -> FinalizeOutput:
    """Return a safe default FinalizeOutput for when LLM fails.

    Returns:
        FinalizeOutput with HUMAN_REVIEW disposition.
    """
    from src.orchestrator.schemas import DispositionCategory

    return FinalizeOutput(
        disposition=DispositionCategory.HUMAN_REVIEW,
        disposition_reasoning="Unable to complete automated clinical reasoning. Escalating for human review.",
        safety_net_instructions=(
            "If your symptoms worsen or you feel unsafe at any time, "
            "please call 9 1 1 or go to the nearest emergency room."
        ),
        sbar_report=(
            "S: Patient completed phone triage intake. Automated reasoning unavailable.\n"
            "B: See conversation transcript for details.\n"
            "A: Unable to complete automated assessment. Manual review required.\n"
            "R: Human clinician review recommended."
        ),
        patient_summary=(
            "Thank you for providing that information. "
            "A nurse will review your case and contact you soon. "
            "If your symptoms worsen, please go to the emergency room or call 9 1 1."
        ),
        llm_safety_flags=["Automated reasoning failed — manual review required"],
    )
