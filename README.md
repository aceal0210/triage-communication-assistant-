# Nurse Triage Assistant

An AI-powered automated triage system that conducts patient intake through phone calls (Twilio Voice) or API integrations. The system guides patients through a structured medical intake conversation, captures symptoms and key information, and produces clinician-ready summaries with triage recommendations.

## Overview

Designed for hospitals, nurse triage lines (like Health Links in Winnipeg), and healthcare providers to:
- Reduce wait times and ER congestion
- Automate initial intake before clinician review  
- Provide structured, consistent patient assessments
- Generate SBAR-formatted handoff summaries for healthcare professionals

## Architecture

```
Phone Call (Twilio) → FastAPI Backend → AI Triage Engine → Clinical Summary + Disposition
```

### Key Components

- **Voice Intake:** Twilio Voice API with speech recognition and TwiML responses
- **Backend API:** FastAPI with session-based intake management
- **AI Triage Engine:** Proprietary rule-based and AI-powered clinical reasoning
- **NLP Integration:** Advanced natural language processing for conversational flow, symptom analysis, and summary generation
- **Safety Guards:** Immediate emergency detection and escalation protocols

## Features

### Intake Protocol
1. Greeting and medical disclaimer
2. Patient information collection (name, age, sex)
3. Chief complaint capture
4. Dynamic symptom questioning based on complaint
5. Red flag detection (chest pain, breathing difficulty, severe bleeding, etc.)
6. Duration and severity assessment

### Triage Dispositions
- **SAFE:** Self-care advice appropriate
- **PCP:** Schedule with primary care physician
- **URGENT:** Urgent care or ER within hours
- **EMERGENCY:** Immediate 911/ER instruction
- **HUMAN_REVIEW:** Unclear case requiring nurse review

### Output
- **Patient Summary:** Plain-language recap of conversation
- **Clinician SBAR:** Situation-Background-Assessment-Recommendation format
- **Structured Data:** JSON session summaries with symptoms, flags, and disposition

## Tech Stack

- **Backend:** FastAPI with async/await architecture
- **AI/ML:** Advanced LLM integration for natural language understanding and clinical reasoning
- **Voice:** Twilio Voice API with real-time speech recognition
- **Storage:** Secure, ephemeral session management (no persistent PHI)
- **Development:** Modern Python stack with production-ready frameworks

## Key Benefits

### For Healthcare Providers
- **Reduce Wait Times:** Automate initial intake to free up nurse capacity
- **Consistent Quality:** Every patient receives the same thorough assessment
- **24/7 Availability:** Accept calls and intake requests around the clock
- **Cost Effective:** Lower operational costs while maintaining care quality
- **Scalable:** Handle high call volumes without additional staff

### For Patients
- **Immediate Response:** No more waiting on hold
- **Clear Guidance:** Receive appropriate care recommendations
- **Accessible:** Phone-based system works for all demographics
- **Safe:** Emergency conditions are immediately identified and escalated

### Clinical Features
- **SBAR Format:** Industry-standard handoff summaries for clinicians
- **Red Flag Detection:** Automatic identification of emergency symptoms
- **Structured Data:** Organized symptom capture for EHR integration
- **Audit Trail:** Complete session transcripts and reports

## Privacy & Safety

- **No Persistent PHI:** Sessions are stored in-memory only, cleared on server restart
- **Ephemeral Storage:** No long-term patient data retention
- **Human Review Fallback:** Uncertain or high-risk cases flagged for nurse review
- **Emergency Detection:** Immediate escalation for life-threatening symptoms
- **HIPAA Considerations:** Designed with healthcare privacy regulations in mind
- **Secure Communications:** End-to-end encrypted voice and data transmission

## Use Cases

### Health Links / Nurse Triage Lines
Handle high call volumes during flu season or public health emergencies. Collect initial information before nurse callback, reducing time-to-triage.

### Emergency Departments
Pre-screen patients before arrival. Identify true emergencies vs. primary care needs, helping manage ER capacity.

### Telemedicine Platforms
Automate patient intake before virtual consultations. Provide doctors with structured pre-visit assessments.

### Urgent Care Centers
Phone-ahead triage to prepare for patient arrival. Optimize resource allocation and wait times.

## Performance Metrics

- **Average Call Duration:** 3-5 minutes for complete intake
- **Accuracy:** High concordance with nurse triage decisions
- **Availability:** 99.9% uptime capability
- **Scalability:** Concurrent call handling with cloud deployment

## Future Roadmap

Planned enhancements:
- **Multilingual Support:** French, Spanish, and other languages for diverse patient populations
- **EHR Integration:** HL7 FHIR compatibility for seamless health record integration
- **Advanced Analytics:** Dashboard with triage metrics, trends, and quality indicators
- **Expanded Protocols:** Comprehensive symptom coverage across medical specialties
- **SMS/Text Option:** Multi-channel intake including text-based alternatives
- **Appointment Scheduling:** Direct booking integration with provider calendars
- **Predictive Analytics:** ML-powered insights for resource planning and capacity management

## Contact & Licensing

This proprietary software is protected by copyright. For licensing inquiries, partnership opportunities, or demonstrations, please contact the development team.

**Note:** This is a commercial healthcare technology product. Unauthorized reproduction or use is prohibited.

## About

Developed by a healthcare innovation team dedicated to improving patient access, reducing wait times, and supporting frontline healthcare workers through intelligent automation.

---

**Disclaimer:** This software is for demonstration and research purposes. It is not FDA-approved and should not be used as a substitute for professional medical advice, diagnosis, or treatment. Always seek the advice of qualified health providers with questions about medical conditions.

**Copyright © 2026. All rights reserved.**
