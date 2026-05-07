"""
RAG Service — Retrieval Augmented Generation Pipeline

Loads offline knowledge base (NCERT PDFs, coding tutorials) into FAISS vector store.
At query time, retrieves the top-k most relevant chunks and injects them into
the model prompt, grounding answers in verified educational content.
"""

import asyncio
import logging
import os
import json
import pickle
from pathlib import Path
from typing import List, Tuple, Optional

import numpy as np

logger = logging.getLogger("ai_guru.rag")

# ─── Configuration ────────────────────────────────────────────────────────────
DATA_DIR = Path(os.getenv("DATA_DIR", "data"))
INDEX_DIR = Path(os.getenv("INDEX_DIR", "data/faiss_index"))
EMBED_MODEL = os.getenv("EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "400"))   # tokens per chunk
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "50"))
TOP_K = int(os.getenv("RAG_TOP_K", "3"))


class RAGService:
    """
    Offline RAG pipeline using FAISS + SentenceTransformers.

    Architecture:
    1. Ingest: PDF/text files → chunks → embeddings → FAISS index
    2. Retrieve: query → embedding → FAISS search → top-k chunks
    3. Augment: top-k chunks prepended to model prompt as [CONTEXT]

    All operations are offline — no API calls required.
    """

    def __init__(self):
        self.index = None          # FAISS index
        self.chunks: List[dict] = []   # [{text, source, page}]
        self.embed_model = None
        self._ready = False

    async def initialize(self):
        """Load or build the FAISS index in a thread pool."""
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, self._setup)
        self._ready = True

    def _setup(self):
        """Build embedding model and FAISS index (sync, runs in thread)."""
        try:
            from sentence_transformers import SentenceTransformer
            import faiss

            logger.info(f"Loading embedding model: {EMBED_MODEL}")
            self.embed_model = SentenceTransformer(EMBED_MODEL)
            self._faiss = faiss

            if self._index_exists():
                logger.info("Loading existing FAISS index from disk...")
                self._load_index()
            else:
                logger.info("Building new FAISS index from data directory...")
                self._build_index()
                self._save_index()

            logger.info(f"✅ RAG ready — {len(self.chunks)} chunks indexed")

        except ImportError as e:
            logger.warning(
                f"RAG dependencies not installed ({e}). "
                "RAG will be disabled. Install: pip install faiss-cpu sentence-transformers"
            )
            self._ready = False

    def _index_exists(self) -> bool:
        return (INDEX_DIR / "index.faiss").exists() and (INDEX_DIR / "chunks.pkl").exists()

    def _build_index(self):
        """Ingest all .txt and .pdf files from data/ and build FAISS index."""
        import faiss

        all_chunks = self._ingest_all_documents()
        if not all_chunks:
            # Create a minimal seed knowledge base for demo
            all_chunks = self._create_seed_knowledge()

        self.chunks = all_chunks
        texts = [c["text"] for c in all_chunks]

        logger.info(f"Encoding {len(texts)} chunks into embeddings...")
        embeddings = self.embed_model.encode(
            texts,
            batch_size=32,
            show_progress_bar=True,
            normalize_embeddings=True,   # cosine similarity via inner product
        )

        # Build flat L2 index (good for < 100k chunks)
        dim = embeddings.shape[1]
        self.index = faiss.IndexFlatIP(dim)  # Inner Product = cosine after normalize
        self.index.add(embeddings.astype(np.float32))
        logger.info(f"FAISS index built with {self.index.ntotal} vectors (dim={dim})")

    def _ingest_all_documents(self) -> List[dict]:
        """Walk data/ directory and ingest supported file types."""
        chunks = []
        for file_path in DATA_DIR.rglob("*"):
            if file_path.suffix == ".txt":
                chunks.extend(self._ingest_text_file(file_path))
            elif file_path.suffix == ".pdf":
                chunks.extend(self._ingest_pdf(file_path))
            elif file_path.suffix == ".json":
                chunks.extend(self._ingest_json_knowledge(file_path))
        return chunks

    def _ingest_text_file(self, path: Path) -> List[dict]:
        """Split text file into overlapping chunks."""
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
            return self._chunk_text(text, source=path.name)
        except Exception as e:
            logger.warning(f"Could not read {path}: {e}")
            return []

    def _ingest_pdf(self, path: Path) -> List[dict]:
        """Extract text from PDF using PyMuPDF (fitz) — no internet needed."""
        try:
            import fitz  # PyMuPDF
            doc = fitz.open(str(path))
            chunks = []
            for page_num, page in enumerate(doc):
                text = page.get_text()
                page_chunks = self._chunk_text(text, source=path.name, page=page_num + 1)
                chunks.extend(page_chunks)
            logger.info(f"Ingested {path.name}: {len(chunks)} chunks")
            return chunks
        except ImportError:
            logger.warning("PyMuPDF not installed. Skipping PDF ingestion.")
            return []

    def _ingest_json_knowledge(self, path: Path) -> List[dict]:
        """Ingest structured JSON knowledge files (topic → content format)."""
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            chunks = []
            if isinstance(data, list):
                for item in data:
                    if isinstance(item, dict) and "content" in item:
                        text = f"{item.get('title', '')}\n{item['content']}"
                        chunks.extend(self._chunk_text(text, source=path.name))
            return chunks
        except Exception as e:
            logger.warning(f"Could not parse JSON {path}: {e}")
            return []

    def _chunk_text(self, text: str, source: str = "", page: int = 0) -> List[dict]:
        """Split text into overlapping chunks by word count."""
        words = text.split()
        chunks = []
        start = 0
        while start < len(words):
            end = min(start + CHUNK_SIZE, len(words))
            chunk_text = " ".join(words[start:end]).strip()
            if len(chunk_text) > 50:  # Skip tiny fragments
                chunks.append({"text": chunk_text, "source": source, "page": page})
            start += CHUNK_SIZE - CHUNK_OVERLAP
        return chunks

    def _create_seed_knowledge(self) -> List[dict]:
        """
        Built-in seed knowledge base for demo purposes.
        In production, replace with actual NCERT PDFs.
        """
        seed = [
            {
                "text": (
                    "Photosynthesis is the process by which green plants, algae, and some bacteria "
                    "convert light energy (usually from the sun) into chemical energy stored in glucose. "
                    "The overall equation: 6CO2 + 6H2O + light energy → C6H12O6 + 6O2. "
                    "Chlorophyll in the chloroplasts absorbs light. There are two stages: "
                    "the light-dependent reactions (in thylakoid membranes) and the Calvin cycle "
                    "(in the stroma). Photosynthesis is the foundation of almost all food chains on Earth."
                ),
                "source": "ncert_biology_class9",
                "page": 1,
            },
            {
                "text": (
                    "Newton's Laws of Motion: "
                    "First Law (Law of Inertia): An object remains at rest or in uniform motion unless "
                    "acted upon by an external force. "
                    "Second Law: Force equals mass times acceleration (F = ma). "
                    "Third Law: For every action, there is an equal and opposite reaction. "
                    "These laws form the basis of classical mechanics and explain motion in everyday life."
                ),
                "source": "ncert_physics_class9",
                "page": 1,
            },
            {
                "text": (
                    "The French Revolution (1789–1799) was a period of radical political and societal change "
                    "in France. Causes included financial crisis, social inequality (Three Estates), "
                    "and Enlightenment ideas. Key events: storming of the Bastille (July 14, 1789), "
                    "Declaration of the Rights of Man, execution of King Louis XVI. "
                    "Outcomes: end of monarchy, rise of Napoleon, spread of democratic ideals across Europe."
                ),
                "source": "ncert_history_class9",
                "page": 1,
            },
            {
                "text": (
                    "Python Programming Basics: Python is a high-level, interpreted language. "
                    "Variables store data: x = 5, name = 'Ravi'. "
                    "Data types: int, float, str, list, dict, bool. "
                    "Control flow: if/elif/else for conditions, for/while for loops. "
                    "Functions: def greet(name): return f'Hello {name}'. "
                    "Lists: fruits = ['apple', 'mango']. Dictionaries: {'key': 'value'}. "
                    "Python is beginner-friendly and widely used in AI, web, and data science."
                ),
                "source": "coding_tutorial_python",
                "page": 1,
            },
            {
                "text": (
                    "Algebra Fundamentals: Variables represent unknown quantities. "
                    "Linear equations: ax + b = c → x = (c-b)/a. "
                    "Quadratic equations: ax² + bx + c = 0, solved by factoring or quadratic formula: "
                    "x = (-b ± √(b²-4ac)) / 2a. "
                    "The discriminant (b²-4ac): >0 two real roots, =0 one root, <0 no real roots. "
                    "Polynomials, factorization, and coordinate geometry build on these fundamentals."
                ),
                "source": "ncert_maths_class10",
                "page": 1,
            },
            {
                "text": (
                    "The Indian Constitution: Adopted on November 26, 1949. "
                    "Preamble declares India a Sovereign, Socialist, Secular, Democratic Republic. "
                    "Fundamental Rights (Part III): Right to Equality, Right to Freedom, "
                    "Right against Exploitation, Right to Freedom of Religion, Cultural Rights, "
                    "Right to Constitutional Remedies. "
                    "Directive Principles (Part IV): guidelines for state policy. "
                    "Dr. B.R. Ambedkar was the chief architect of the Constitution."
                ),
                "source": "ncert_civics_class9",
                "page": 1,
            },
            {
                "text": (
                    "Chemical Reactions and Equations: A chemical reaction involves breaking and forming "
                    "chemical bonds. Types: combination (A+B→AB), decomposition (AB→A+B), "
                    "displacement (A+BC→AC+B), double displacement, oxidation-reduction. "
                    "Balancing equations: law of conservation of mass — atoms are neither created nor destroyed. "
                    "Example: 2H2 + O2 → 2H2O (hydrogen burns in oxygen to form water). "
                    "Indicators of reaction: color change, gas evolution, precipitate, temperature change."
                ),
                "source": "ncert_chemistry_class10",
                "page": 1,
            },
        ]
        logger.info(f"Using seed knowledge base: {len(seed)} entries")
        return seed

    def _save_index(self):
        """Persist FAISS index and chunks to disk for fast reload."""
        import faiss
        INDEX_DIR.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self.index, str(INDEX_DIR / "index.faiss"))
        with open(INDEX_DIR / "chunks.pkl", "wb") as f:
            pickle.dump(self.chunks, f)
        logger.info(f"Index saved to {INDEX_DIR}")

    def _load_index(self):
        """Load persisted FAISS index and chunks."""
        import faiss
        self.index = faiss.read_index(str(INDEX_DIR / "index.faiss"))
        with open(INDEX_DIR / "chunks.pkl", "rb") as f:
            self.chunks = pickle.load(f)
        logger.info(f"Loaded index: {self.index.ntotal} vectors, {len(self.chunks)} chunks")

    async def retrieve(self, query: str, top_k: int = TOP_K) -> List[dict]:
        """
        Retrieve top-k relevant chunks for a given query.
        Returns list of {text, source, score} dicts.
        """
        if not self._ready or self.index is None:
            return []

        loop = asyncio.get_event_loop()
        results = await loop.run_in_executor(None, lambda: self._search(query, top_k))
        return results

    def _search(self, query: str, top_k: int) -> List[dict]:
        """Synchronous FAISS search."""
        query_embedding = self.embed_model.encode(
            [query], normalize_embeddings=True
        ).astype(np.float32)

        scores, indices = self.index.search(query_embedding, top_k)

        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx >= 0 and score > 0.3:  # Minimum relevance threshold
                chunk = self.chunks[idx].copy()
                chunk["score"] = float(score)
                results.append(chunk)

        return results

    def build_context_string(self, chunks: List[dict]) -> str:
        """Format retrieved chunks into a context block for the model prompt."""
        if not chunks:
            return ""
        parts = []
        for i, chunk in enumerate(chunks, 1):
            source = chunk.get("source", "knowledge base")
            parts.append(f"[Source {i}: {source}]\n{chunk['text']}")
        return "\n\n".join(parts)
