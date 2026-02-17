# Twilio Webhook Timeout Fix

## Problem Diagnosis
**Symptom**: Call reaches end, caller hears "We're sorry, an application error has occurred" even though server logs show "Sending final response" successfully.

**Root Cause**: Handoff report generation took ~19 seconds, exceeding Twilio's webhook timeout (~15 seconds). Server logged "success" because it completed work, but Twilio had already timed out waiting for TwiML response.

## Solution: Respond-First Pattern
Implemented FastAPI BackgroundTasks to return TwiML immediately, then generate reports asynchronously.

### Code Changes

#### 1. Added BackgroundTasks Import
```python
from fastapi import APIRouter, Request, Form, HTTPException, BackgroundTasks
```

#### 2. Created Background Report Generator
```python
async def generate_handoff_report_background(session_id, session_metadata, conversation_history, triage_result):
    """
    Runs AFTER TwiML response is sent to Twilio.
    Prevents webhook timeout by moving slow LLM calls out of request path.
    """
```

#### 3. Refactored stop_intake Handler
**Before**: 
- Stop detected → Generate handoff report (19s) → Return TwiML
- Twilio times out during report generation

**After**:
- Stop detected → Prepare final_message → Return TwiML immediately (<1s)
- Schedule background task for report generation
- Twilio receives response in time

#### 4. Added Response Logging
```python
logger.info(f"[TWILIO] Returning TwiML (length={len(twiml)}): {twiml[:300]}...")
```
This confirms TwiML is being sent and what format it's in.

### Key Improvements

1. **Immediate TwiML Response**: 
   - Final message prepared instantly from `triage_result.next_question`
   - Fallback messages for edge cases (empty/None)
   - XML escaping with `saxutils.escape()` for safety

2. **Background Report Generation**:
   - Uses `background_tasks.add_task()`
   - Runs after HTTP response is sent
   - Failures logged but don't affect call completion

3. **Proper Timeout Handling**:
   - Empty speech → Redirect with retry prompt (no hangup)
   - MAX_QUESTIONS → Fallback message + immediate response
   - LLM failure → Fallback message + immediate response

## Verification in Twilio Console

### Where to Check
1. Go to Twilio Console → Monitor → Logs → Calls
2. Find your test call
3. Click to view details → "Request Inspector"

### What to Look For

#### Success Indicators ✅
- All webhook requests show HTTP 200
- Response times < 15 seconds
- No error codes (11200, 12200, 30000 series)
- "TwiML" section shows valid XML with `<Say>` and `<Hangup>`

#### Failure Indicators ❌
- **Error 11200**: "HTTP retrieval failure" - webhook timeout
- **Error 12200**: "Schema validation warning" - malformed TwiML
- **Error 30000**: "Generic error" - application error
- Response time > 15s on final webhook

### Server Logs to Monitor
```
[TWILIO] Stopping intake for session <id>: EMERGENCY
[TWILIO] Final message: Based on your symptoms...
[TWILIO] Scheduling background handoff report generation
[TWILIO] Finalizing session <id>
[TWILIO] Returning TwiML (length=XXX): <?xml version="1.0"...
[BACKGROUND] Generating handoff report for session <id>
[BACKGROUND] Handoff report saved: reports/<id>.json
```

Notice the order: TwiML logged first, THEN background report.

## Edge Cases Handled

1. **Empty Speech Result**: 
   - Twilio sends no `SpeechResult` parameter
   - App says "Sorry, I didn't catch that. Can you please repeat your answer?"
   - Redirects back to same question
   - No hangup, no crash

2. **MAX_QUESTIONS Exceeded**:
   - Forces HUMAN_REVIEW disposition
   - Returns fallback message immediately
   - Background report still generated

3. **DeepSeek LLM Failure**:
   - Fallback TriageResult with generic message
   - Always returns valid TwiML
   - Never leaves Twilio hanging

4. **None/Empty final_message**:
   - Detected with: `if not patient_summary or len(patient_summary.strip()) == 0`
   - Falls back to disposition-specific message
   - EMERGENCY → "call 911"
   - Others → "nurse will contact you"

## Testing Checklist

- [ ] Call system with EMERGENCY scenario (chest pain)
- [ ] Verify final message plays completely
- [ ] Check server logs for background report generation
- [ ] Verify `reports/<session_id>.json` exists after call
- [ ] Check Twilio Console for no timeout errors
- [ ] Test empty speech result (stay silent) - should retry
- [ ] Test MAX_QUESTIONS scenario - should complete gracefully
- [ ] Verify all responses < 15 seconds in Twilio logs

## Performance Impact

**Before**:
- Webhook response time: ~19 seconds (timeout risk)
- Twilio error rate: High on EMERGENCY calls

**After**:
- Webhook response time: <1 second (safe margin)
- Report generation: Still ~19s but in background
- Twilio error rate: Should be 0%

## Minimal Design Philosophy

This fix:
- ✅ Changes only webhook response timing
- ✅ Keeps all existing functionality (reports still generated)
- ✅ Uses FastAPI built-in BackgroundTasks (no new dependencies)
- ✅ Maintains existing log format for compatibility
- ❌ Does NOT redesign the entire application
- ❌ Does NOT change report content/format
- ❌ Does NOT require database or queue infrastructure

## Future Enhancements (Optional)

If you want production-grade async processing:
1. **StatusCallback**: Configure Twilio to ping a separate endpoint when call ends
2. **Celery/RQ**: Move report generation to task queue
3. **Webhook Retry**: Handle Twilio retries on 5xx errors
4. **Report Cache**: Check if report already exists before regenerating

But for current needs, FastAPI BackgroundTasks is sufficient.
