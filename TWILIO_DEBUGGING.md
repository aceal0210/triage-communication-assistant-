# Twilio Debugging Guide

## ✅ Server is Working!
The endpoints tested successfully:
- `/api/v1/voice/incoming` ✅ Returns TwiML greeting
- `/api/v1/voice/gather` ✅ Processes speech and advances stages

## 🔍 Most Likely Issues

### 1. ngrok Not Running
**Symptom**: "Application error has occurred"  
**Fix**: Start ngrok in a separate terminal
```powershell
ngrok http 8000
```

### 2. Wrong Webhook URL in Twilio
**Check**: Go to https://console.twilio.com/us1/develop/phone-numbers/manage/incoming
- Select: +1 (484) 559-9426
- Check "A CALL COMES IN" URL

**Should be**: `https://YOUR-NGROK-URL.ngrok.io/api/v1/voice/incoming`  
**Example**: `https://abc123-45-67-89-10.ngrok-free.app/api/v1/voice/incoming`

**Common mistakes**:
- ❌ `http://` (must be `https://`)
- ❌ Missing `/api/v1/voice/incoming`
- ❌ Old ngrok URL (ngrok URLs expire when you restart)
- ❌ Wrong port or domain

### 3. ngrok Session Expired
ngrok free tier sessions expire. Restart ngrok and update Twilio webhook URL.

## 📋 Step-by-Step Fix

### Step 1: Verify Server is Running
```powershell
# Check if server responds
Invoke-WebRequest http://localhost:8000/health -UseBasicParsing
```
Expected: `{"status":"healthy","sessions":0}`

### Step 2: Start ngrok (if not running)
```powershell
# In a NEW terminal window
ngrok http 8000
```

You'll see output like:
```
Session Status    online
Forwarding        https://abc123-45-67-89-10.ngrok-free.app -> http://localhost:8000
```

**Copy the HTTPS URL** (e.g., `https://abc123-45-67-89-10.ngrok-free.app`)

### Step 3: Update Twilio Webhook
1. Go to: https://console.twilio.com/us1/develop/phone-numbers/manage/incoming
2. Click on: **+1 (484) 559-9426**
3. Under **Voice Configuration** → **A CALL COMES IN**:
   - Select: **Webhook**
   - URL: `https://YOUR-NGROK-URL.ngrok.io/api/v1/voice/incoming`
   - Method: **POST**
4. Click **Save**

### Step 4: Test ngrok URL
```powershell
# Replace with your actual ngrok URL
$ngrokUrl = "https://abc123-45-67-89-10.ngrok-free.app"
Invoke-WebRequest "$ngrokUrl/health" -UseBasicParsing
```

Expected: Should return health check response

### Step 5: Call Again
Call **+1 (484) 559-9426** - should work now!

## 🎯 Quick Test After Each Change

After updating Twilio webhook, test immediately:
```powershell
# Test the webhook URL you configured in Twilio
$webhookUrl = "https://YOUR-NGROK-URL.ngrok.io/api/v1/voice/incoming"
Invoke-WebRequest $webhookUrl -Method POST -Body "CallSid=TEST" -ContentType "application/x-www-form-urlencoded" -UseBasicParsing
```

Should return TwiML XML starting with `<?xml version="1.0"...>`

## 📊 Check Server Logs

Watch the PowerShell window where uvicorn is running. When you call, you should see:
```
INFO:     POST /api/v1/voice/incoming
[TWILIO] Incoming call: CA1234567890
Created session abc123 for call CA1234567890
```

If you don't see these logs when you call, the issue is with ngrok/Twilio configuration.

## 🚨 If Still Not Working

### Check ngrok Inspector
1. Open http://127.0.0.1:4040 in your browser
2. This shows all requests coming through ngrok
3. When you call, you should see POST requests to `/api/v1/voice/incoming`
4. Click on a request to see full details and any errors

### Check Twilio Debugger
1. Go to: https://console.twilio.com/us1/monitor/logs/debugger
2. Look for errors related to your phone number
3. Check the "Error Code" column for details

### Common Twilio Error Codes
- **11200**: HTTP request failure (ngrok not running or wrong URL)
- **11205**: HTTP connection failure (server not reachable)
- **12100**: Document parse failure (invalid TwiML - shouldn't happen with our code)

## ✅ Success Indicators

When working correctly, you'll see:
1. ✅ Server logs show incoming call
2. ✅ ngrok inspector shows POST to `/incoming`
3. ✅ You hear the greeting on the phone
4. ✅ Questions progress through stages
5. ✅ No "application error" message

## 🔧 Emergency Reset

If completely stuck:
```powershell
# 1. Stop everything
Get-Process | Where-Object {$_.ProcessName -match "python|ngrok"} | Stop-Process -Force

# 2. Restart server
cd "c:\Users\QTene\Hackathon Project"
$env:DEEPSEEK_API_KEY = "sk-8749f1c8dbe24ba096505d5ae758a0e9"
.\.venv\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8000

# 3. In NEW terminal, restart ngrok
ngrok http 8000

# 4. Update Twilio with NEW ngrok URL
# 5. Try calling again
```

---

**Most likely fix**: Just restart ngrok and update the webhook URL in Twilio! 🎯
