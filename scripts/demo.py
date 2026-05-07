"""
Demo Script — AI Guru Hackathon Demo

Simulates a complete student learning session:
1. Student asks a question via voice (STT)
2. AI Guru explains the concept (with RAG)
3. Quiz is generated and answered
4. Answers are evaluated with feedback
5. Next topic is suggested (adaptive learning)

Run: python scripts/demo.py
"""

import asyncio
import json
import sys
from pathlib import Path

# Allow imports from backend/
sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))


async def run_demo():
    """Complete demo flow simulating a student learning session."""
    print("\n" + "=" * 65)
    print("🎓  AI GURU — OFFLINE PERSONAL TEACHER FOR BHARAT  🇮🇳")
    print("=" * 65)
    print("Demo: A Class 9 student in rural Maharashtra learning Science\n")

    import httpx

    BASE_URL = "http://localhost:8000/api"
    STUDENT_ID = "demo_student_ravi"

    async with httpx.AsyncClient(timeout=120.0) as client:

        # ── Step 1: Health Check ──────────────────────────────────────────
        print("📡 Connecting to AI Guru backend...")
        resp = await client.get(f"{BASE_URL}/health")
        if resp.status_code != 200:
            print("❌ Backend not running. Start with: uvicorn main:app --reload")
            return
        print("✅ Backend is online!\n")

        # ── Step 2: Student asks a question (simulating voice input) ──────
        print("─" * 65)
        print("🎤 STUDENT (Ravi, Class 9, Maharashtra):")
        question = "Can you explain photosynthesis in simple words? I find it confusing."
        print(f'   "{question}"')
        print("\n🤖 AI GURU is thinking...\n")

        resp = await client.post(f"{BASE_URL}/chat/", json={
            "message": question,
            "student_id": STUDENT_ID,
            "language": "English",
            "subject": "biology",
            "conversation_history": [],
        })

        if resp.status_code == 200:
            data = resp.json()
            print("🌟 AI GURU:")
            print(f"   {data['response']}")
            print(f"\n   📚 Sources used: {[s['source'] for s in data['sources']]}")
            print(f"   🎯 Confidence: {data['confidence']:.0%}")
        else:
            print(f"❌ Chat failed: {resp.text}")
            return

        # ── Step 3: Student asks in Hindi ─────────────────────────────────
        print("\n" + "─" * 65)
        print("🎤 STUDENT switches to Hindi:")
        hindi_q = "Mitochondria kya hota hai? Simple mein batao."
        print(f'   "{hindi_q}"')
        print("\n🤖 AI GURU responds in Hindi...\n")

        resp = await client.post(f"{BASE_URL}/chat/", json={
            "message": hindi_q,
            "student_id": STUDENT_ID,
            "language": "Hindi",
            "conversation_history": [],
        })

        if resp.status_code == 200:
            data = resp.json()
            print("🌟 AI GURU (Hindi):")
            print(f"   {data['response']}")
        else:
            print(f"❌ Hindi chat failed: {resp.text}")

        # ── Step 4: Generate a Quiz ───────────────────────────────────────
        print("\n" + "─" * 65)
        print("📝 STUDENT clicks 'Start Quiz' on Photosynthesis...")

        resp = await client.post(f"{BASE_URL}/quiz/generate", json={
            "topic": "Photosynthesis",
            "difficulty": "medium",
            "num_questions": 3,
            "language": "English",
            "student_id": STUDENT_ID,
        })

        if resp.status_code != 200:
            print(f"❌ Quiz generation failed: {resp.text}")
            return

        quiz_data = resp.json()
        questions = quiz_data["questions"]
        print(f"\n✅ Quiz generated: {len(questions)} questions on {quiz_data['topic']}")
        print(f"   Difficulty: {quiz_data['difficulty']}\n")

        for q in questions:
            print(f"   Q{q['id']}: {q['question']}")
            for opt in q["options"]:
                print(f"        {opt}")
            print()

        # ── Step 5: Student answers the quiz ──────────────────────────────
        print("─" * 65)
        print("✏️  STUDENT answers (simulated):")
        # Simulate: first answer correct, second wrong, third correct
        user_answers = []
        for i, q in enumerate(questions):
            correct = q.get("correct_answer", "A")
            # Make second answer wrong for demo
            answer = correct if i != 1 else ("B" if correct != "B" else "C")
            user_answers.append(answer)
            status = "✅" if answer == correct else "❌"
            print(f"   Q{q['id']}: {answer} {status}")

        # ── Step 6: Evaluate answers ──────────────────────────────────────
        print("\n🤖 AI GURU evaluating...\n")

        resp = await client.post(f"{BASE_URL}/evaluate/", json={
            "quiz": questions,
            "user_answers": user_answers,
            "topic": "photosynthesis",
            "student_id": STUDENT_ID,
            "language": "English",
        })

        if resp.status_code == 200:
            eval_data = resp.json()
            print(f"📊 RESULTS:")
            print(f"   Score: {eval_data['score']}% ({eval_data['correct']}/{eval_data['total']})")
            print(f"   Grade: {eval_data['grade']}")
            print(f"\n   💬 Feedback: {eval_data['overall_feedback']}")
            if eval_data["improvement_tips"]:
                print(f"\n   💡 Tips to improve:")
                for tip in eval_data["improvement_tips"]:
                    print(f"      • {tip}")
            print(f"\n   ➡️  Next recommended topic: {eval_data['next_topic_suggestion']}")
        else:
            print(f"❌ Evaluation failed: {resp.text}")

        # ── Step 7: Check learning progress ───────────────────────────────
        print("\n" + "─" * 65)
        print("📈 STUDENT'S LEARNING DASHBOARD:\n")

        resp = await client.get(f"{BASE_URL}/progress/{STUDENT_ID}")
        if resp.status_code == 200:
            progress = resp.json()
            print(f"   Overall Accuracy: {progress['overall_accuracy']}%")
            print(f"   Questions Answered: {progress['total_questions_answered']}")
            print(f"   Study Sessions: {progress['session_count']}")
            if progress["weak_areas"]:
                print(f"   ⚠️  Needs Attention: {', '.join(progress['weak_areas'])}")
            else:
                print(f"   🌟 No weak areas detected!")

        # ── Final Summary ─────────────────────────────────────────────────
        print("\n" + "=" * 65)
        print("🎬 DEMO COMPLETE — Key Capabilities Demonstrated:")
        print("   ✅ RAG-augmented responses (NCERT knowledge base)")
        print("   ✅ Multilingual support (English + Hindi)")
        print("   ✅ Adaptive quiz generation (auto-difficulty)")
        print("   ✅ Intelligent answer evaluation with feedback")
        print("   ✅ Adaptive learning (next topic recommendation)")
        print("   ✅ Progress tracking dashboard")
        print("   ✅ Fully offline operation")
        print("=" * 65)
        print("\n🚀 AI Guru — Making quality education accessible to every")
        print("   student in Bharat, without needing internet! 🇮🇳\n")


if __name__ == "__main__":
    asyncio.run(run_demo())
