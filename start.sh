#!/bin/bash
# AI Guru — Linux/Mac Quick Start Script

set -e

echo ""
echo "======================================================"
echo " AI GURU - Offline Personal Teacher for Bharat 🇮🇳"
echo "======================================================"
echo ""

# Check for .env
if [ ! -f "backend/.env" ]; then
    cp backend/.env.example backend/.env
    echo "[ACTION REQUIRED] Edit backend/.env and add your HUGGINGFACE_TOKEN"
    echo "Then run: ./start.sh"
    exit 1
fi

# Start backend
echo "[1/2] Starting FastAPI backend..."
cd backend
source venv/bin/activate 2>/dev/null || (python -m venv venv && source venv/bin/activate)
uvicorn main:app --reload --port 8000 &
BACKEND_PID=$!
cd ..

# Give backend time to load
echo "Waiting for backend to initialize (model loading takes 30-60 seconds)..."
sleep 10

# Start frontend
echo "[2/2] Starting Angular frontend..."
cd frontend
ng serve &
FRONTEND_PID=$!
cd ..

echo ""
echo "======================================================"
echo " Backend:  http://localhost:8000/api/docs"
echo " Frontend: http://localhost:4200"
echo " Press Ctrl+C to stop both servers"
echo "======================================================"

# Wait and handle Ctrl+C
trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; echo 'Stopped.'; exit" INT
wait
