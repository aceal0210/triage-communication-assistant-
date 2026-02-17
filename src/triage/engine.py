from src.triage.schemas import IntakeState, TriageDecision
from src.triage import questions as q
from src.triage.rules import detect_red_flags, rule_based_disposition

def _parse_yes_no(text: str):
    t = (text or "").strip().lower()
    if t in ("yes", "y", "yeah", "yep", "true"):
        return True
    if t in ("no", "n", "nope", "false"):
        return False
    return None

def apply_answer(state: IntakeState, answer: str) -> None:

    a = (answer or "").strip()
    low = a.lower()

    # 1) Age group
    if state.age_group is None:
        if "child" in low:
            state.age_group = "child"
        elif "older" in low or "65" in low:
            state.age_group = "older_adult"
        elif "adult" in low:
            state.age_group = "adult"
        else:
            state.age_group = "unknown"
        return

    # 2) Chief complaint (short)
    if state.chief_complaint is None:
        state.chief_complaint = a[:280]
        return

    # 3) Symptom category
    if state.symptom_category is None:
        # Accept exact choices
        if low in ("breathing", "chest", "injury", "fever", "stomach", "other"):
            state.symptom_category = low
            return

        # Light keyword fallback
        if "breath" in low:
            state.symptom_category = "breathing"
        elif "chest" in low:
            state.symptom_category = "chest"
        elif "injur" in low or "cut" in low or "fall" in low:
            state.symptom_category = "injury"
        elif "fever" in low or "temp" in low:
            state.symptom_category = "fever"
        elif "stomach" in low or "vomit" in low or "nause" in low:
            state.symptom_category = "stomach"
        else:
            state.symptom_category = "other"
        return

    # 4) Onset
    if state.onset is None:
        if "sud" in low:
            state.onset = "sudden"
        elif "grad" in low:
            state.onset = "gradual"
        else:
            state.onset = "unknown"
        return

    # 5) Severity
    if state.severity is None:
        if "mild" in low:
            state.severity = "mild"
        elif "moder" in low:
            state.severity = "moderate"
        elif "sever" in low:
            state.severity = "severe"
        else:
            state.severity = "unknown"
        return

    # ---- Safety screening (non-graphic) ----

    # Breathing: can speak full sentences
    if state.symptom_category == "breathing" and state.can_speak_full_sentences is None:
        state.can_speak_full_sentences = _parse_yes_no(a)
        return

    # Chest: chest pain now
    if state.symptom_category == "chest" and state.chest_pain_now is None:
        state.chest_pain_now = _parse_yes_no(a)
        return

    # General: fainted/altered
    if state.fainted_or_altered is None:
        state.fainted_or_altered = _parse_yes_no(a)
        return

    # Injury: heavy bleeding
    if state.symptom_category == "injury" and state.heavy_bleeding is None:
        state.heavy_bleeding = _parse_yes_no(a)
        return

    # Fever presence (for fever/stomach/other)
    if state.symptom_category in ("fever", "stomach", "other") and state.fever_present is None:
        state.fever_present = _parse_yes_no(a)
        return

    # Dehydration signs (for fever/stomach)
    if state.symptom_category in ("fever", "stomach") and state.dehydration_signs is None:
        state.dehydration_signs = _parse_yes_no(a)
        return


