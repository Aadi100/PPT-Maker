"""Pluggable AI text providers. Each one takes a system prompt and a user prompt and returns JSON.

- gemini: Google's Gemini API (default model gemini-flash-latest: always Google's newest Flash)
- openai: any OpenAI-compatible chat API (OpenAI, OpenRouter, Groq, DeepSeek, a local Ollama or llama.cpp)
- mock:   no network, no key; builds a sensible deck from the topic or the document itself. Used by tests,
          and good enough to demo the app before you add a key.
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass
from typing import Any

import httpx

from .config import Settings

# USD per 1M tokens (input, output). Override with RS_PRICE_IN / RS_PRICE_OUT.
PRICES = {
    "gemini-flash-latest": (0.75, 3.75),        # alias; priced as gemini-3.8-flash (Dec 2026)
    "gemini-flash-lite-latest": (0.30, 2.50),   # alias; priced as gemini-3.5-flash-lite
    "gemini-3.8-flash": (0.75, 3.75),
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "gemini-3.6-flash": (0.50, 3.00),
    "gemini-2.5-flash-lite": (0.10, 0.40),
    "gemini-2.5-flash": (0.30, 2.50),
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4.1-nano": (0.10, 0.40),
}


DEFAULT_GEMINI = "gemini-flash-latest"


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    calls: int = 0
    cost_usd: float = 0.0

    def add(self, other: "Usage") -> None:
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens
        self.calls += other.calls
        self.cost_usd += other.cost_usd


class LLMError(RuntimeError):
    def __init__(self, msg: str, status: int = 0):
        super().__init__(msg)
        self.status = status


def parse_json_loose(text: str) -> Any:
    """Models sometimes wrap JSON in code fences or add a sentence. Pull out the JSON object."""
    if text is None:
        raise LLMError("empty response")
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*", "", t)
    t = re.sub(r"\s*```$", "", t)
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        pass
    start, end = t.find("{"), t.rfind("}")
    if start != -1 and end > start:
        chunk = t[start:end + 1]
        try:
            return json.loads(chunk)
        except json.JSONDecodeError:
            # trailing commas are the most common slip
            chunk = re.sub(r",\s*([}\]])", r"\1", chunk)
            return json.loads(chunk)
    raise LLMError("response was not JSON")


class Provider:
    name = "base"
    model = ""

    def __init__(self, settings: Settings):
        self.settings = settings

    def _price(self) -> tuple[float, float]:
        pin = os.environ.get("RS_PRICE_IN")
        pout = os.environ.get("RS_PRICE_OUT")
        if pin and pout:
            return float(pin), float(pout)
        # the version Google actually served comes first ("gemini-3.8-flash-001" -> "gemini-3.8-flash")
        for name in (getattr(self, "served", ""), self.model):
            best = max((k for k in PRICES if name and name.startswith(k)), key=len, default=None)
            if best:
                return PRICES[best]
        return (0.0, 0.0)

    def _usage(self, tin: int, tout: int) -> Usage:
        pin, pout = self._price()
        return Usage(tin, tout, 1, (tin * pin + tout * pout) / 1_000_000)

    def complete(self, system: str, prompt: str, *, max_tokens: int = 4096,
                 task: str = "", context: dict | None = None) -> tuple[str, Usage]:
        raise NotImplementedError

    def json(self, system: str, prompt: str, *, max_tokens: int = 4096, task: str = "",
             context: dict | None = None, retries: int = 1) -> tuple[Any, Usage]:
        total = Usage()
        last_err: Exception | None = None
        for attempt in range(retries + 1):
            p = prompt if attempt == 0 else prompt + "\n\nYour last answer was not valid JSON. Reply with JSON only."
            text, u = self.complete(system, p, max_tokens=max_tokens, task=task, context=context)
            total.add(u)
            try:
                return parse_json_loose(text), total
            except (LLMError, json.JSONDecodeError) as e:
                last_err = e
        raise LLMError(f"could not get JSON from {self.name}: {last_err}")


class GeminiProvider(Provider):
    name = "gemini"

    def __init__(self, settings: Settings):
        super().__init__(settings)
        if not settings.gemini_api_key:
            raise LLMError("GEMINI_API_KEY is not set")
        self.model = settings.gemini_model
        # "-latest" aliases follow Google's newest Flash, which is a Gemini 3 model or later
        self.gen3 = bool(re.match(r"gemini-([3-9]|\d{2,})", self.model)) or self.model.endswith("-latest")
        self.served = ""          # the model version Google actually answered with
        self.thinking = os.environ.get("RS_GEMINI_THINKING", "minimal").strip().lower()
        if self.thinking in ("", "off", "none", "default"):
            self.thinking = ""

    def complete(self, system, prompt, *, max_tokens=4096, task="", context=None):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        gen: dict = {"responseMimeType": "application/json", "maxOutputTokens": max_tokens}
        if self.gen3:
            # Gemini 3 models: keep the default temperature (Google advises 1.0) and keep thinking short,
            # since thinking tokens are billed as output and slides need structure, not long reasoning.
            gen["maxOutputTokens"] = max_tokens + 2048
            if self.thinking:
                gen["thinkingConfig"] = {"thinkingLevel": self.thinking}
        else:
            gen["temperature"] = 0.6
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": gen,
        }
        headers = {"x-goog-api-key": self.settings.gemini_api_key}
        try:
            r = _post(url, body, headers, self.settings.ai_timeout_s)
        except LLMError as e:
            if e.status == 400 and "thinkingConfig" in gen and "thinking" in str(e).lower():
                gen.pop("thinkingConfig")          # this model doesn't take that thinking level
                self.thinking = ""
                r = _post(url, body, headers, self.settings.ai_timeout_s)
            elif e.status == 404:
                raise LLMError(f"The Gemini model '{self.model}' isn't available (HTTP 404). Set RS_GEMINI_MODEL in "
                               f".env to a current model, for example {DEFAULT_GEMINI}.", 404) from None
            else:
                raise
        data = r.json()
        try:
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        except (KeyError, IndexError):
            raise LLMError(f"gemini returned no text: {str(data)[:300]}")
        self.served = data.get("modelVersion") or self.served
        um = data.get("usageMetadata", {})
        out_tokens = um.get("candidatesTokenCount", 0) + um.get("thoughtsTokenCount", 0)
        return text, self._usage(um.get("promptTokenCount", 0), out_tokens)


class OpenAICompatProvider(Provider):
    name = "openai"

    def __init__(self, settings: Settings):
        super().__init__(settings)
        self.model = settings.openai_model
        # local servers (Ollama, llama.cpp) don't need a key
        self.key = settings.openai_api_key or "none"

    def complete(self, system, prompt, *, max_tokens=4096, task="", context=None):
        url = f"{self.settings.openai_base_url}/chat/completions"
        body = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "temperature": 0.6,
            "max_tokens": max_tokens,
            "response_format": {"type": "json_object"},
        }
        r = _post(url, body, {"Authorization": f"Bearer {self.key}"}, self.settings.ai_timeout_s)
        data = r.json()
        try:
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError):
            raise LLMError(f"provider returned no text: {str(data)[:300]}")
        u = data.get("usage", {})
        return text, self._usage(u.get("prompt_tokens", 0), u.get("completion_tokens", 0))


def _post(url: str, body: dict, headers: dict, timeout: int) -> httpx.Response:
    last = None
    for attempt in range(3):
        try:
            r = httpx.post(url, json=body, headers=headers, timeout=timeout)
        except httpx.HTTPError as e:
            last = e
            time.sleep(1.5 * (attempt + 1))
            continue
        if r.status_code in (429, 500, 502, 503, 504):
            last = LLMError(f"HTTP {r.status_code}")
            time.sleep(2 * (attempt + 1))
            continue
        if r.status_code >= 400:
            raise LLMError(f"HTTP {r.status_code}: {r.text[:300]}", r.status_code)
        return r
    raise LLMError(f"AI provider unreachable: {last}")


class MockProvider(Provider):
    """Builds the same JSON a real model would, from the topic or the document. No network."""
    name = "mock"
    model = "mock"

    def complete(self, system, prompt, *, max_tokens=4096, task="", context=None):
        from . import mockwriter
        ctx = context or {}
        if task == "outline":
            out = mockwriter.outline(ctx)
        elif task == "slides":
            out = mockwriter.slides(ctx)
        elif task == "rewrite":
            out = mockwriter.rewrite(ctx)
        elif task == "translate":
            out = mockwriter.translate(ctx)
        elif task == "insert":
            out = mockwriter.insert(ctx)
        else:
            out = {"ok": True}
        text = json.dumps(out, ensure_ascii=False)
        return text, Usage(len(prompt) // 4, len(text) // 4, 1, 0.0)


def get_provider(settings: Settings) -> Provider:
    name = settings.ai_provider
    if name == "gemini":
        return GeminiProvider(settings)
    if name in ("openai", "openai_compat", "openrouter", "groq", "ollama"):
        return OpenAICompatProvider(settings)
    return MockProvider(settings)
