"""AI text providers. Each one takes a system prompt and a user prompt and returns JSON.

- deepseek: DeepSeek's API (default model deepseek-flash, thinking off). Set DEEPSEEK_API_KEY.
- mock:     no network, no key; builds a sensible deck from the topic or the document itself. Used by tests,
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

# DeepSeek prices in USD per 1M tokens: (input cache hit, input cache miss, output), off-peak.
# Peak hours (Mon-Fri 01:00-04:00 and 06:00-10:00 UTC) cost double. Source: api-docs.deepseek.com, Dec 2026.
# Override with RS_PRICE_IN / RS_PRICE_OUT (flat, per 1M tokens).
PRICES = {
    "deepseek-flash": (0.003, 0.15, 0.60),
    "deepseek-v4-pro": (0.022, 0.66, 1.98),
}
PEAK_HOURS_UTC = set(range(1, 4)) | set(range(6, 10))


def is_peak(t: float | None = None) -> bool:
    tm = time.gmtime(t if t is not None else time.time())
    return tm.tm_wday < 5 and tm.tm_hour in PEAK_HOURS_UTC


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

    def _usage(self, tin: int, tout: int, cached: int = 0) -> Usage:
        pin, pout = os.environ.get("RS_PRICE_IN"), os.environ.get("RS_PRICE_OUT")
        if pin and pout:
            cost = (tin * float(pin) + tout * float(pout)) / 1_000_000
        else:
            hit, miss, out = PRICES.get(self.model, PRICES["deepseek-flash"])
            cached = min(cached, tin)
            cost = (cached * hit + (tin - cached) * miss + tout * out) / 1_000_000
            if is_peak():
                cost *= 2
        return Usage(tin, tout, 1, cost)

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


class DeepSeekProvider(Provider):
    """DeepSeek's OpenAI-format chat API. Thinking is off by default: slides need structure, not long
    reasoning, and thinking tokens are billed as output. Turn it on with RS_DEEPSEEK_THINKING=on."""
    name = "deepseek"

    def __init__(self, settings: Settings):
        super().__init__(settings)
        if not settings.deepseek_api_key:
            raise LLMError("DEEPSEEK_API_KEY is not set")
        self.model = settings.deepseek_model
        self.thinking = os.environ.get("RS_DEEPSEEK_THINKING", "off").strip().lower() in ("on", "true", "1", "enabled")

    def complete(self, system, prompt, *, max_tokens=4096, task="", context=None):
        url = f"{self.settings.deepseek_base_url}/chat/completions"
        body = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "max_tokens": max_tokens + (4096 if self.thinking else 0),
            "response_format": {"type": "json_object"},
            "thinking": {"type": "enabled" if self.thinking else "disabled"},
        }
        if not self.thinking:
            body["temperature"] = 0.7
        try:
            r = _post(url, body, {"Authorization": f"Bearer {self.settings.deepseek_api_key}"},
                      self.settings.ai_timeout_s)
        except LLMError as e:
            if e.status == 401:
                raise LLMError("DeepSeek refused the key (HTTP 401). Check DEEPSEEK_API_KEY in .env.", 401) from None
            if e.status == 402:
                raise LLMError("DeepSeek says the account has no balance (HTTP 402). Top it up on "
                               "platform.deepseek.com.", 402) from None
            if e.status in (400, 404) and "model" in str(e).lower():
                raise LLMError(f"DeepSeek doesn't know the model '{self.model}'. Set RS_DEEPSEEK_MODEL in .env "
                               "to deepseek-flash.", e.status) from None
            raise
        data = r.json()
        try:
            text = data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError):
            raise LLMError(f"DeepSeek returned no text: {str(data)[:300]}")
        if not text.strip():
            raise LLMError("DeepSeek returned an empty answer")
        u = data.get("usage", {})
        return text, self._usage(u.get("prompt_tokens", 0), u.get("completion_tokens", 0),
                                 u.get("prompt_cache_hit_tokens", 0))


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
    if settings.ai_provider == "deepseek":
        return DeepSeekProvider(settings)
    return MockProvider(settings)
