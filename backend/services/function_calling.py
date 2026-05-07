"""
Function Calling System — Structured AI Tools

Implements the three core educational tools that Gemma calls via structured output:
  - generate_quiz(topic, difficulty, num_questions)
  - evaluate_answers(quiz, user_answers)
  - suggest_next_topic(user_progress)

Each function has a Pydantic schema + handler that the model dispatcher calls.
"""

import logging
from typing import Any
from pydantic import BaseModel

logger = logging.getLogger("ai_guru.functions")


# ─── Pydantic Schemas ─────────────────────────────────────────────────────────

class GenerateQuizArgs(BaseModel):
    topic: str
    difficulty: str = "medium"   # easy | medium | hard
    num_questions: int = 5
    language: str = "English"


class EvaluateAnswersArgs(BaseModel):
    quiz: list[dict]             # [{question, options, correct_answer}]
    user_answers: list[str]      # User's selected answers
    topic: str = ""


class SuggestNextTopicArgs(BaseModel):
    student_id: str
    current_topic: str
    recent_score: int = 0


# ─── Function Registry ────────────────────────────────────────────────────────

# Maps function name → (schema, description) for prompt injection
FUNCTION_REGISTRY = {
    "generate_quiz": {
        "description": "Generate a multiple-choice quiz on a given topic",
        "parameters": {
            "topic": "string - the subject/topic for the quiz",
            "difficulty": "string - easy | medium | hard",
            "num_questions": "integer - number of questions (default 5)",
            "language": "string - language for the quiz",
        },
    },
    "evaluate_answers": {
        "description": "Evaluate student answers and provide detailed feedback",
        "parameters": {
            "quiz": "array - the quiz questions with correct answers",
            "user_answers": "array - the student's selected answers",
            "topic": "string - topic name for context",
        },
    },
    "suggest_next_topic": {
        "description": "Suggest the next best topic to study based on performance",
        "parameters": {
            "student_id": "string - unique student identifier",
            "current_topic": "string - what was just studied",
            "recent_score": "integer - last quiz score 0-100",
        },
    },
}


def get_functions_schema_prompt() -> str:
    """
    Format available functions as a prompt block for the model.
    The model uses this to decide which function to call.
    """
    lines = ["Available tools (respond with JSON to call one):"]
    for name, info in FUNCTION_REGISTRY.items():
        lines.append(f"\n  {name}: {info['description']}")
        lines.append(f"  Parameters: {info['parameters']}")
    return "\n".join(lines)


async def dispatch_function(
    function_name: str,
    args: dict,
    model_service: Any,
    progress_service: Any = None,
) -> dict:
    """
    Route a function call to the appropriate handler.

    Args:
        function_name: Name of function to call
        args: Arguments dictionary
        model_service: Gemma model service instance
        progress_service: Progress tracker (optional)

    Returns:
        Function result as dict
    """
    handlers = {
        "generate_quiz": _handle_generate_quiz,
        "evaluate_answers": _handle_evaluate_answers,
        "suggest_next_topic": _handle_suggest_next_topic,
    }

    handler = handlers.get(function_name)
    if not handler:
        raise ValueError(f"Unknown function: {function_name}")

    return await handler(args, model_service, progress_service)


async def _handle_generate_quiz(args: dict, model_service, progress_service) -> dict:
    """Generate a multiple-choice quiz using Gemma structured output."""
    parsed = GenerateQuizArgs(**args)

    prompt = f"""Generate a {parsed.difficulty} difficulty quiz about "{parsed.topic}" with exactly {parsed.num_questions} multiple-choice questions in {parsed.language}.

Return ONLY this JSON structure:
{{
  "topic": "{parsed.topic}",
  "difficulty": "{parsed.difficulty}",
  "language": "{parsed.language}",
  "questions": [
    {{
      "id": 1,
      "question": "Question text here?",
      "options": ["A) Option 1", "B) Option 2", "C) Option 3", "D) Option 4"],
      "correct_answer": "A",
      "explanation": "Brief explanation of why A is correct"
    }}
  ]
}}

Rules:
- Each question must have exactly 4 options (A, B, C, D)
- correct_answer must be just the letter: A, B, C, or D
- Questions must be educational, accurate, and age-appropriate
- Explanation must be clear and help the student learn"""

    system = (
        "You are an expert educator creating curriculum-aligned quiz questions. "
        "Always return valid JSON only."
    )

    result = await model_service.generate_structured(prompt, system_prompt=system)
    logger.info(f"Quiz generated: topic={parsed.topic} questions={len(result.get('questions', []))}")
    return result


async def _handle_evaluate_answers(args: dict, model_service, progress_service) -> dict:
    """Evaluate user answers and generate detailed feedback."""
    parsed = EvaluateAnswersArgs(**args)

    # Calculate score
    correct_count = 0
    question_feedback = []

    for i, (question, user_ans) in enumerate(zip(parsed.quiz, parsed.user_answers)):
        correct = question.get("correct_answer", "").upper()
        user = user_ans.upper() if user_ans else ""
        is_correct = user == correct

        if is_correct:
            correct_count += 1

        question_feedback.append({
            "question_id": i + 1,
            "question": question.get("question", ""),
            "user_answer": user_ans,
            "correct_answer": correct,
            "is_correct": is_correct,
            "explanation": question.get("explanation", ""),
        })

    total = len(parsed.quiz)
    score = round((correct_count / total * 100) if total > 0 else 0)

    # Generate AI feedback
    prompt = f"""A student scored {score}% ({correct_count}/{total}) on a quiz about "{parsed.topic}".

Wrong answers:
{[f["question"] + " — Student: " + f["user_answer"] + " Correct: " + f["correct_answer"] for f in question_feedback if not f["is_correct"]]}

Return this JSON:
{{
  "score": {score},
  "correct": {correct_count},
  "total": {total},
  "grade": "A/B/C/D/F based on score",
  "overall_feedback": "2-3 encouraging sentences summarizing performance",
  "improvement_tips": ["tip 1", "tip 2", "tip 3"],
  "strong_areas": ["area the student got right"],
  "weak_areas": ["areas needing work"]
}}"""

    result = await model_service.generate_structured(prompt, temperature=0.3)

    # Ensure core fields are always present
    result.setdefault("score", score)
    result.setdefault("correct", correct_count)
    result.setdefault("total", total)
    result["question_feedback"] = question_feedback

    return result


async def _handle_suggest_next_topic(args: dict, model_service, progress_service) -> dict:
    """Suggest next topic using progress service + AI reasoning."""
    parsed = SuggestNextTopicArgs(**args)

    next_topic = "revision"
    if progress_service:
        next_topic = progress_service.suggest_next_topic(
            parsed.student_id, parsed.current_topic
        )

    return {
        "current_topic": parsed.current_topic,
        "suggested_next_topic": next_topic,
        "reason": (
            f"Based on your {parsed.recent_score}% score on {parsed.current_topic}, "
            f"studying {next_topic} will help consolidate your understanding."
        ),
        "estimated_time": "15-20 minutes",
    }
