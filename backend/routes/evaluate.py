"""
Evaluate Route — /api/evaluate

Evaluates student quiz answers, generates feedback, and updates progress.
"""

import logging
from fastapi import APIRouter, Request, HTTPException
from pydantic import BaseModel, Field

from services.function_calling import dispatch_function
from services.progress_service import ProgressService

logger = logging.getLogger("ai_guru.evaluate")
router = APIRouter()


class EvaluateRequest(BaseModel):
    quiz: list[dict] = Field(..., description="Original quiz questions with correct answers")
    user_answers: list[str] = Field(..., description="Student's selected answers (A/B/C/D)")
    topic: str = Field(default="")
    student_id: str = Field(default="default_student")
    language: str = Field(default="English")


class EvaluateResponse(BaseModel):
    score: int                    # 0–100
    correct: int
    total: int
    grade: str
    overall_feedback: str
    improvement_tips: list[str]
    strong_areas: list[str]
    weak_areas: list[str]
    question_feedback: list[dict]
    next_topic_suggestion: str


@router.post("/", response_model=EvaluateResponse)
async def evaluate_answers(request: Request, body: EvaluateRequest):
    """
    Evaluate answers, generate detailed feedback, and update learning progress.
    """
    model_service = request.app.state.model_service
    progress_svc = ProgressService()

    if len(body.user_answers) != len(body.quiz):
        raise HTTPException(
            status_code=400,
            detail=f"Answer count mismatch: got {len(body.user_answers)}, expected {len(body.quiz)}"
        )

    # Evaluate via function calling
    try:
        result = await dispatch_function(
            "evaluate_answers",
            {
                "quiz": body.quiz,
                "user_answers": body.user_answers,
                "topic": body.topic,
            },
            model_service=model_service,
        )
    except Exception as e:
        logger.error(f"Evaluation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Evaluation failed: {str(e)}")

    # Update progress tracker
    progress_svc.record_quiz_result(
        student_id=body.student_id,
        topic=body.topic,
        score=result.get("score", 0),
        correct=result.get("correct", 0),
        total=result.get("total", len(body.quiz)),
    )

    # Get next topic suggestion
    next_topic = progress_svc.suggest_next_topic(body.student_id, body.topic)

    logger.info(
        f"Evaluation: student={body.student_id} topic={body.topic} "
        f"score={result.get('score')} next={next_topic}"
    )

    return EvaluateResponse(
        score=result.get("score", 0),
        correct=result.get("correct", 0),
        total=result.get("total", len(body.quiz)),
        grade=result.get("grade", "N/A"),
        overall_feedback=result.get("overall_feedback", ""),
        improvement_tips=result.get("improvement_tips", []),
        strong_areas=result.get("strong_areas", []),
        weak_areas=result.get("weak_areas", []),
        question_feedback=result.get("question_feedback", []),
        next_topic_suggestion=next_topic,
    )
