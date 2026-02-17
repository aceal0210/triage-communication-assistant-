# Quick Test Guide - Infinite Loop Fix

## 🎯 What to Test
The system should now:
1. ✅ Ask targeted questions from complaint-specific checklist
2. ✅ Stop when checklist complete (no infinite "anything else?")
3. ✅ Track progress (covered_items/remaining_items in logs)
4. ✅ Force stop at 12 questions maximum
5. ✅ Provide final disposition when stopping

---

## 📞 Test Call Procedure

### 1. Make Test Call
**Dial**: +14845599426

### 2. Follow Scripted Intake
```
Bot: "Hello, welcome to our medical triage service..."
You: [Listen and respond to greeting]

Bot: "May I have your name please?"
You: "John Smith"

Bot: "What is your age?"
You: "35"

Bot: "What is your sex, male or female?"
You: "Male"

Bot: "What is the main reason for your call today?"
You: "I have chest pain"  ← TRIGGERS DYNAMIC STAGE
```

### 3. Answer Dynamic Questions
The system should now ask 5-6 targeted questions about chest pain:

**Expected questions** (in this checklist-driven order):
1. "When did the chest pain start?" [onset]
2. "How severe is the pain on a scale of 1-10?" [severity]
3. "Does the pain move to your arm, jaw, or back?" [location_radiation]
4. "Are you having shortness of breath?" [sob]
5. "Are you sweating or feeling clammy?" [diaphoresis]
6. "Do you have any history of heart problems?" [cardiac_history]

**Then it should STOP** and provide disposition like:
> "Based on your symptoms, I recommend you go to the emergency department or call 911 immediately."

### 4. Monitor Logs
Watch the server logs for progress tracking:
```
[TRIAGE] Question count: 1/12
[TRIAGE] Complaint category: chest_pain
[TRIAGE] Covered items: ['onset']
[TRIAGE] Remaining items: ['severity', 'location_radiation', 'sob', 'diaphoresis', 'cardiac_history']
[TRIAGE] Stop flag: False
[TRIAGE] CONTINUING - Next question: How severe is the pain?

[TRIAGE] Question count: 2/12
[TRIAGE] Complaint category: chest_pain
[TRIAGE] Covered items: ['onset', 'severity']
[TRIAGE] Remaining items: ['location_radiation', 'sob', 'diaphoresis', 'cardiac_history']
...

[TRIAGE] Question count: 6/12
[TRIAGE] Covered items: ['onset', 'severity', 'location_radiation', 'sob', 'diaphoresis', 'cardiac_history']
[TRIAGE] Remaining items: []
[TRIAGE] Stop flag: True
[TRIAGE] STOPPING - Disposition: EMERGENCY
```

---

## 🧪 Additional Test Scenarios

### Test Case 1: Headache (Should stop after ~5 questions)
```
Chief complaint: "I have a headache"
Expected questions:
1. Did it come on suddenly?
2. How severe is it?
3. Any vision changes?
4. Any neck stiffness?
5. Any head injury?
→ STOPS with disposition: PCP or SAFE
```

### Test Case 2: Sore Throat (Should stop after ~4 questions)
```
Chief complaint: "I have a sore throat"
Expected questions:
1. When did it start?
2. How bad is it?
3. Any fever?
4. Any other symptoms?
→ STOPS with disposition: SAFE or PCP
```

### Test Case 3: Emergency Red Flag (Should stop immediately)
```
Chief complaint: "Severe chest pain and I can't breathe"
Expected: IMMEDIATE STOP with disposition: EMERGENCY
Bot: "This sounds like an emergency. Please call 911 or go to the nearest emergency department immediately."
```

### Test Case 4: Vague Answers (Should stop at 12 questions max)
```
Give unclear/vague answers to all questions
Expected: After 12 questions, force stop with HUMAN_REVIEW
Bot: "I'd like to connect you with a clinician who can help further assess your situation."
```

---

## ✅ Success Criteria

### PASS if:
- ✅ Interview ends with clear disposition
- ✅ No repetitive "anything else?" loops
- ✅ Questions follow logical checklist order
- ✅ Logs show remaining_items decreasing to []
- ✅ Stops within 12 questions
- ✅ Final message is clear and actionable

### FAIL if:
- ❌ Bot asks "Are there any other symptoms?" more than once
- ❌ Interview continues past 12 questions
- ❌ No final disposition provided
- ❌ Bot repeats same question (even rephrased)
- ❌ Logs show remaining_items stuck at same value
- ❌ Stop flag never becomes true

---

## 🐛 Troubleshooting

### If you still see infinite loop:
1. **Check server logs** - Look for JSON parsing errors
2. **Verify stop flag** - Should be true when remaining_items is []
3. **Check question count** - Should force stop at 12

### If it stops too early:
1. **Check covered_items** - LLM might be marking items too aggressively
2. **Verify checklist** - Category might have too few items
3. **Check confidence threshold** - Might be too low

### If JSON parsing fails:
1. **Look for "Failed to parse JSON"** in logs
2. **Check raw LLM response** in logs
3. **Verify system prompt** is correctly formatted
4. **Check temperature** (should be 0.3 for consistency)

---

## 📊 Log Analysis

### Good Example (working correctly):
```
[TRIAGE] Question count: 1/12
[TRIAGE] Complaint category: chest_pain
[TRIAGE] Covered items: ['onset']
[TRIAGE] Remaining items: ['severity', 'location_radiation', 'sob', 'diaphoresis', 'cardiac_history']
[TRIAGE] CONTINUING

[TRIAGE] Question count: 2/12
[TRIAGE] Covered items: ['onset', 'severity']
[TRIAGE] Remaining items: ['location_radiation', 'sob', 'diaphoresis', 'cardiac_history']
[TRIAGE] CONTINUING

[TRIAGE] Question count: 6/12
[TRIAGE] Covered items: ['onset', 'severity', 'location_radiation', 'sob', 'diaphoresis', 'cardiac_history']
[TRIAGE] Remaining items: []
[TRIAGE] Stop flag: True
[TRIAGE] STOPPING - Disposition: EMERGENCY
```

### Bad Example (still broken):
```
[TRIAGE] Question count: 8/12
[TRIAGE] Covered items: ['onset', 'severity', 'location']
[TRIAGE] Remaining items: ['onset', 'severity', 'location']  ← NOT DECREASING
[TRIAGE] Stop flag: False  ← NEVER BECOMES TRUE
[TRIAGE] CONTINUING

[TRIAGE] Question count: 9/12
[TRIAGE] Covered items: ['onset', 'severity', 'location']  ← STUCK
[TRIAGE] Remaining items: ['onset', 'severity', 'location']  ← STUCK
[TRIAGE] CONTINUING
... loops forever ...
```

---

## 🚀 Current Server Status

✅ Server running on http://localhost:8000  
✅ Health check: http://localhost:8000/health  
✅ ngrok tunnel: https://unmodishly-springiest-samantha.ngrok-free.dev  
✅ Twilio webhook configured  
✅ Infinite loop fix deployed  

**Ready to test!** 🎉

---

## 📞 Contact for Issues

If you encounter problems:
1. Check server logs in PowerShell window
2. Verify health endpoint returns 200
3. Ensure ngrok tunnel is active
4. Check Twilio webhook configuration

Phone number: +14845599426  
ngrok URL: https://unmodishly-springiest-samantha.ngrok-free.dev  
Webhook endpoints:
- Incoming: /api/v1/voice/incoming
- Gather: /api/v1/voice/gather
