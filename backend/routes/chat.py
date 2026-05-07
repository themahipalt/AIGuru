"""
Chat Route — /api/chat

Main conversational endpoint. Pipeline:
1. Retrieve relevant context from RAG (offline knowledge base)
2. Build augmented prompt with context + safety guardrails
3. Generate response from Gemma
4. Apply confidence check and safety filter
5. Return response with metadata
"""

import logging
from fastapi import APIRouter, Request, HTTPException
from pydantic import BaseModel, Field
from typing import Optional

from prompts.templates import build_chat_prompt, SAFETY_SYSTEM_PROMPT
from services.safety import check_safety, add_fallback_if_needed

logger = logging.getLogger("ai_guru.chat")
router = APIRouter()


# ─── Request / Response Schemas ───────────────────────────────────────────────

class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000, description="Student's question")
    student_id: str = Field(default="default_student", description="Unique student ID")
    language: str = Field(default="English", description="Response language")
    subject: Optional[str] = Field(default=None, description="Hint for subject area")
    conversation_history: list[dict] = Field(
        default=[],
        description="Previous turns [{role: 'user'|'assistant', content: str}]"
    )


class ChatResponse(BaseModel):
    response: str
    sources: list[dict]          # RAG sources used
    confidence: float            # 0.0–1.0
    subject_detected: str
    language: str
    fallback_used: bool          # True if model confidence was too low
    student_id: str


# ─── Endpoint ─────────────────────────────────────────────────────────────────

@router.post("/", response_model=ChatResponse)
async def chat(request: Request, body: ChatRequest):
    """
    Main chat endpoint with RAG augmentation and safety guardrails.

    The AI Guru responds as a patient, encouraging teacher who adapts
    explanations to the student's level and preferred language.
    """
    model_service = request.app.state.model_service
    rag_service = request.app.state.rag_service

    # Step 1: Retrieve relevant knowledge chunks
    rag_chunks = await rag_service.retrieve(body.message)
    context = rag_service.build_context_string(rag_chunks)

    # Step 2: Build the augmented prompt
    prompt = build_chat_prompt(
        user_message=body.message,
        context=context,
        conversation_history=body.conversation_history,
        language=body.language,
        subject=body.subject,
    )

    # Step 3: Generate response from Gemma
    try:
        raw_response = await model_service.generate(
            prompt=prompt,
            system_prompt=SAFETY_SYSTEM_PROMPT,
            temperature=0.7,
            max_new_tokens=600,
        )
    except Exception as e:
        logger.error(f"Model generation failed: {e}")
        raise HTTPException(status_code=500, detail="Model generation failed. Please retry.")

    # Step 4: Safety check + confidence estimation
    safety_result = check_safety(raw_response, body.message)
    final_response, fallback_used = add_fallback_if_needed(
        raw_response,
        confidence=safety_result["confidence"],
        language=body.language,
    )

    # Extract source metadata for frontend
    sources = [
        {"source": c.get("source", ""), "score": round(c.get("score", 0), 3)}
        for c in rag_chunks
    ]

    logger.info(
        f"Chat: student={body.student_id} lang={body.language} "
        f"confidence={safety_result['confidence']:.2f} fallback={fallback_used}"
    )

    return ChatResponse(
        response=final_response,
        sources=sources,
        confidence=safety_result["confidence"],
        subject_detected=safety_result.get("subject", "general"),
        language=body.language,
        fallback_used=fallback_used,
        student_id=body.student_id,
    )
