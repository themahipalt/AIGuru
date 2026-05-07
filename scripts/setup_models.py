"""
Model Setup Script

Downloads and prepares the Gemma 4 model and all required AI components
for offline operation. Run this ONCE before starting the application.

Usage:
    cd backend
    python ../scripts/setup_models.py

Requirements:
    - Hugging Face account with Gemma access
    - HUGGINGFACE_TOKEN in environment or .env file
    - ~8 GB disk space for base model (4 GB for quantized)
    - ~500 MB for Whisper base model
    - ~100 MB for sentence-transformers embedding model
"""

import os
import sys
import logging
from pathlib import Path

# Add backend to Python path
sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("setup")


def load_env():
    """Load .env file if present."""
    env_path = Path(__file__).parent.parent / "backend" / ".env"
    if env_path.exists():
        from dotenv import load_dotenv
        load_dotenv(env_path)
        logger.info("Loaded .env file")
    else:
        logger.warning(
            ".env not found. Copy backend/.env.example to backend/.env "
            "and add your HUGGINGFACE_TOKEN"
        )


def setup_huggingface_auth():
    """Configure HF authentication for downloading gated models."""
    token = os.getenv("HUGGINGFACE_TOKEN")
    if not token or token == "your_hf_token_here":
        logger.error(
            "❌ HUGGINGFACE_TOKEN not set!\n"
            "Steps to get access:\n"
            "  1. Create account at https://huggingface.co\n"
            "  2. Go to https://huggingface.co/google/gemma-3-4b-it\n"
            "  3. Accept the license agreement\n"
            "  4. Get your token from https://huggingface.co/settings/tokens\n"
            "  5. Add HUGGINGFACE_TOKEN=your_token to backend/.env"
        )
        sys.exit(1)

    try:
        from huggingface_hub import login
        login(token=token)
        logger.info("✅ Hugging Face authentication successful")
    except ImportError:
        logger.warning("huggingface_hub not installed. Running: pip install huggingface_hub")
        os.system("pip install huggingface_hub")


def download_gemma():
    """Download Gemma 4B instruction-tuned model."""
    model_id = os.getenv("GEMMA_MODEL_ID", "google/gemma-3-4b-it")
    logger.info(f"📥 Downloading Gemma model: {model_id}")
    logger.info("This may take 10-30 minutes depending on internet speed (~8 GB download)")

    try:
        from transformers import AutoTokenizer, AutoModelForCausalLM
        import torch

        # Download tokenizer first (fast)
        logger.info("Downloading tokenizer...")
        tokenizer = AutoTokenizer.from_pretrained(model_id)
        logger.info("✅ Tokenizer downloaded")

        # Download model weights
        logger.info("Downloading model weights (this is the large download)...")
        model = AutoModelForCausalLM.from_pretrained(
            model_id,
            torch_dtype=torch.float16,
            low_cpu_mem_usage=True,
        )
        logger.info("✅ Gemma model downloaded to HF cache")

        # Clean up to free memory
        del model
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    except Exception as e:
        logger.error(f"❌ Gemma download failed: {e}")
        raise


def download_whisper():
    """Download Whisper STT model for offline speech recognition."""
    model_size = os.getenv("WHISPER_MODEL_SIZE", "base")
    logger.info(f"📥 Downloading Whisper {model_size} model...")

    try:
        import whisper
        model = whisper.load_model(model_size)
        logger.info(f"✅ Whisper {model_size} model ready")
        del model
    except ImportError:
        logger.warning("Whisper not installed. Install: pip install openai-whisper")
    except Exception as e:
        logger.error(f"❌ Whisper download failed: {e}")


def download_embeddings():
    """Download sentence-transformers embedding model for RAG."""
    embed_model = os.getenv("EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
    logger.info(f"📥 Downloading embedding model: {embed_model}")

    try:
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer(embed_model)
        # Run a test encode to ensure it works
        model.encode(["test sentence"])
        logger.info("✅ Embedding model ready")
        del model
    except ImportError:
        logger.warning("sentence-transformers not installed. Install: pip install sentence-transformers")
    except Exception as e:
        logger.error(f"❌ Embedding model download failed: {e}")


def build_rag_index():
    """Pre-build FAISS index from the data directory."""
    logger.info("📚 Building RAG knowledge base index...")

    try:
        import asyncio
        from services.rag_service import RAGService

        async def build():
            svc = RAGService()
            await svc.initialize()
            logger.info(f"✅ RAG index built with {len(svc.chunks)} chunks")

        asyncio.run(build())
    except Exception as e:
        logger.error(f"❌ RAG index build failed: {e}")


def verify_installation():
    """Run a quick smoke test to verify everything is working."""
    logger.info("🧪 Running installation verification...")

    checks = {
        "FastAPI": lambda: __import__("fastapi"),
        "Transformers": lambda: __import__("transformers"),
        "FAISS": lambda: __import__("faiss"),
        "SentenceTransformers": lambda: __import__("sentence_transformers"),
        "PyTorch": lambda: __import__("torch"),
        "Whisper": lambda: __import__("whisper"),
        "pyttsx3": lambda: __import__("pyttsx3"),
        "PyMuPDF": lambda: __import__("fitz"),
    }

    passed = 0
    for name, check in checks.items():
        try:
            check()
            logger.info(f"  ✅ {name}")
            passed += 1
        except ImportError:
            logger.warning(f"  ⚠️  {name} — NOT INSTALLED")

    logger.info(f"\n{'='*50}")
    logger.info(f"Verification: {passed}/{len(checks)} components ready")

    if passed < 5:
        logger.error("Too many missing components. Run: pip install -r backend/requirements.txt")
    else:
        logger.info("✅ AI Guru is ready to run!")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="AI Guru Model Setup")
    parser.add_argument("--skip-gemma", action="store_true", help="Skip Gemma download (use existing)")
    parser.add_argument("--skip-whisper", action="store_true", help="Skip Whisper download")
    parser.add_argument("--verify-only", action="store_true", help="Only verify existing installation")
    args = parser.parse_args()

    logger.info("=" * 60)
    logger.info("🎓 AI Guru — Model Setup Script")
    logger.info("=" * 60)

    load_env()

    if args.verify_only:
        verify_installation()
        sys.exit(0)

    setup_huggingface_auth()

    if not args.skip_gemma:
        download_gemma()

    if not args.skip_whisper:
        download_whisper()

    download_embeddings()
    build_rag_index()
    verify_installation()

    logger.info("\n" + "=" * 60)
    logger.info("🚀 Setup complete! Start the server with:")
    logger.info("   cd backend && uvicorn main:app --reload --port 8000")
    logger.info("=" * 60)
