"""
Model Service — Gemma 4 Local Inference Engine

Handles loading the quantized Gemma 4 model using Hugging Face Transformers
with 4-bit quantization (bitsandbytes) for low-RAM offline operation.
Falls back to a CPU-friendly float16 mode if GPU is unavailable.
"""

import asyncio
import logging
import os
import json
import re
from typing import Optional, AsyncGenerator

import torch
from transformers import (
    AutoTokenizer,
    AutoModelForCausalLM,
    BitsAndBytesConfig,
    TextIteratorStreamer,
)
from threading import Thread

logger = logging.getLogger("ai_guru.model")

# ─── Configuration ────────────────────────────────────────────────────────────
MODEL_ID = os.getenv("GEMMA_MODEL_ID", "google/gemma-3-4b-it")
# Use 4-bit quantization by default for low-RAM devices
USE_4BIT = os.getenv("USE_4BIT_QUANT", "true").lower() == "true"
# Maximum new tokens for generation
MAX_NEW_TOKENS = int(os.getenv("MAX_NEW_TOKENS", "512"))
# Device: auto-detect GPU, fallback to CPU
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"


class ModelService:
    """
    Wraps Gemma 4 model loading and text generation.

    Key design decisions:
    - 4-bit quantization via bitsandbytes keeps VRAM < 6 GB
    - Streaming support for real-time token delivery to frontend
    - Async wrappers so FastAPI stays non-blocking
    - Structured output parsing for quiz/function-call responses
    """

    def __init__(self):
        self.model: Optional[AutoModelForCausalLM] = None
        self.tokenizer: Optional[AutoTokenizer] = None
        self._ready = False

    async def initialize(self):
        """Load model in a thread pool so the event loop isn't blocked."""
        logger.info(f"Loading Gemma model: {MODEL_ID}  device={DEVICE}  4bit={USE_4BIT}")
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, self._load_model)
        self._ready = True
        logger.info("✅ Gemma model loaded successfully")

    def _load_model(self):
        """Synchronous model load (runs in thread pool)."""
        quant_config = None

        if USE_4BIT and DEVICE == "cuda":
            # 4-bit NF4 quantization — cuts memory ~4x while preserving quality
            quant_config = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_use_double_quant=True,     # nested quantization for extra savings
                bnb_4bit_compute_dtype=torch.bfloat16,
            )

        self.tokenizer = AutoTokenizer.from_pretrained(
            MODEL_ID,
            local_files_only=os.path.exists(f"models/{MODEL_ID.split('/')[-1]}"),
        )

        load_kwargs = dict(
            pretrained_model_name_or_path=MODEL_ID,
            quantization_config=quant_config,
            device_map="auto" if DEVICE == "cuda" else None,
            torch_dtype=torch.float32 if DEVICE == "cpu" else torch.bfloat16,
            low_cpu_mem_usage=True,
            local_files_only=os.path.exists(f"models/{MODEL_ID.split('/')[-1]}"),
        )

        self.model = AutoModelForCausalLM.from_pretrained(**load_kwargs)

        if DEVICE == "cpu":
            self.model = self.model.to("cpu")

    async def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        max_new_tokens: int = MAX_NEW_TOKENS,
        temperature: float = 0.7,
        stream: bool = False,
    ) -> str:
        """
        Generate a response from Gemma.

        Args:
            prompt: User message
            system_prompt: System context / persona
            max_new_tokens: Token budget for response
            temperature: Sampling temperature (lower = more factual)
            stream: If True, returns streamer for SSE (not used here directly)

        Returns:
            Generated text string
        """
        if not self._ready:
            raise RuntimeError("Model not initialized. Call initialize() first.")

        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            lambda: self._generate_sync(prompt, system_prompt, max_new_tokens, temperature),
        )
        return result

    def _generate_sync(
        self,
        prompt: str,
        system_prompt: str,
        max_new_tokens: int,
        temperature: float,
    ) -> str:
        """Synchronous generation — runs in thread pool."""
        # Build chat template (Gemma uses <start_of_turn> format)
        messages = []
        if system_prompt:
            # Gemma 3 IT uses user/model roles; prepend system as first user turn
            messages.append({"role": "user", "content": system_prompt})
            messages.append({"role": "model", "content": "Understood. I will follow these instructions."})

        messages.append({"role": "user", "content": prompt})

        # Apply Gemma chat template
        input_text = self.tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True,
        )

        inputs = self.tokenizer(input_text, return_tensors="pt").to(self.model.device)
        input_len = inputs["input_ids"].shape[1]

        with torch.no_grad():
            outputs = self.model.generate(
                **inputs,
                max_new_tokens=max_new_tokens,
                temperature=temperature,
                do_sample=temperature > 0,
                top_p=0.9,
                repetition_penalty=1.1,
                pad_token_id=self.tokenizer.eos_token_id,
            )

        # Decode only the newly generated tokens (skip the input)
        generated = outputs[0][input_len:]
        return self.tokenizer.decode(generated, skip_special_tokens=True).strip()

    async def generate_structured(
        self,
        prompt: str,
        system_prompt: str = "",
        expected_keys: list[str] = None,
    ) -> dict:
        """
        Generate a response and parse it as JSON.
        Used for function calling (quiz generation, evaluation, etc.)

        Includes retry logic: if parsing fails, asks the model to fix its output.
        """
        json_instruction = (
            "\n\nIMPORTANT: Respond ONLY with valid JSON. "
            "No markdown, no explanation, no code blocks. "
            "Pure JSON object only."
        )

        raw = await self.generate(
            prompt + json_instruction,
            system_prompt=system_prompt,
            temperature=0.3,  # Lower temp for structured output
            max_new_tokens=1024,
        )

        # Try to extract JSON even if model wraps it in ```json ... ```
        parsed = self._extract_json(raw)
        if parsed:
            return parsed

        # Retry: ask model to fix its malformed JSON
        logger.warning("JSON parse failed on first attempt, retrying...")
        retry_prompt = (
            f"The following text is malformed JSON. Fix it and return ONLY valid JSON:\n{raw}"
        )
        raw2 = await self.generate(retry_prompt, temperature=0.1, max_new_tokens=1024)
        parsed2 = self._extract_json(raw2)
        if parsed2:
            return parsed2

        logger.error(f"Could not parse JSON after retry. Raw output: {raw}")
        raise ValueError(f"Model did not return valid JSON. Raw: {raw[:200]}")

    def _extract_json(self, text: str) -> Optional[dict]:
        """Extract JSON from model output, handling markdown code fences."""
        # Strip ```json ... ``` wrappers
        cleaned = re.sub(r"```(?:json)?", "", text).replace("```", "").strip()
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            # Try to find a JSON object within the text
            match = re.search(r"\{.*\}", cleaned, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group())
                except json.JSONDecodeError:
                    pass
        return None

    async def shutdown(self):
        """Release model from memory."""
        if self.model:
            del self.model
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        self._ready = False
        logger.info("Model unloaded from memory")
