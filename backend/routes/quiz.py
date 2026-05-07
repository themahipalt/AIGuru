"""
Quiz Route — /api/quiz

Generates adaptive quizzes using Gemma's structured output capability.
Quiz difficulty is automatically adjusted based on student's past performance.
"""

import logging
from fastapi import APIRouter, Request, HTTPException
from pydantic import BaseModel, Field
from typing import Optional

from services.function_calling import dispatch_function
from services.progress_service import ProgressService

logger = logging.getLogger("ai_guru.quiz")
router = APIRouter()


class QuizRequest(BaseModel):
    topic: str = Field(..., description="Topic to generate quiz on")
    difficulty: str = Field(default="medium", description="easy | medium | hard")
    num_questions: int = Field(default=5, ge=2, le=15)
    language: str = Field(default="English")
    student_id: str = Field(default="default_student")
    auto_difficulty: bool = Field(
        default=True,
        description="Auto-adjust difficulty based on student's past performance"
    )


class QuizResponse(BaseModel):
    topic: str
    difficulty: str
    language: str
    questions: list[dict]
    total_questions: int
    auto_adjusted: bool


@router.post("/generate", response_model=QuizResponse)
async def generate_quiz(request: Request, body: QuizRequest):
    """
    Generate a curriculum-aligned multiple-choice quiz.

    Auto-difficulty: reads past performance and adjusts difficulty:
    - mastery > 0.8 → hard
    - mastery 0.5–0.8 → medium
    - mastery < 0.5 → easy
    """
    model_service = request.app.state.model_service

    # Auto-adjust difficulty from progress
    final_difficulty = body.difficulty
    auto_adjusted = False

    if body.auto_difficulty:
        progress_svc = ProgressService()
        student_data = progress_svc.get_progress(body.student_id)
        topic_data = student_data["topics"].get(body.topic.lower().replace(" ", "_"), {})
        mastery = topic_data.get("mastery", 0.5)

        if mastery > 0.8:
            final_difficulty = "hard"
            auto_adjusted = True
        elif mastery < 0.4:
            final_difficulty = "easy"
            auto_adjusted = True

    # Call the generate_quiz function tool
    try:
        result = await dispatch_function(
            "generate_quiz",
            {
                "topic": body.topic,
                "difficulty": final_difficulty,
                "num_questions": body.num_questions,
                "language": body.language,
            },
            model_service=model_service,
        )
    except Exception as e:
        logger.error(f"Quiz generation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Quiz generation failed: {str(e)}")

    questions = result.get("questions", [])
    if not questions:
        raise HTTPException(status_code=500, detail="Model returned empty quiz. Please retry.")

    logger.info(f"Quiz generated: topic={body.topic} difficulty={final_difficulty} n={len(questions)}")

    return QuizResponse(
        topic=result.get("topic", body.topic),
        difficulty=final_difficulty,
        language=body.language,
        questions=questions,
        total_questions=len(questions),
        auto_adjusted=auto_adjusted,
    )
