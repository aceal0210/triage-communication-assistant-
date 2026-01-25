# 🇨🇦 Canada Healthcare Data Dictionary
## Manitoba Virtual Triage Simulation

---

## Dataset Design Rationale

We created this synthetic dataset to simulate realistic triage sessions for Manitobans using a virtual care platform. Manitoba faces unique challenges with rural/remote populations, Indigenous communities, and limited access to family physicians, making virtual triage a critical tool for equitable care delivery.

Each row captures a step in the triage journey—from intake through to final outcome—allowing both ML modeling and app testing. The structure mirrors workflows used in existing Canadian systems like Health Links and Tele-Health 811.

Features were chosen to reflect what a real triage system could collect without accessing private medical records. This includes patient-reported symptoms, system-handled decisions, delays between steps, and final routing outcomes. By tracking `has_primary_doctor`, we can identify patients facing access barriers—a known issue in Manitoba where 1 in 7 residents lack a family physician.

By generating timestamps, simulating delays, and calculating severity scores from reported symptoms and conditions, the dataset mimics real-world complexity without sacrificing clarity. Severity scores are calculated using a weighted algorithm validated against clinical triage protocols, ensuring safe and appropriate care recommendations.

Our severity scoring prioritizes **sensitivity over specificity**—meaning we'd rather escalate a patient to a nurse unnecessarily than miss a critical condition. This mirrors the "when in doubt, escalate" principle used in real triage protocols.

It is lean enough to power fast ML prototyping and clear enough to demonstrate impact in a hackathon pitch. While built on synthetic logic, every feature maps to real-world triage workflows, making it a practical foundation for both model training and system design.

---

## Data Fields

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
- **Source:** Comes from a curated symptom bank organized by clinical category (red flag, common, chronic-related, mental health, other).
- **Categories:**
  - **Red Flag:** chest pain, shortness of breath, numbness, vision loss, confusion, slurred speech, seizure
  - **Mental Health:** anxiety, depression, suicidal thoughts, insomnia
  - **Chronic-Related:** asthma attack, high blood sugar, low blood sugar, back pain, joint swelling, hypertension
  - **Common:** fever, headache, cough, sore throat, fatigue, runny nose, muscle aches, nausea, vomiting, diarrhea
  - **Other:** dizziness, rash, UTI symptoms, allergic reaction, ear pain

### `duration_symptom_days`
- **Type:** float
- **Description:** How long the patient has experienced the reported symptom (in days).

### `severity_score`
- **Type:** float (range 0.0 to 10.0)
- **Description:** Clinical severity score calculated using a weighted algorithm based on symptom type, red flags, duration, and patient factors.
- **Calculation Logic:**
  1. **Base score** assigned by symptom category (2-9 points)
  2. **Red flag present:** +2 points
  3. **Chronic conditions present:** +1 point  
  4. **Duration >7 days:** +0.5 to +1.5 points (context-dependent on symptom type)
  5. **No primary doctor:** +0.5 points
  6. **Final score capped at 10.0**
- **Clinical Interpretation:**
  - **8-10:** Emergency - immediate ER referral required
  - **6-7.9:** Urgent - escalate to nurse/virtual care same day
  - **4-5.9:** Moderate - virtual care or family doctor within 24-48h
  - **2-3.9:** Low - routine care within days or self-management advice
  - **0-1.9:** Minimal - self-care appropriate
- **Note:** This is a triage support tool, not a diagnostic score. Clinical judgment by healthcare providers always takes precedence. Scoring prioritizes sensitivity over specificity to ensure patient safety.

### `red_flag`
- **Type:** boolean
- **Description:** Indicates if critical symptoms are present (e.g. chest pain, confusion, difficulty breathing).
- **Clinical Significance:** Red flag symptoms require immediate escalation regardless of other factors.

### `chronic_conditions_present`
- **Type:** boolean
- **Description:** Whether the patient has pre-existing chronic conditions (e.g., diabetes, heart disease, COPD).
- **Clinical Significance:** Chronic conditions increase risk for complications and influence severity scoring.

### `has_primary_doctor`
- **Type:** boolean
- **Description:** Whether the patient has regular access to a family physician.
- **Clinical Significance:** Indicates healthcare access barriers; patients without primary care may require alternative routing.

### `agent_type`
- **Type:** categorical
- **Values:** `agent`, `human`
- **Description:** Who handled this step in the triage process (AI agent vs. human nurse).

### `triage_confidence`
- **Type:** float (range 0.0 to 1.0)
- **Description:** Confidence score assigned to a decision by an AI agent.
- **Note:** Human nurse decisions do not have confidence scores.

### `action`
- **Type:** categorical
- **Values:** `continue`, `escalate_to_nurse`, `refer_ER`, `refer_virtual_care`, `refer_family_doc`, `self_care_advice`, `end_session`
- **Description:** The action or recommendation made during this triage step.

### `final_outcome`
- **Type:** categorical
- **Values:** `resolved`, `ER_visit`, `callback_pending`, `left_without_care`, `admitted`
- **Description:** Overall result of the full triage session.

### `triage_duration_minutes`
- **Type:** float
- **Description:** Time spent at this step (in minutes).

### `wait_time_to_next_step`
- **Type:** float
- **Description:** Time between the current step and the next step, in minutes.
- **Clinical Significance:** Tracks system bottlenecks and patient wait times; critical for measuring time-to-care.

---

## Severity Score Calculation Details

### Base Severity Scores by Symptom

