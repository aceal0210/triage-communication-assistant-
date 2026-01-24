# Core intake
Q_AGE = (
    "Which age group fits best?",
    ["child (0–17)", "adult (18–64)", "older adult (65+)", "prefer not to say"],
)

Q_CHIEF = (
    "In one short sentence, what is the main concern today?",
    None,
)

Q_CATEGORY = (
    "Which area best matches the main issue?",
    ["breathing", "chest", "injury", "fever", "stomach", "other"],
)

Q_ONSET = (
    "Did this start suddenly or gradually?",
    ["sudden", "gradual", "not sure"],
)

Q_SEVERITY = (
    "How severe is it right now?",
    ["mild", "moderate", "severe", "not sure"],
)

# Safety screening (non-graphic)
Q_BREATHING = (
    "Are you able to speak in full sentences without struggling to breathe?",
    ["yes", "no", "not sure"],
)

Q_CHEST_PAIN = (
    "Is there chest pain right now?",
    ["yes", "no", "not sure"],
)

Q_FAINTED = (
    "Has there been fainting, confusion, or inability to stay awake?",
    ["yes", "no", "not sure"],
)

Q_BLEEDING = (
    "Is there heavy bleeding that won’t stop?",
    ["yes", "no", "not sure"],
)

# Supportive checks (still non-diagnostic)
Q_FEVER = (
    "Is there a fever right now?",
    ["yes", "no", "not sure"],
)

Q_DEHYDRATION = (
    "Any signs of dehydration (very dry mouth, dizziness when standing, unable to keep fluids down)?",
    ["yes", "no", "not sure"],
)
