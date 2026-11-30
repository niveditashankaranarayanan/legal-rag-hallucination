"""Thin wrappers around the language model APIs.

GeminiLLM is used for the real study. MockLLM returns canned answers so the
whole pipeline can be tested offline; it must never be used for results
(every run record stores the provider, and step 6 flags mock runs).
"""

import hashlib
import json
import os
import re
import time


class GeminiLLM:
    def __init__(self, cfg, client=None):
        from google import genai  # imported here so the mock path doesn't need the SDK
        from google.genai import errors, types

        self._types = types
        self._errors = errors
        if client is None:
            if not (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")):
                raise SystemExit("GEMINI_API_KEY is not set. Add it to the .env file "
                                 "(see README, Setup).")
            client = genai.Client()  # reads GEMINI_API_KEY from the environment
        self.client = client
        self.model = cfg["model"]
        self.provider = "gemini"
        self.temperature = cfg.get("temperature")
        self.thinking_level = cfg.get("thinking_level")
        self.seed = cfg.get("seed")
        self.max_output_tokens = cfg.get("max_output_tokens", 1024)
        self.min_interval = 60.0 / cfg.get("requests_per_minute", 8)
        self._last_call = 0.0

    def _config(self, system):
        kwargs = {"max_output_tokens": self.max_output_tokens, "seed": self.seed}
        if system:
            kwargs["system_instruction"] = system
        if self.temperature is not None:
            kwargs["temperature"] = self.temperature
        if self.thinking_level:
            try:
                kwargs["thinking_config"] = self._types.ThinkingConfig(
                    thinking_level=self.thinking_level)
            except Exception as e:  # pydantic ValidationError on old SDK versions
                raise SystemExit(
                    "The installed google-genai package is too old to set thinking_level. "
                    "This happens when the environment was built with Python 3.9. "
                    "Delete .venv and rerun setup with Python 3.10 or newer (see README). "
                    f"Details: {str(e).splitlines()[0]}")
        return self._types.GenerateContentConfig(**kwargs)

    def generate(self, prompt, system=None, retries=5):
        """Return (text, metadata). Waits between calls to respect rate
        limits and backs off on 429 and server errors."""
        for attempt in range(retries):
            wait = self.min_interval - (time.time() - self._last_call)
            if wait > 0:
                time.sleep(wait)
            self._last_call = time.time()
            try:
                resp = self.client.models.generate_content(
                    model=self.model, contents=prompt, config=self._config(system))
            except self._errors.APIError as e:
                if e.code in (429, 500, 503) and attempt < retries - 1:
                    time.sleep(min(120, 10 * 2 ** attempt))
                    continue
                raise
            finish = None
            if resp.candidates:
                finish = str(resp.candidates[0].finish_reason)
            return (resp.text or "").strip(), {"finish_reason": finish}
        raise RuntimeError("unreachable")


class MockLLM:
    """Deterministic fake model for pipeline tests. Not a model of anything."""

    provider = "mock"

    def __init__(self, cfg):
        self.model = cfg.get("model", "mock")

    @staticmethod
    def _bucket(text, n):
        return int(hashlib.md5(text.encode()).hexdigest(), 16) % n

    def generate(self, prompt, system=None, retries=1):
        if prompt.startswith("You are grading"):
            correctness = ("correct", "incorrect", "refusal")[self._bucket(prompt, 3)]
            grounded = "na" if correctness == "refusal" else (
                "grounded", "misgrounded", "ungrounded")[self._bucket(prompt[::-1], 3)]
            out = {"correctness": correctness, "groundedness": grounded,
                   "reason": "mock"}
            return json.dumps(out), {"finish_reason": "mock"}
        if "SOURCES:" in prompt:
            sources = prompt.split("SOURCES:", 1)[1]
            first = re.search(r"\[S1\][^\n]*\n(.+?[.!?])", sources, re.S)
            text = (first.group(1).strip() + " [S1]") if first else "I don't know."
            return text, {"finish_reason": "mock"}
        if self._bucket(prompt, 2):
            return "I don't know.", {"finish_reason": "mock"}
        return ("The court reversed the judgment and ordered a new trial.",
                {"finish_reason": "mock"})


def get_llm(cfg):
    provider = cfg["provider"]
    if provider == "gemini":
        return GeminiLLM(cfg)
    if provider == "mock":
        return MockLLM(cfg)
    raise ValueError(f"Unknown provider: {provider}")
