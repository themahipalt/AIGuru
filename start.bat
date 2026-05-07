@echo off
REM AI Guru — Windows Quick Start Script
REM Run this from the AIGuru root directory

echo.
echo ======================================================
echo  AI GURU - Offline Personal Teacher for Bharat
echo ======================================================
echo.

REM Check if .env exists
if not exist backend\.env (
    echo [SETUP] Copying .env.example to backend\.env
    copy backend\.env.example backend\.env
    echo.
    echo [ACTION REQUIRED] Edit backend\.env and add your HUGGINGFACE_TOKEN
    echo Then run this script again.
    pause
    exit /b 1
)

REM Start backend in a new window
echo [1/2] Starting FastAPI backend on port 8000...
start "AI Guru Backend" cmd /k "cd backend && venv\Scripts\activate && uvicorn main:app --reload --port 8000"

REM Wait for backend to start
timeout /t 5 /nobreak >nul

REM Start frontend
echo [2/2] Starting Angular frontend on port 4200...
start "AI Guru Frontend" cmd /k "cd frontend && ng serve --open"

echo.
echo ======================================================
echo  AI Guru is starting!
echo  Backend:  http://localhost:8000/api/docs
echo  Frontend: http://localhost:4200
echo ======================================================
echo.
pause
