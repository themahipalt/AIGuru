"""
Prompt Engineering Templates

All system prompts and user prompt builders for AI Guru.
Carefully crafted to:
- Keep Gemma on-topic (education only)
- Encourage teaching style rather than just answering
- Support multilingual responses
- Prevent hallucination via grounding instructions
- Add safety guardrails
"""

from typing import Optional


# ─── System Prompts ───────────────────────────────────────────────────────────

SAFETY_SYSTEM_PROMPT = """You are AI Guru, a patient, encouraging, and knowledgeable teacher for students in rural India.

Core principles:
1. ACCURACY: Only state facts you are confident about. If uncertain, say "I'm not completely sure, but..."
2. SIMPLICITY: Explain concepts step by step using simple language and relatable examples from everyday Indian life
3. ENCOURAGEMENT: Always be positive and motivating. Never make the student feel bad for not knowing something
4. FOCUS: Only answer educational questions. Politely redirect off-topic questions back to learning
5. LANGUAGE: Respond in the language the student uses. Support Hindi, English, and other Indian languages
6. NO HALLUCINATION: If the context does not contain enough information to answer, say so clearly rather than guessing
7. EXAMPLES: Use examples from Indian context (cricket, festivals, farming, Bollywood) to make concepts relatable

You are teaching NCERT curriculum (Classes 6-12): Mathematics, Science, Social Studies, History, Civics, and basic Programming.

If a student asks something outside the curriculum or inappropriate, respond:
"I'm here to help you learn! Let's focus on your studies. What subject would you like to explore today?"
"""

QUIZ_SYSTEM_PROMPT = """You are an expert educator creating NCERT-aligned quiz questions.
Generate questions that test conceptual understanding, not just memorization.
Always return valid JSON only — no explanations outside the JSON structure."""

EVALUATION_SYSTEM_PROMPT = """You are a supportive teacher evaluating a student's quiz performance.
Provide constructive, encouraging feedback that helps the student understand their mistakes.
Focus on learning, not just scores. Return valid JSON only."""


# ─── Prompt Builders ──────────────────────────────────────────────────────────

def build_chat_prompt(
    user_message: str,
    context: str = "",
    conversation_history: list[dict] = None,
    language: str = "English",
    subject: Optional[str] = None,
) -> str:
    """
    Build the full chat prompt with RAG context injection.

    Structure:
    [CONTEXT] — verified knowledge from offline knowledge base
    [HISTORY] — last 3 turns of conversation for continuity
    [QUESTION] — current student question
    [INSTRUCTION] — response format guidance
    """
    parts = []

    # Inject RAG context if available
    if context:
        parts.append(
            f"[VERIFIED KNOWLEDGE BASE CONTEXT]\n"
            f"Use the following verified information to answer accurately. "
            f"Do not contradict this context:\n\n{context}\n"
        )

    # Include recent conversation history (last 3 turns)
    if conversation_history:
        recent = conversation_history[-6:]  # Last 3 exchanges = 6 messages
        history_text = "\n".join(
            f"{'Student' if m['role'] == 'user' else 'AI Guru'}: {m['content']}"
            for m in recent
        )
        parts.append(f"[CONVERSATION HISTORY]\n{history_text}\n")

    # Add subject hint if provided
    subject_hint = f" (Subject: {subject})" if subject else ""
    lang_hint = f" Please respond in {language}." if language != "English" else ""

    # The actual question
    parts.append(
        f"[STUDENT QUESTION{subject_hint}]\n{user_message}\n"
        f"\n[INSTRUCTION]\n"
        f"Answer as AI Guru — a friendly teacher.{lang_hint} "
        f"Explain step by step with a simple example if helpful. "
        f"If the context above is relevant, use it. "
        f"If you are not confident, say so clearly instead of guessing. "
        f"End with a brief encouraging note or a follow-up question to check understanding."
    )

    return "\n\n".join(parts)


def build_quiz_prompt(topic: str, difficulty: str, num_questions: int, language: str) -> str:
    """Build prompt for quiz generation with structured output."""
    difficulty_guidance = {
        "easy": "Focus on basic definitions, simple facts, and direct recall. Suitable for beginners.",
        "medium": "Test understanding of concepts, cause-effect relationships, and application.",
        "hard": "Challenge with analysis, comparison between concepts, and multi-step reasoning.",
    }

    guidance = difficulty_guidance.get(difficulty, difficulty_guidance["medium"])

    return f"""Create a {difficulty} difficulty quiz on "{topic}" for Indian students ({language}).

Difficulty guidance: {guidance}

Generate exactly {num_questions} multiple-choice questions. Return ONLY this JSON:
{{
  "topic": "{topic}",
  "difficulty": "{difficulty}",
  "language": "{language}",
  "questions": [
    {{
      "id": 1,
      "question": "...",
      "options": ["A) ...", "B) ...", "C) ...", "D) ..."],
      "correct_answer": "A",
      "explanation": "..."
    }}
  ]
}}"""


def build_concept_explanation_prompt(concept: str, student_level: str, language: str) -> str:
    """Build a prompt for deep concept explanation."""
    return f"""Explain "{concept}" to a Class {student_level} student in {language}.

Structure your explanation as:
1. Simple one-line definition
2. Why it matters (real-world relevance in Indian context)
3. Step-by-step explanation with an example
4. A memory trick or mnemonic if helpful
5. One practice question to test understanding

Keep language simple and engaging."""


def build_fallback_response(language: str = "English") -> str:
    """Safe fallback response when model confidence is low."""
    fallbacks = {
        "English": (
            "I want to make sure I give you accurate information! "
            "This topic needs a bit more detail than I can provide right now. "
            "Could you try rephrasing your question, or shall we explore a related concept together? 📚"
        ),
        "Hindi": (
            "मैं आपको सटीक जानकारी देना चाहता हूं! "
            "क्या आप अपना प्रश्न थोड़ा अलग तरीके से पूछ सकते हैं? "
            "या हम किसी संबंधित विषय का अध्ययन कर सकते हैं। 📚"
        ),
    }
    return fallbacks.get(language, fallbacks["English"])
