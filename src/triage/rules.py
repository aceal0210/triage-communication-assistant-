from typing import List, Tuple
from src.triage.schemas import IntakeState, Disposition

def detect_red_flags(state: IntakeState) -> List[str]:

    flags: List[str] = []

    # High-priority safety triggers
    if state.can_speak_full_sentences is False:
        flags.append("Breathing difficulty (cannot speak full sentences)")
    if state.chest_pain_now is True:
        flags.append("Chest pain now")
    if state.fainted_or_altered is True:
        flags.append("Fainting/confusion/unable to stay awake")
    if state.heavy_bleeding is True:
        flags.append("Heavy bleeding that won’t stop")

    # Urgent-but-not-always-emergency flag (still triggers escalation if unclear)
    if state.dehydration_signs is True:
        flags.append("Possible dehydration (unable to keep fluids / dizziness)")

    return flags

def rule_based_disposition(state: IntakeState, red_flags: List[str]) -> Tuple[Disposition, float, List[str]]:
    """
    Conservative routing rules:
    - EMERGENCY if critical red flags
    - URGENT if severe symptoms or dehydration signs
    - PCP / SAFE for moderate/mild without red flags
    - HUMAN_REVIEW if uncertain / incomplete
    """
    rationale: List[str] = []

    critical_emergency = {
        "Breathing difficulty (cannot speak full sentences)",
        "Chest pain now",
        "Fainting/confusion/unable to stay awake",
        "Heavy bleeding that won’t stop",
    }

    if any(flag in critical_emergency for flag in red_flags):
        rationale.append("Critical red-flag present → immediate escalation recommended.")
        return "EMERGENCY", 0.9, rationale

    if state.severity == "severe":
        rationale.append("Severe symptoms reported → urgent assessment recommended.")
        return "URGENT", 0.75, rationale

    if "Possible dehydration (unable to keep fluids / dizziness)" in red_flags:
        rationale.append("Dehydration signs reported → urgent assessment recommended.")
        return "URGENT", 0.7, rationale

    if state.severity == "moderate":
        rationale.append("Moderate symptoms without critical red flags → primary care or urgent clinic likely appropriate.")
        return "PCP", 0.65, rationale

    if state.severity == "mild":
        rationale.append("Mild symptoms without red flags → self-care guidance may be appropriate.")
        return "SAFE", 0.6, rationale

    rationale.append("Not enough structured information → human review.")
    return "HUMAN_REVIEW", 0.4, rationale
