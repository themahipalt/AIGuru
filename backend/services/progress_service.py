"""
Progress Service — Adaptive Learning Tracker

Persists student performance data to a local JSON file (SQLite optional).
Tracks topics studied, quiz scores, weak areas, and generates
next-topic recommendations using a simple mastery algorithm.
"""

import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

logger = logging.getLogger("ai_guru.progress")

PROGRESS_FILE = Path(os.getenv("PROGRESS_FILE", "data/progress.json"))


class ProgressService:
    """
    Lightweight adaptive learning tracker.

    Data model per student:
    {
        "student_id": {
            "topics": {
                "photosynthesis": {
                    "attempts": 3,
                    "correct": 2,
                    "last_score": 80,
                    "mastery": 0.67,
                    "last_studied": "2024-01-01T10:00:00"
                }
            },
            "total_questions": 15,
            "total_correct": 10,
            "session_count": 3,
            "weak_areas": ["algebra", "chemical_reactions"]
        }
    }
    """

    def __init__(self):
        self._data: dict = {}
        self._load()

    def _load(self):
        """Load progress data from disk."""
        if PROGRESS_FILE.exists():
            try:
                self._data = json.loads(PROGRESS_FILE.read_text(encoding="utf-8"))
                logger.info(f"Loaded progress for {len(self._data)} students")
            except Exception as e:
                logger.warning(f"Could not load progress file: {e}")
                self._data = {}

    def _save(self):
        """Persist progress data to disk."""
        PROGRESS_FILE.parent.mkdir(parents=True, exist_ok=True)
        PROGRESS_FILE.write_text(
            json.dumps(self._data, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def _get_student(self, student_id: str) -> dict:
        """Get or create student record."""
        if student_id not in self._data:
            self._data[student_id] = {
                "topics": {},
                "total_questions": 0,
                "total_correct": 0,
                "session_count": 0,
                "weak_areas": [],
                "created_at": datetime.now().isoformat(),
            }
        return self._data[student_id]

    def record_quiz_result(
        self,
        student_id: str,
        topic: str,
        score: int,          # 0–100
        correct: int,
        total: int,
    ):
        """Update mastery and weak areas after a quiz."""
        student = self._get_student(student_id)
        student["session_count"] += 1
        student["total_questions"] += total
        student["total_correct"] += correct

        # Update per-topic record
        topics = student["topics"]
        if topic not in topics:
            topics[topic] = {"attempts": 0, "correct": 0, "last_score": 0, "mastery": 0.0}

        t = topics[topic]
        t["attempts"] += 1
        t["correct"] += correct
        t["last_score"] = score
        # Mastery = exponential moving average (weight recent performance more)
        t["mastery"] = round(0.3 * (score / 100) + 0.7 * t["mastery"], 3)
        t["last_studied"] = datetime.now().isoformat()

        # Rebuild weak areas: topics with mastery < 0.6
        student["weak_areas"] = [
            k for k, v in topics.items() if v["mastery"] < 0.6
        ]

        self._save()
        logger.info(f"Recorded quiz: student={student_id} topic={topic} score={score}")

    def get_progress(self, student_id: str) -> dict:
        """Return full progress report for a student."""
        student = self._get_student(student_id)
        total_q = student["total_questions"]
        total_c = student["total_correct"]
        overall_accuracy = round((total_c / total_q * 100) if total_q > 0 else 0, 1)

        return {
            "student_id": student_id,
            "overall_accuracy": overall_accuracy,
            "total_questions_answered": total_q,
            "session_count": student["session_count"],
            "weak_areas": student["weak_areas"],
            "topics": student["topics"],
        }

    def suggest_next_topic(self, student_id: str, current_topic: str) -> str:
        """
        Adaptive next-topic suggestion.

        Priority order:
        1. Weak areas (mastery < 0.6) that haven't been studied recently
        2. Logical curriculum progression from current topic
        3. Default to a new topic from the curriculum map
        """
        student = self._get_student(student_id)
        topics = student["topics"]
        weak_areas = student["weak_areas"]

        # Priority 1: Revisit weak areas
        if weak_areas:
            # Pick weakest area
            weakest = min(weak_areas, key=lambda t: topics.get(t, {}).get("mastery", 0))
            if weakest != current_topic:
                return weakest

        # Priority 2: Curriculum progression
        curriculum_flow = {
            "photosynthesis": "respiration",
            "respiration": "cell_division",
            "newton_laws": "gravitation",
            "gravitation": "work_energy",
            "french_revolution": "indian_independence",
            "indian_constitution": "democracy",
            "algebra": "geometry",
            "geometry": "trigonometry",
            "python_basics": "python_functions",
            "python_functions": "python_oop",
            "chemical_reactions": "acids_bases",
            "acids_bases": "periodic_table",
        }
        next_topic = curriculum_flow.get(current_topic.lower().replace(" ", "_"))
        if next_topic:
            return next_topic

        # Priority 3: Suggest unvisited topic
        all_topics = list(curriculum_flow.keys())
        for topic in all_topics:
            if topic not in topics:
                return topic

        return "revision"  # Full circle: revise everything
