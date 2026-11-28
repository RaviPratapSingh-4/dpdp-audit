import json
import logging
import os
import time
from collections import deque
from dataclasses import dataclass, field

import httpx
from dotenv import load_dotenv

log = logging.getLogger("llm")

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


class ProviderError(Exception):
    def __init__(self, msg: str, retryable: bool = False, retry_after: float | None = None):
        super().__init__(msg)
        self.retryable = retryable
        self.retry_after = retry_after


class LLMUnavailable(Exception):
    """Every configured provider failed."""


@dataclass
class Settings:
    groq_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    gemini_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    order: tuple[str, ...] = ("groq", "gemini")
    groq_tpm: int = 6500
    max_output_tokens: int = 1500

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()
        order = tuple(p.strip() for p in (os.getenv("LLM_PROVIDER_ORDER") or "groq,gemini").split(",") if p.strip())
        return cls(
            groq_key=os.getenv("GROQ_API_KEY") or "",
            groq_model=os.getenv("GROQ_MODEL") or "openai/gpt-oss-120b",
            gemini_key=os.getenv("GEMINI_API_KEY") or "",
            gemini_model=os.getenv("GEMINI_MODEL") or "gemini-2.5-flash",
            order=order,
        )


@dataclass
class LLMResult:
    data: dict
    provider: str
    model: str
    latency_s: float
    usage: dict = field(default_factory=dict)


def _retry_after(resp: httpx.Response) -> float | None:
    try:
        return float(resp.headers.get("retry-after", ""))
    except ValueError:
        return None


class LLMClient:
    def __init__(self, settings: Settings | None = None, transport=None, sleep=time.sleep):
        self.s = settings or Settings.from_env()
        self.http = httpx.Client(timeout=httpx.Timeout(60.0), transport=transport)
        self.sleep = sleep
        self._window: deque[tuple[float, int]] = deque()

    def close(self) -> None:
        self.http.close()

    def complete_json(self, system: str, user: str, schema: dict, name: str = "result",
                      order: tuple[str, ...] | None = None) -> LLMResult:
        errors = []
        for provider in order or self.s.order:
            if not self._key(provider):
                errors.append(f"{provider}: no API key")
                continue
            start = time.monotonic()
            try:
                data, usage = self._attempt(lambda: self._call(provider, system, user, schema, name))
            except ProviderError as e:
                log.warning("llm provider=%s failed: %s", provider, e)
                errors.append(f"{provider}: {e}")
                continue
            model = self.s.groq_model if provider == "groq" else self.s.gemini_model
            latency = time.monotonic() - start
            log.info("llm provider=%s model=%s latency=%.1fs usage=%s", provider, model, latency, usage)
            return LLMResult(data=data, provider=provider, model=model, latency_s=latency, usage=usage)
        raise LLMUnavailable("; ".join(errors))

    def _key(self, provider: str) -> str:
        return {"groq": self.s.groq_key, "gemini": self.s.gemini_key}.get(provider, "")

    def _attempt(self, fn):
        for i in range(3):
            try:
                return fn()
            except ProviderError as e:
                if not e.retryable or i == 2 or (e.retry_after or 0) > 30:
                    raise
                self.sleep(e.retry_after or 2 * (i + 1))

    def _call(self, provider, system, user, schema, name):
        if provider == "groq":
            return self._groq(system, user, schema, name)
        return self._gemini(system, user, schema, name)

    def _throttle(self, est: int) -> None:
        now = time.monotonic()
        w = self._window
        while w and now - w[0][0] > 60:
            w.popleft()
        while w and sum(t for _, t in w) + est > self.s.groq_tpm:
            self.sleep(max(0.0, 60 - (time.monotonic() - w[0][0])) + 0.5)
            w.popleft()
        w.append((time.monotonic(), est))

    def _post(self, url: str, headers: dict, body: dict) -> dict:
        try:
            resp = self.http.post(url, headers=headers, json=body)
        except httpx.TimeoutException as e:
            raise ProviderError("timeout", retryable=True) from e
        except httpx.HTTPError as e:
            raise ProviderError(f"network error {type(e).__name__}", retryable=True) from e
        if resp.status_code == 429 or resp.status_code >= 500:
            raise ProviderError(f"HTTP {resp.status_code}", retryable=True, retry_after=_retry_after(resp))
        if resp.status_code >= 400:
            raise ProviderError(f"HTTP {resp.status_code}: {resp.text[:600]}")
        return resp.json()

    @staticmethod
    def _parse(text: str) -> dict:
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise ProviderError("output was not valid JSON") from e
        if not isinstance(data, dict):
            raise ProviderError("output was not a JSON object")
        return data

    def _groq(self, system, user, schema, name):
        self._throttle((len(system) + len(user)) // 3 + self.s.max_output_tokens)
        body = {
            "model": self.s.groq_model, "temperature": 0,
            "max_completion_tokens": self.s.max_output_tokens,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": name, "strict": True, "schema": schema}},
        }
        if "gpt-oss" in self.s.groq_model:
            body["reasoning_effort"] = "low"
        r = self._post(GROQ_URL, {"Authorization": f"Bearer {self.s.groq_key}"}, body)
        content = ((r.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
        return self._parse(content), r.get("usage", {})

    def _gemini(self, system, user, schema, name):
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {
                "temperature": 0,
                "responseMimeType": "application/json",
                "responseJsonSchema": schema,
            },
        }
        r = self._post(GEMINI_URL.format(model=self.s.gemini_model),
                       {"x-goog-api-key": self.s.gemini_key}, body)
        cands = r.get("candidates") or []
        if not cands:
            raise ProviderError("no candidates returned")
        parts = (cands[0].get("content") or {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        return self._parse(text), r.get("usageMetadata", {})
    