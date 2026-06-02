@echo off
:: VoxMate Services Auto-Start — idempotent, safe to run multiple times
:: Copy this file to start_services.bat and fill in your API key.

cd /d "D:\VoxMate-Samples"

:: ── 1. WSL TTS Server ──────────────────────────────────────────────
wsl bash -c "curl -s http://localhost:8765/health 2>/dev/null" | findstr "ok" >nul
if %errorlevel% equ 0 (
    echo WSL TTS server already running.
) else (
    echo Starting WSL TTS server...
    wsl bash -c "source ~/miniconda3/etc/profile.d/conda.sh && conda activate index-tts && export HF_ENDPOINT=https://hf-mirror.com && nohup python /mnt/d/VoxMate-Samples/tts_server.py --port 8765 > /dev/null 2>&1 & disown"

    :: Wait for model to load
    :wait_tts
    timeout /t 2 /nobreak >nul
    wsl bash -c "curl -s http://localhost:8765/health 2>/dev/null" | findstr "ok" >nul
    if %errorlevel% neq 0 goto wait_tts
    echo WSL TTS server ready.
)

:: ── 2. Windows FastAPI ──────────────────────────────────────────────
curl -s http://localhost:8000/health 2>nul | findstr "ok" >nul
if %errorlevel% equ 0 (
    echo FastAPI server already running.
) else (
    echo Starting FastAPI server...
    start /min cmd /c "cd /d D:\VoxMate-Samples\voxmate_server && set DEEPSEEK_API_KEY=YOUR_DEEPSEEK_API_KEY_HERE && python -m uvicorn main:app --host 0.0.0.0 --port 8000"
    echo FastAPI server started.
)

echo VoxMate services are live.
