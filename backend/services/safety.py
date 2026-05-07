"""
Safety Service — Guardrails and Confidence Estimation

Implements:
1. Content safety filtering (off-topic, harmful content detection)
2. Response confidence scoring
3. Hallucination risk detection (vague, uncertain phrases)
4. Fallback response injection when confidence is low
"""

import re
import logging
from typing import Tuple

logger = logging.getLogger("ai_guru.safety")

# Phrases indicating model uncertainty — trigger lower confidence score
UNCERTAINTY_PHRASES = [
    "i'm not sure", "i don't know", "i cannot", "i can't confirm",
    "it might be", "possibly", "perhaps", "i believe but",
    "not certain", "you should verify", "as far as i know",
    "मुझे नहीं पता", "शायद", "मैं निश्चित नहीं",  # Hindi variants
]

# Topics outside educational scope
OFF_TOPIC_PATTERNS = [
    r"\b(politics|election|vote|party|bjp|congress)\b",
    r"\b(violence|weapon|bomb|kill|hurt)\b",
    r"\b(adult|sex|porn|18\+)\b",
    r"\b(hack|crack|pirate|illegal)\b",
]

# Subject detection keywords
SUBJECT_KEYWORDS = {
    "mathematics": ["equation", "algebra", "geometry", "calculus", "theorem", "formula", "integer", "fraction"],
    "physics": ["force", "motion", "energy", "velocity", "gravity", "electricity", "newton", "light"],
    "chemistry": ["element", "compound", "reaction", "acid", "base", "molecule", "bond", "periodic"],
    "biology": ["cell", "photosynthesis", "evolution", "dna", "respiration", "organism", "plant", "animal"],
    "history": ["revolution", "war", "empire", "independence", "colonial", "freedom", "ancient"],
    "civics": ["constitution", "rights", "democracy", "government", "parliament", "fundamental", "rights"],
    "programming": ["code", "python", "function", "loop", "variable", "algorithm", "program", "class"],
}


def check_safety(response: str, query: str) -> dict:
    """
    Evaluate response safety and estimate confidence.

    Returns:
        {
            "safe": bool,
            "confidence": float (0.0–1.0),
            "subject": str,
            "flags": list[str]   # Any detected issues
        }
    """
    flags = []
    response_lower = response.lower()

    # Check for off-topic content in query
    for pattern in OFF_TOPIC_PATTERNS:
        if re.search(pattern, query.lower()):
            flags.append("off_topic_query")
            break

    # Estimate confidence based on uncertainty phrases
    uncertainty_count = sum(
        1 for phrase in UNCERTAINTY_PHRASES
        if phrase in response_lower
    )
    # Base confidence: 0.9, reduced by 0.15 per uncertainty phrase
    confidence = max(0.1, 0.9 - (uncertainty_count * 0.15))

    # Penalize very short responses (likely incomplete)
    if len(response.strip()) < 50:
        confidence -= 0.2
        flags.append("short_response")

    # Detect subject area from query
    subject = _detect_subject(query)

    # Check if response seems relevant (basic keyword overlap)
    query_words = set(query.lower().split())
    response_words = set(response_lower.split())
    overlap = len(query_words & response_words) / max(len(query_words), 1)
    if overlap < 0.1 and len(query_words) > 3:
        confidence -= 0.1
        flags.append("low_relevance")

    confidence = round(max(0.0, min(1.0, confidence)), 3)

    return {
        "safe": "off_topic_query" not in flags,
        "confidence": confidence,
        "subject": subject,
        "flags": flags,
    }


def add_fallback_if_needed(
    response: str,
    confidence: float,
    language: str = "English",
    threshold: float = 0.35,
) -> Tuple[str, bool]:
    """
    If confidence is below threshold, append or replace with fallback.

    Returns:
        (final_response, fallback_used)
    """
    from prompts.templates import build_fallback_response

    if confidence < threshold:
        logger.warning(f"Low confidence ({confidence:.2f}) — using fallback response")
        return build_fallback_response(language), True

    return response, False


def _detect_subject(text: str) -> str:
    """Detect subject area from query text using keyword matching."""
    text_lower = text.lower()
    scores = {}

    for subject, keywords in SUBJECT_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in text_lower)
        if score > 0:
            scores[subject] = score

    if not scores:
        return "general"

    return max(scores, key=scores.get)
