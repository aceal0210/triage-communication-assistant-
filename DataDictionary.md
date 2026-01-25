# 🇨🇦 Canada Healthcare Data Dictionary
## Manitoba Virtual Triage Simulation

This dataset simulates triage events for virtual and human-assisted care in Manitoba. It models each patient session as a series of timestamped interactions with agents or nurses, ending in a final care decision.

---

### `patient_id`
- **Type:** string (e.g. `"pt_00342"`)
- **Description:** An anonymized unique identifier assigned to each patient.
- **Notes:** A patient can have multiple sessions over time.

### `session_id`
- **Type:** string (e.g. `"sess_88932"`)
- **Description:** Unique identifier for a triage session.
- **Notes:** Each session is tied to one patient, but patients can have more than one session.

### `event_step`
- **Type:** categorical
- **Values:** `intake`, `agent`, `nurse`, `end`
- **Description:** Indicates which part of the triage pipeline the current row represents.

### `timestamp`
- **Type:** datetime
- **Description:** Time at which the event_step occurred.

### `symptom`
- **Type:** categorical
- **Description:** Main symptom reported by the patient at intake.
- **Source:** Comes from a symptom bank of common and critical conditions.

### `duration_symptom_days`
- **Type:** float
- **Description:** How long the patient has experienced the reported symptom.

### `severity_score`
- **Type:** float (range 0 to 10)
- **Description:** System-generated score estimating how severe the condition is.
- **How it’s calculated:** Combines symptom type, red flags, duration, and patient history, then assigns weight.

### `red_flag`
- **Type:** boolean
- **Description:** Indicates if critical symptoms are present (e.g. chest pain, confusion).

### `chronic_conditions_present`
- **Type:** boolean
- **Description:** Whether the patient has pre-existing chronic conditions.

### `has_primary_doctor`
- **Type:** boolean
- **Description:** Whether the patient has regular access to a family physician.

### `agent_type`
- **Type:** categorical
- **Values:** `agent`, `human`
- **Description:** Who handled this step in the triage process.

### `triage_confidence`
- **Type:** float (range 0 to 1)
- **Description:** Confidence score assigned to a decision by an agent.

### `action`
- **Type:** categorical
- **Values:** `continue`, `escalate_to_nurse`, `refer_ER`, `refer_virtual_care`, `refer_family_doc`, `self_care_advice`, `end_session`
- **Description:** The action or recommendation made during the triage step.

### `final_outcome`
- **Type:** categorical
- **Values:** `resolved`, `ER_visit`, `callback_pending`, `left_without_care`, `admitted`
- **Description:** Overall result of the full triage session.

### `triage_duration_minutes`
- **Type:** float
- **Description:** Time spent at this step.

### `wait_time_to_next_step`
- **Type:** float
- **Description:** Time between the current step and the next step, in minutes.

---
## Severity Score
### `severity_score`
- **Type:** float (range 0.0 to 10.0)
- **Description:** Calculated clinical severity score based on symptom type, red flags, duration, and patient factors
- **Calculation Logic:**
  1. **Base score** assigned by symptom category (2-9 points)
  2. **Red flag present:** +2 points
  3. **Chronic conditions:** +1 point  
  4. **Duration >7 days:** +0.5 to +1.5 points (context-dependent)
  5. **No primary doctor:** +0.5 points
  6. **Final score capped at 10.0**
  
- **Clinical Interpretation:**
  - **8-10:** Emergency - immediate ER referral
  - **6-7:** Urgent - escalate to nurse/virtual care same day
  - **4-5:** Moderate - virtual care or family doctor within 24-48h
  - **2-3:** Low - routine care or self-management advice
  - **0-1:** Minimal - self-care appropriate
- **Note:** System-generated for triage support only. Clinical judgment by healthcare providers takes precedence.
```

---
```
┌─────────────────────────────────────────┐
│         SYMPTOM REPORTED                │
└──────────────┬──────────────────────────┘
               │
               ▼
┌──────────────────────────────────────────┐
│  Is it a RED FLAG symptom?               │
│  (chest pain, confusion, etc.)           │
└──────┬───────────────────┬───────────────┘
       │ YES               │ NO
       ▼                   ▼
   Score: 7-9          Score: 2-4
       │                   │
       ▼                   ▼
┌──────────────┐    ┌──────────────┐
│ RED FLAG     │    │ Chronic      │
│ detected?    │    │ conditions?  │
│   +2 pts     │    │   +1 pt      │
└──────┬───────┘    └──────┬───────┘
       │                   │
       └───────┬───────────┘
               ▼
        FINAL SEVERITY
         SCORE (0-10)
               │
               ▼
    ┌──────────────────────┐
    │   TRIAGE DECISION    │
    ├──────────────────────┤
    │ 8-10 → ER            │
    │ 6-7  → Nurse urgent  │
    │ 4-5  → Virtual care  │
    │ 2-3  → Family doctor │
    │ 0-1  → Self-care     │
    └──────────────────────┘