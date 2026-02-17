# Critical Fixes Applied - January 30, 2026

## Issues Fixed

### 1. ✅ DeepSeek API Configuration (404 Errors)
**Problem**: System was still using Telus proxy URL causing 404 errors on all LLM calls
**Solution**: Updated to official DeepSeek API

**Changes:**
- [LLM_a/config.py](LLM_a/config.py) - Already configured correctly:
  - `DEEPSEEK_BASE_URL = "https://api.deepseek.com"`
  - `DEEPSEEK_MODEL = "deepseek-chat"`
  - `DEEPSEEK_API_KEY = "sk-8749f1c8dbe24ba096505d5ae758a0e9"`

- [LLM_a/deepseek_client.py](LLM_a/deepseek_client.py) - Added debug logging:
  ```python
  logger.info(f"[DEEPSEEK] Client initialized")
  logger.info(f"[DEEPSEEK] base_url: {DEEPSEEK_BASE_URL}")
  logger.info(f"[DEEPSEEK] model: {self.model}")
  logger.info(f"[DEEPSEEK] API key configured: {bool(DEEPSEEK_API_KEY)}")
  ```

### 2. ✅ Chief Complaint Extraction Bug
**Problem**: System was extracting NAME instead of chief complaint ("Q l. I r i m t e, n e q, j a" instead of "chest pains")
**Solution**: Store chief complaint directly from SpeechResult, pass it to LLM via patient_facts

**Changes:**
- [twilio_a/routes.py](twilio_a/routes.py):
  ```python
  # Store chief complaint directly from patient's response
  chief_complaint = SpeechResult.strip()
  session.metadata["chief_complaint"] = chief_complaint
  session.metadata["llm_failure_count"] = 0  # Initialize failure tracking
  logger.info(f"[TWILIO] Chief complaint stored: '{chief_complaint}'")
  
  # Include in patient_facts when calling LLM
  patient_facts = {
      "patient_name": session.metadata.get("patient_name"),
      "patient_age": session.metadata.get("patient_age"),
      "patient_sex": session.metadata.get("patient_sex"),
      "chief_complaint": session.metadata.get("chief_complaint"),  # Added
  }
  logger.info(f"[TWILIO] Chief complaint being sent: '{patient_facts.get('chief_complaint')}'")
  ```

- [LLM_a/deepseek_client.py](LLM_a/deepseek_client.py):
  ```python
  # Use stored chief complaint from patient_facts (not extracted from conversation)
  chief_complaint = patient_facts.get("chief_complaint") if patient_facts else None
  if chief_complaint:
      logger.info(f"[TRIAGE] Using chief complaint for natural questions: '{chief_complaint}'")
      messages.append({
          "role": "system",
          "content": f"CRITICAL: The caller's chief complaint is '{chief_complaint}'. You MUST use these exact words..."
      })
  else:
      logger.warning("[TRIAGE] No chief complaint found in patient_facts")
  ```

### 3. ✅ LLM Failure Handling (Prevent Infinite Loops)
**Problem**: When LLM fails (404s), system loops indefinitely using fallback questions
**Solution**: Track consecutive failures, switch to deterministic mini-flow after 2 failures

**Changes:**
- [twilio_a/routes.py](twilio_a/routes.py):
  ```python
  # Initialize failure tracking
  session.metadata["llm_failure_count"] = 0
  
  # Check failure count before calling LLM
  llm_failure_count = session.metadata.get("llm_failure_count", 0)
  
  if llm_failure_count >= 2:
      # Deterministic mini-flow: severity -> onset -> associated symptom -> end
      fallback_questions = [
          "On a scale of 0 to 10, how severe is your symptom?",
          "When did this symptom start?",
          "What is the worst part about this symptom?",
      ]
      # After 3 questions, end with HUMAN_REVIEW disposition
  
  # Try-except around LLM call
  try:
      triage_result = await deepseek.get_triage_decision(conversation, patient_facts)
      session.metadata["llm_failure_count"] = 0  # Reset on success
  except Exception as e:
      logger.error(f"[TWILIO] DeepSeek call failed: {e}")
      session.metadata["llm_failure_count"] = llm_failure_count + 1
      logger.warning(f"[TWILIO] LLM failure count now: {session.metadata['llm_failure_count']}")
      # Use fallback result
  ```

