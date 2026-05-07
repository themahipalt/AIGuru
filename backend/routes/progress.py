"""
Progress Route — /api/progress

Student learning progress dashboard data endpoints.
"""

import logging
from fastapi import APIRouter, Request
from pydantic import BaseModel

from services.progress_service import ProgressService

logger = logging.getLogger("ai_guru.progress")
router = APIRouter()


class ProgressResponse(BaseModel):
    student_id: str
    overall_accuracy: float
    total_questions_answered: int
    session_count: int
    weak_areas: list[str]
    topics: dict


class NextTopicResponse(BaseModel):
    current_topic: str
    suggested_next_topic: str
    reason: str


@router.get("/{student_id}", response_model=ProgressResponse)
async def get_progress(student_id: str):
    """Get full learning progress for a student."""
    svc = ProgressService()
    return svc.get_progress(student_id)


@router.get("/{student_id}/next-topic", response_model=NextTopicResponse)
async def get_next_topic(student_id: str, current_topic: str = ""):
    """Get the next recommended topic for a student."""
    svc = ProgressService()
    next_topic = svc.suggest_next_topic(student_id, current_topic)
    return {
        "current_topic": current_topic,
        "suggested_next_topic": next_topic,
        "reason": f"Based on your learning history, {next_topic} is the optimal next step.",
    }


@router.delete("/{student_id}/reset")
async def reset_progress(student_id: str):
    """Reset all progress for a student (useful for fresh starts)."""
    import json
    from pathlib import Path
    from services.progress_service import PROGRESS_FILE

    if PROGRESS_FILE.exists():
        data = json.loads(PROGRESS_FILE.read_text(encoding="utf-8"))
        if student_id in data:
            del data[student_id]
            PROGRESS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")

    return {"message": f"Progress reset for student: {student_id}"}
