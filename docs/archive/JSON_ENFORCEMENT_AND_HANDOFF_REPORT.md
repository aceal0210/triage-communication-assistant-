# JSON Enforcement & Handoff Report Implementation

## Summary
Implemented strict JSON enforcement for DeepSeek responses and comprehensive end-of-call handoff report generation.

## Changes Made

### 1. JSON Enforcement in LLM_a/deepseek_client.py

**Problem**: DeepSeek sometimes returns plain text instead of required JSON, causing fallback loops.

**Solution**:
- Added `response_format={"type": "json_object"}` to force JSON output
- Implemented 2-step recovery mechanism:
  1. If initial call returns non-JSON, invoke `_attempt_json_repair()` 
  2. Repair call uses strict schema prompt with temperature=0.1
  3. Only after repair fails does system use fallback questions
- Added comprehensive JSON parsing with error handling

**Key Methods Added**:
- `async def _attempt_json_repair(messages, bad_content)` - Repair mechanism for non-JSON responses

**Code Changes**:
```python
# Lines 231-248: Added JSON enforcement
try:
    response = await self.client.chat.completions.create(
        model=self.model,
        messages=messages,
        max_tokens=500,
        temperature=0.3,
        response_format={"type": "json_object"}  # Enforce JSON
    )
except Exception as json_format_error:
    # Fallback if response_format not supported
    response = await self.client.chat.completions.create(
        model=self.model,
        messages=messages,
        max_tokens=500,
        temperature=0.3
    )
```

### 2. End-of-Call Handoff Report in LLM_a/deepseek_client.py

**Purpose**: Generate nurse/physician-ready triage handoff documentation.

**Key Method Added**:
```python
async def generate_handoff_report(
    session_id: str, 
    session_metadata: dict, 
    conversation_history: list[dict], 
    triage_result: TriageResult
) -> dict
```

**Outputs**:
1. **SBAR Note** (plain text):
   - **S (Situation)**: Patient identifiers, chief complaint, disposition
   - **B (Background)**: Relevant history, onset/duration, medications
   - **A (Assessment)**: Key positives/negatives, red flags, complaint category
   - **R (Recommendation)**: Advised action (ER/urgent/PCP/self-care), safety instructions

2. **Structured JSON** with fields:
   ```json
   {
     "patient": {"name": "...", "age": "...", "sex": "..."},
     "chief_complaint": "...",
     "onset_duration": "...",
     "severity_0_10": "...",
     "key_symptoms_positive": [],
     "key_symptoms_negative": [],
     "red_flags": {"present": false, "items": []},
     "risk_factors": [],
     "disposition": {"level": "...", "rationale": "..."},
     "caller_quotes": [],
     "recommended_next_steps": "..."
   }
   ```

**Data Integrity**: 
- Only includes information actually discussed in call
- Uses null/"unknown" for missing data
- No hallucinations - grounded in conversation history

### 3. Integration in twilio_a/routes.py

**Changes**:
1. Added imports for Path, json, datetime
2. Created `reports/` directory on startup
3. Integrated handoff report generation when `triage_result.stop_intake=True`
4. Saves reports to:
   - `reports/{session_id}.json` - Structured data
   - `reports/{session_id}.txt` - SBAR note with metadata

**Code Changes** (lines ~270-295):
```python
# Generate handoff report before finalizing
try:
    logger.info(f"[TWILIO] Generating handoff report for session {session_id}")
    handoff_report = await deepseek.generate_handoff_report(
        session_id=session_id,
        session_metadata=session.metadata,
        conversation_history=[...],
        triage_result=triage_result
    )
    
    # Save reports
    report_json_path = REPORTS_DIR / f"{session_id}.json"
    report_txt_path = REPORTS_DIR / f"{session_id}.txt"
    
    with open(report_json_path, "w") as f:
        json.dump(handoff_report["structured"], f, indent=2)
    
    with open(report_txt_path, "w") as f:
        f.write(f"Triage Handoff Report\\n")
        f.write(f"Session ID: {session_id}\\n")
        f.write(f"Generated: {datetime.now().isoformat()}\\n")
        f.write("="*80 + "\\n\\n")
        f.write(handoff_report["sbar"])
    
    logger.info(f"[TWILIO] Handoff report saved: {report_json_path}")
except Exception as report_error:
    logger.error(f"[TWILIO] Failed to generate handoff report: {report_error}")
```

### 4. Reports API Endpoint

**New Endpoint**: `GET /api/v1/voice/reports/{session_id}`

**Returns**:
```json
{
  "session_id": "...",
  "structured": {...},
  "sbar": "...",
  "report_files": {
    "json": "reports/session_id.json",
    "txt": "reports/session_id.txt"
  }
}
```

**Error Handling**:
- 404 if report not found
- 500 for server errors
- Logs all errors with full traceback

## Files Modified

1. **LLM_a/deepseek_client.py**
   - Added `_attempt_json_repair()` method
   - Modified `get_triage_decision()` to enforce JSON with retry
   - Added `generate_handoff_report()` method
   - Lines changed: ~231-248 (JSON enforcement), ~320-425 (handoff report)

2. **twilio_a/routes.py**
   - Added imports: Path, json, datetime
   - Created REPORTS_DIR on startup
   - Integrated handoff generation in `handle_gather()`
   - Added `get_report()` endpoint
   - Lines changed: ~1-18 (imports), ~270-310 (handoff integration), ~350-395 (reports endpoint)

## Testing Checklist

### JSON Enforcement Testing
- [ ] Call +14845599426 and complete a full triage
- [ ] Check logs for "[TRIAGE] Calling DeepSeek" - should see successful JSON parsing
- [ ] If non-JSON returned, verify "[TRIAGE] Repair successful" appears
- [ ] Verify no "[TRIAGE] No valid JSON found, using fallback" errors (or very few)

### Handoff Report Testing
- [ ] Complete a triage call until disposition
- [ ] Verify logs show "[TWILIO] Generating handoff report for session..."
- [ ] Verify logs show "[TWILIO] Handoff report saved: reports/..."
- [ ] Check `reports/` directory contains .json and .txt files
- [ ] Open .txt file - verify SBAR format with S/B/A/R sections
- [ ] Open .json file - verify all fields present, no hallucinated data
- [ ] Test API: `GET http://localhost:8000/api/v1/voice/reports/{session_id}`
- [ ] Verify API returns both SBAR and structured data

### Error Handling Testing
- [ ] Test GET endpoint with invalid session_id - verify 404 response
- [ ] Simulate LLM failure during report generation - verify fallback report created
- [ ] Check logs for error handling messages

## Expected Behavior

### Successful Call Flow:
1. Caller completes triage → DeepSeek returns JSON with `stop: true`
2. System generates handoff report (SBAR + JSON)
3. Reports saved to `reports/{session_id}.json` and `.txt`
4. Patient receives summary message
5. Call ends
6. Clinician can retrieve report via API or file system

### JSON Enforcement:
- First call attempts JSON enforcement
- If non-JSON returned, immediate repair attempt
- Repair call uses strict schema and low temperature
- Only after both fail does fallback trigger
- Logs clearly indicate JSON parse success/failure/repair

### Report Quality:
- SBAR note should be clinical, concise, and accurate
- Only includes information from actual conversation
- Missing data marked as "not assessed" or null
- No fabricated symptoms or history
- Clear disposition and recommended action

## Notes

- Reports directory created automatically on server startup
- All reports timestamped with ISO format
- Session metadata includes `handoff_report_generated: true/false`
- Error handling ensures call completion even if report generation fails
- Reports persist indefinitely (add cleanup job if needed)
