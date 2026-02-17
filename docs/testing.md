# 🚀 QUICK REFERENCE: Testing Your Phone Triage System

## ⚡ Fastest Path to Testing

### 1. Start Backend (30 seconds)
```powershell
cd "c:\Users\QTene\Hackathon Project"
.\.venv\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8000
```

Wait for: `INFO:     Uvicorn running on http://0.0.0.0:8000`

### 2. Test Health (verify it's working)
```powershell
Invoke-WebRequest http://localhost:8000/health
```

Expected: `{"status":"healthy","sessions":0}`

---

## 📱 Test with Twilio (5 minutes)

### 1. Start ngrok (in NEW terminal)
```powershell
ngrok http 8000
```

Copy the HTTPS URL: `https://abc123.ngrok.io`

### 2. Configure Twilio
- Go to: https://console.twilio.com/
- Phone Numbers → Your Number → Voice Configuration
- **URL**: `https://abc123.ngrok.io/api/v1/voice/incoming`
- **Method**: POST
- Save

### 3. Make Test Call
Call your Twilio number. You'll hear:
1. Greeting + disclaimer
2. "Please spell your first name, then your last name"
3. Age question
4. Sex question
5. "What brings you in today?"
6. Follow-up questions based on complaint
7. Summary + goodbye

---

## 🧪 Test Scenarios

### Scenario 1: Cold (Non-urgent)
- **Complaint**: "I have a runny nose and cough"
- **Duration**: "2 days"
- **Severity**: "Mild, maybe 3 out of 10"
- **Expected**: PCP or SAFE disposition

### Scenario 2: Chest Pain (EMERGENCY)
- **Complaint**: "I have severe chest pain"
- **Location**: "Center of chest, going to my left arm"
- **Severity**: "9 out of 10"
- **Other symptoms**: "I'm sweating and short of breath"
- **Expected**: EMERGENCY → "Call 911 immediately"

### Scenario 3: Headache (Urgent)
- **Complaint**: "Severe headache"
- **Onset**: "Sudden, like a thunderclap"
- **Symptoms**: "Vision is blurry, feel weak"
- **Expected**: URGENT or EMERGENCY

---

## 🔍 Debugging

### Check Server Logs
Watch the terminal where you started uvicorn. Look for:
```
[TWILIO] Incoming call: CA1234567890
Created session abc123 for call CA1234567890
[TWILIO] Session abc123 current stage: NAME
[TRIAGE] Calling DeepSeek with 5 messages
[TRIAGE] Response: QUESTION: How severe is the chest pain...
```

### Common Issues

**"Sorry, I didn't catch that"**
- Speak more clearly
- Wait for the beep before speaking
- Check your phone's microphone

**Call drops immediately**
- Check server logs for Python errors
- Verify ngrok URL in Twilio is correct
- Make sure server is still running

**No webhook hits (no logs)**
- Check ngrok tunnel is still active
- Verify webhook URL in Twilio console
- Try calling `/health` via ngrok: `https://abc123.ngrok.io/health`

**"Session not found"**
- Session may have expired (60 min TTL)
- Restart the call

---

## 📊 Verify Session Data

### Get Health (see session count)
```powershell
Invoke-WebRequest http://localhost:8000/health
```

### Check Server Logs for Session ID
Look for: `Created session abc-123-def for call CA1234567890`

### Finalize Session (get clinician summary)
```powershell
$sessionId = "abc-123-def"  # Replace with actual session_id from logs
Invoke-WebRequest "http://localhost:8000/api/v1/intake/$sessionId/finalize" -Method POST
```

---

## 🎯 Key Endpoints

### Voice (Twilio)
- `POST /api/v1/voice/incoming` - Incoming call webhook
- `POST /api/v1/voice/gather` - Speech result webhook

### Text (Web UI)
- `POST /api/v1/intake/start` - Start session
- `POST /api/v1/intake/{session_id}/answer` - Submit answer
- `POST /api/v1/intake/{session_id}/finalize` - Get summaries

### Utility
- `GET /health` - Health check
- `GET /` - Root (API info)

---

## 🔧 Environment Check

### Required Env Vars
```powershell
# Check if set
$env:DEEPSEEK_BASE_URL
$env:DEEPSEEK_API_KEY
$env:DEEPSEEK_MODEL

# Set if missing
$env:DEEPSEEK_BASE_URL = "https://your-endpoint/v1"
$env:DEEPSEEK_API_KEY = "your-key"
$env:DEEPSEEK_MODEL = "deepseek-ai/DeepSeek-V3.2-Exp"
```

### Verify Dependencies
```powershell
pip list | Select-String "fastapi|uvicorn|openai|multipart"
```

Should see:
- fastapi
- uvicorn
- openai
- python-multipart

---

## 📞 Expected Call Flow

```
1. Ring ring...
2. 🎤 "Hello, welcome to the clinical triage assistant..."
   "This is a decision-support tool, not a diagnostic service."
   "If you are experiencing a life-threatening emergency, hang up and call 911."
   
3. 🎤 "Let's start with your name. Please spell your first name, then your last name."
   👤 "J-O-H-N D-O-E"
   
4. 🎤 "Thank you. What is your age?"
   👤 "45"
   
5. 🎤 "What is your biological sex?"
   👤 "Male"
   
6. 🎤 "What brings you in today?"
   👤 "I have chest pain"
   
7. 🎤 "Where exactly is the chest pain, and does it radiate?"
   👤 "Center of chest, going to my left arm"
   
8. 🎤 "How severe is the pain on a scale from 1 to 10?"
   👤 "9"
   
9. 🎤 "Do you have shortness of breath, sweating, or dizziness?"
   👤 "Yes, I'm sweating and short of breath"
   
10. 🎤 "IMPORTANT: This may be a medical emergency. Please hang up and call 911 immediately."
    *Click*
```

---

## 🎉 Success Indicators

✅ Server starts without errors
✅ `/health` returns 200
✅ ngrok tunnel shows active
✅ Twilio webhook configured correctly
✅ Call connects and you hear greeting
✅ Questions progress through stages
✅ Speech is recognized (even if not perfect)
✅ Call ends with summary
✅ Server logs show session creation and triage decisions

---

## 🆘 Emergency Commands

### Kill Server
```powershell
Get-Process | Where-Object {$_.ProcessName -eq "python"} | Stop-Process -Force
```

### Restart Server
```powershell
cd "c:\Users\QTene\Hackathon Project"
.\.venv\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### Check Port
```powershell
Get-NetTCPConnection -LocalPort 8000
```

### Kill ngrok
```powershell
Get-Process | Where-Object {$_.ProcessName -eq "ngrok"} | Stop-Process -Force
```

---

## 📚 More Info

- Full setup: [README_TWILIO.md](README_TWILIO.md)
- Implementation details: [IMPLEMENTATION_SUMMARY.md](IMPLEMENTATION_SUMMARY.md)
- Code documentation: See docstrings in `twilio_a/routes.py` and `LLM_a/deepseek_client.py`

---

**Happy Testing! 🚀**