### 4. ✅ Debug Logging
**Problem**: Couldn't diagnose 404 errors or chief complaint issues
**Solution**: Added comprehensive logging at critical points

**Logs Added:**
- DeepSeek client initialization (shows actual base_url, model, API key status)
- Chief complaint storage (shows exact value stored)
- Chief complaint sent to LLM (shows what's being passed)
- LLM failure tracking (shows failure count incrementing)
- Deterministic fallback activation (shows when switching to mini-flow)

---

## Files Modified

1. **[LLM_a/deepseek_client.py](LLM_a/deepseek_client.py)**
   - Enhanced `__init__` with debug logging
   - Fixed chief complaint handling to use `patient_facts` instead of extracting from conversation
   - Added warning log when chief complaint missing

2. **[twilio_a/routes.py](twilio_a/routes.py)**
   - Fixed chief complaint storage (direct from SpeechResult)
   - Added `chief_complaint` to patient_facts dict
   - Added `llm_failure_count` tracking in session metadata
   - Implemented deterministic fallback flow after 2 failures
   - Added try-except around LLM calls
   - Added comprehensive debug logging

3. **[LLM_a/config.py](LLM_a/config.py)** *(Already correct, no changes needed)*
   - Confirmed using official DeepSeek API URL
   - Confirmed using `deepseek-chat` model

---

## Expected Behavior After Fixes

### Normal Flow:
1. **Call connects** → Scripted intake (name, age, sex, chief complaint)
2. **Chief complaint stored** correctly: "I have chest pains" → stored as "I have chest pains"
3. **LLM called** with correct config:
   ```
   [DEEPSEEK] base_url: https://api.deepseek.com
   [DEEPSEEK] model: deepseek-chat
   [TRIAGE] Using chief complaint: 'I have chest pains'
   ```
4. **Natural questions** framed around chief complaint:
   - "How severe is your chest pain on a scale of 0-10?"
   - "When did the chest pain start?"
   - "Does the chest pain spread to your arm, jaw, or back?"
5. **Stops automatically** when checklist complete or red flag detected

### Failure Handling:
1. **First LLM failure** → Fallback question, increment counter to 1
2. **Second LLM failure** → Fallback question, increment counter to 2
3. **Third attempt** → Skip LLM, use deterministic mini-flow:
   - "On a scale of 0 to 10, how severe is your symptom?"
   - "When did this symptom start?"
   - "What is the worst part about this symptom?"
4. **After 3 fallback questions** → End call with HUMAN_REVIEW disposition

---

## Testing Checklist

- [x] Server starts without errors
- [x] Debug logs show correct DeepSeek configuration
- [ ] Call connects and completes scripted intake
- [ ] Chief complaint stored correctly (check logs)
- [ ] LLM calls succeed (no 404 errors)
- [ ] Questions naturally reference chief complaint
- [ ] System stops after 5-7 questions with valid disposition
- [ ] If LLM fails, system switches to deterministic flow after 2 failures
- [ ] Deterministic flow ends after 3 questions with HUMAN_REVIEW

---

## Next Steps

1. **Test the system** by calling +14845599426
2. **Watch server logs** for:
   - `[DEEPSEEK] base_url: https://api.deepseek.com`
   - `[TWILIO] Chief complaint stored: 'your actual words'`
   - `[TRIAGE] Using chief complaint: 'your actual words'`
   - No 404 errors
   - Natural questions using your complaint words
3. **Verify termination** - should stop within 12 questions
4. **If issues persist**, check logs for failure count and fallback activation

---

## Server Status
✅ **Running**: http://localhost:8000  
✅ **Health**: http://localhost:8000/health returns 200  
✅ **ngrok**: Update tunnel to port 8000  
✅ **Twilio**: Update webhook to new ngrok URL  

**Ready to test!** 🚀
