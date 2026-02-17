@echo off
echo ========================================
echo Starting EDGE CARE Triage Server
echo ========================================
echo.

cd /d "c:\Users\QTene\Hackathon Project"

echo Setting environment variables...
set DEEPSEEK_API_KEY=sk-8749f1c8dbe24ba096505d5ae758a0e9
set DEEPSEEK_BASE_URL=https://api.deepseek.com
set DEEPSEEK_MODEL=deepseek-chat

echo.
echo Starting FastAPI server on port 8000...
echo Server will be available at: http://localhost:8000
echo.
echo Press Ctrl+C to stop the server
echo ========================================
echo.

".venv\Scripts\python.exe" -m uvicorn src.main:app --host 0.0.0.0 --port 8000 --reload

pause
