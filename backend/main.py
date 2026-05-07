"""
AI Guru - Main FastAPI Application Entry Point
Offline Personal Teacher for Bharat
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
import logging
import os

from routes import chat, quiz, evaluate, progress, speech
from services.model_service import ModelService
from services.rag_service import RAGService

# Configure structured logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("ai_guru")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan handler.
    Initializes AI model and RAG pipeline on startup,
    and cleanly shuts them down on exit.
    """
    logger.info("🚀 Starting AI Guru backend...")

    # Initialize the Gemma model service (loads quantized model into memory)
    app.state.model_service = ModelService()
    await app.state.model_service.initialize()

    # Initialize RAG service (loads FAISS index + knowledge base)
    app.state.rag_service = RAGService()
    await app.state.rag_service.initialize()

    logger.info("✅ AI Guru is ready to teach!")
    yield

    # Graceful shutdown
    logger.info("🛑 Shutting down AI Guru...")
    await app.state.model_service.shutdown()


# Create FastAPI app with metadata for hackathon demo
app = FastAPI(
    title="AI Guru - Offline Personal Teacher for Bharat",
    description=(
        "An AI-powered offline education platform using Gemma 4. "
        "Supports multilingual voice-based adaptive learning for rural students."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

# CORS configuration — allows Angular dev server and production build
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:4200",   # Angular dev server
        "http://localhost:8080",   # Production static serve
        "http://127.0.0.1:4200",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API routes
app.include_router(chat.router,     prefix="/api/chat",     tags=["Chat"])
app.include_router(quiz.router,     prefix="/api/quiz",     tags=["Quiz"])
app.include_router(evaluate.router, prefix="/api/evaluate", tags=["Evaluate"])
app.include_router(progress.router, prefix="/api/progress", tags=["Progress"])
app.include_router(speech.router,   prefix="/api/speech",   tags=["Speech"])


@app.get("/api/health", tags=["Health"])
async def health_check():
    """Health check endpoint for monitoring and demo verification."""
    return {
        "status": "healthy",
        "app": "AI Guru",
        "version": "1.0.0",
        "offline_capable": True,
    }


@app.get("/", tags=["Root"])
async def root():
    return {
        "message": "Welcome to AI Guru — Offline Personal Teacher for Bharat 🇮🇳",
        "docs": "/api/docs",
    }