def triage_step(state: IntakeState) -> TriageDecision:

    # Base intake sequence
    if state.age_group is None:
        return TriageDecision(
            next_question=q.Q_AGE[0],
            choices=q.Q_AGE[1],
            triage_disposition="HUMAN_REVIEW",
            confidence=0.2,
            rationale_bullets=["Collecting basic intake information."],
        )

    if state.chief_complaint is None:
        return TriageDecision(
            next_question=q.Q_CHIEF[0],
            choices=None,
            triage_disposition="HUMAN_REVIEW",
            confidence=0.2,
            rationale_bullets=["Collecting the main concern in the caller’s words."],
        )

    if state.symptom_category is None:
        return TriageDecision(
            next_question=q.Q_CATEGORY[0],
            choices=q.Q_CATEGORY[1],
            triage_disposition="HUMAN_REVIEW",
            confidence=0.25,
            rationale_bullets=["Identifying symptom category for safe routing."],
        )

    if state.onset is None:
        return TriageDecision(
            next_question=q.Q_ONSET[0],
            choices=q.Q_ONSET[1],
            triage_disposition="HUMAN_REVIEW",
            confidence=0.3,
            rationale_bullets=["Understanding timing helps routing (not diagnosis)."],
        )

    if state.severity is None:
        return TriageDecision(
            next_question=q.Q_SEVERITY[0],
            choices=q.Q_SEVERITY[1],
            triage_disposition="HUMAN_REVIEW",
            confidence=0.35,
            rationale_bullets=["Severity helps choose a safe level of care."],
        )

    # Category-specific red flag screening
    if state.symptom_category == "breathing" and state.can_speak_full_sentences is None:
        return TriageDecision(
            next_question=q.Q_BREATHING[0],
            choices=q.Q_BREATHING[1],
            triage_disposition="HUMAN_REVIEW",
            confidence=0.4,
            rationale_bullets=["Screening for breathing-related red flags."],
        )

    if state.symptom_category == "chest" and state.chest_pain_now is None:
        return TriageDecision(
            next_question=q.Q_CHEST_PAIN[0],
            choices=q.Q_CHEST_PAIN[1],
            triage_disposition="HUMAN_REVIEW",
            confidence=0.4,
            rationale_bullets=["Screening for chest-pain red flags."],
        )

    # General safety check (always)
    if state.fainted_or_altered is None:
        return TriageDecision(
            next_question=q.Q_FAINTED[0],
            choices=q.Q_FAINTED[1],
            triage_disposition="HUMAN_REVIEW",
            confidence=0.45,
            rationale_bullets=["General safety check for concerning symptoms."],
        )

    if state.symptom_category == "injury" and state.heavy_bleeding is None:
        return TriageDecision(
            next_question=q.Q_BLEEDING[0],
            choices=q.Q_BLEEDING[1],
            triage_disposition="HUMAN_REVIEW",
            confidence=0.45,
            rationale_bullets=["Screening injury cases for heavy bleeding."],
        )

    if state.symptom_category in ("fever", "stomach", "other") and state.fever_present is None:
        return TriageDecision(
            next_question=q.Q_FEVER[0],
            choices=q.Q_FEVER[1],
            triage_disposition="HUMAN_REVIEW",
            confidence=0.5,
            rationale_bullets=["Checking fever presence to support routing."],
        )

    if state.symptom_category in ("fever", "stomach") and state.dehydration_signs is None:
        return TriageDecision(
            next_question=q.Q_DEHYDRATION[0],
            choices=q.Q_DEHYDRATION[1],
            triage_disposition="HUMAN_REVIEW",
            confidence=0.55,
            rationale_bullets=["Checking dehydration risk factors."],
        )

    # Compute disposition
    red_flags = detect_red_flags(state)
    disp, conf, rationale = rule_based_disposition(state, red_flags)

    # Conservative stopping rule
    stop = disp == "EMERGENCY" or len(red_flags) > 0 or conf < 0.45

    if stop:
        return TriageDecision(
            next_question="Thank you — we have enough information to escalate this safely.",
            choices=None,
            triage_disposition=disp if disp != "SAFE" else "HUMAN_REVIEW",
            confidence=conf,
            red_flags=red_flags,
            rationale_bullets=rationale,
            stop_intake=True,
        )

    # Optional candidate questions (LLM may choose among these; not required)
    candidates = [
        "Is your condition improving, staying the same, or getting worse?",
        "Do you have any new symptoms since this started?",
        "Do you have access to transportation to a clinic if needed?",
    ]

    return TriageDecision(
        next_question=candidates[0],
        choices=None,
        candidate_questions=candidates,
        triage_disposition=disp,
        confidence=conf,
        red_flags=red_flags,
        rationale_bullets=rationale,
        stop_intake=False,
    )