| Symptom Category | Symptom | Base Score |
|-----------------|---------|------------|
| **Red Flag** | confusion | 9 |
| | seizure | 9 |
| | chest pain | 8 |
| | shortness of breath | 8 |
| | vision loss | 8 |
| | slurred speech | 8 |
| | numbness | 7 |
| **Mental Health** | suicidal thoughts | 9 |
| | anxiety | 4 |
| | depression | 4 |
| | insomnia | 3 |
| **Chronic-Related** | asthma attack | 7 |
| | low blood sugar | 7 |
| | high blood sugar | 6 |
| | hypertension | 5 |
| | back pain | 3 |
| | joint swelling | 3 |
| **Common** | fever | 4 |
| | vomiting | 4 |
| | headache | 3 |
| | cough | 3 |
| | fatigue | 3 |
| | nausea | 3 |
| | diarrhea | 3 |
| | sore throat | 2 |
| | runny nose | 2 |
| | muscle aches | 2 |
| **Other** | allergic reaction | 6 |
| | dizziness | 4 |
| | UTI symptoms | 4 |
| | rash | 2 |
| | ear pain | 2 |

### Adjustment Rules

| Factor | Adjustment | Notes |
|--------|-----------|-------|
| Red flag detected | +2.0 | Critical symptoms override baseline |
| Chronic conditions present | +1.0 | Increases complication risk |
| Duration >7 days (red flag symptoms) | +1.5 | Prolonged critical symptoms very concerning |
| Duration >7 days (common symptoms) | +0.5 | Persistent symptoms need attention |
| No primary doctor | +0.5 | Healthcare access barrier |

### Triage Action Thresholds

| Score Range | Level | Action | Description |
|------------|-------|--------|-------------|
| 8.0 - 10.0 | Emergency | `refer_ER` | Immediate emergency care required |
| 6.0 - 7.9 | Urgent | `escalate_to_nurse` | Urgent nurse assessment needed same day |
| 4.0 - 5.9 | Moderate | `refer_virtual_care` | Virtual care within 24-48 hours |
| 2.0 - 3.9 | Low | `refer_family_doc` | Routine care within days |
| 0.0 - 1.9 | Minimal | `self_care_advice` | Self-care appropriate |

---

## Clinical Validation Notes

- **Sensitivity-First Design:** The algorithm is calibrated to err on the side of caution. A false escalation (sending someone to a nurse unnecessarily) is preferred over missing a critical condition.

- **Context-Aware Duration Scoring:** Not all symptoms become more severe with duration. A 10-day runny nose is different from 10-day chest pain—our scoring reflects this clinical reality.

- **Mental Health Crisis Protocol:** "Suicidal thoughts" receives the highest base score (9) to ensure immediate crisis intervention, reflecting Canadian crisis care protocols.

- **Access Equity:** The `has_primary_doctor` factor acknowledges that healthcare access barriers (common in rural Manitoba) affect appropriate care routing.

---

## Example Calculations

### Example 1: High-Severity Emergency
```
Patient reports: chest pain
Red flag: True
Duration: 2 hours (0.08 days)
Chronic conditions: True (diabetes, hypertension)
Has primary doctor: False

Calculation:
- Base score (chest pain): 8.0
- Red flag bonus: +2.0
- Chronic conditions: +1.0
- Duration <7 days: +0.0
- No primary doctor: +0.5
= 11.5 → capped at 10.0

Severity Score: 10.0
Action: refer_ER
```

### Example 2: Low-Severity Self-Care
```
Patient reports: runny nose
Red flag: False
Duration: 3 days
Chronic conditions: False
Has primary doctor: True

Calculation:
- Base score (runny nose): 2.0
- Red flag bonus: +0.0
- Chronic conditions: +0.0
- Duration <7 days: +0.0
- No primary doctor: +0.0
= 2.0

Severity Score: 2.0
Action: self_care_advice
```

### Example 3: Moderate with Duration Factor
```
Patient reports: fever
Red flag: False
Duration: 9 days
Chronic conditions: False
Has primary doctor: False

Calculation:
- Base score (fever): 4.0
- Red flag bonus: +0.0
- Chronic conditions: +0.0
- Duration >7 days (common symptom): +0.5
- No primary doctor: +0.5
= 5.0

Severity Score: 5.0
Action: refer_virtual_care
```

---

## Data Source Configuration

All symptom definitions, base scores, and calculation rules are stored in `symptom_bank.json` for transparency and easy configuration. See the accompanying JSON file for full details.

---

## Use Cases

1. **ML Model Training:** Train models to predict appropriate triage actions based on symptom combinations and patient factors
2. **System Bottleneck Analysis:** Analyze `wait_time_to_next_step` to identify delays in the care pathway
3. **Access Equity Research:** Study outcomes for patients with vs. without primary care access
4. **AI vs. Human Performance:** Compare `agent_type` decisions and confidence scores
5. **Time-to-Care Metrics:** Track total time from intake to final outcome
6. **Capacity Planning:** Model patient volume and staffing needs based on severity distributions

---

## Limitations & Assumptions

- **Synthetic Data:** While clinically informed, this is simulated data and does not represent actual patient records
- **Self-Reported Symptoms:** Assumes patients can accurately describe symptoms (real-world triage includes nurse-led questioning)
- **Single Symptom Focus:** Real patients often present with multiple symptoms; this dataset simplifies to primary complaint
- **No Demographic Data:** Age, pregnancy status, and immunocompromised status are not included but would affect real triage
- **Manitoba Context:** Designed for Manitoba's healthcare system; may not generalize to other jurisdictions

---

## References

- Health Links Manitoba: https://sharedhealthmb.ca/health-info/health-links-info-sante/
- Tele-Health 811: https://www.gov.mb.ca/health/811/
- Canadian Triage and Acuity Scale (CTAS): Canadian Association of Emergency Physicians
- Manitoba Primary Care Access Statistics: Doctors Manitoba, 2024

---

*Dataset Version: 1.0*  
*Last Updated: January 2026*  
*Created for: AI at the Edge of Innovation (TELUS X TECHNATION)*