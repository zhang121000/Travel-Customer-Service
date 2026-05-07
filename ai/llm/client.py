from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncGenerator
from dataclasses import dataclass, field

import httpx

from ..conf.config import get_config

logger = logging.getLogger(__name__)

_RETRYABLE_STATUS_CODES = {429, 500, 502, 503}
_MAX_RETRIES = 3
_BASE_BACKOFF = 1.0  # seconds


@dataclass
class ChatMessage:
    role: str
    content: str


@dataclass
class ChatCompletionResponse:
    content: str
    model: str
    usage: dict[str, int] = field(default_factory=dict)


class LLMClient:
    def __init__(self) -> None:
        cfg = get_config().llm
        self._api_key = cfg.api_key
        self._base_url = cfg.base_url.rstrip("/")
        self._model = cfg.model
        self._temperature = cfg.temperature
        self._max_tokens = cfg.max_tokens
        self._client = httpx.AsyncClient(timeout=httpx.Timeout(30.0, connect=10.0))

    async def close(self) -> None:
        """Close the underlying HTTP client and release connections."""
        await self._client.aclose()

    def __del__(self) -> None:
        if hasattr(self, "_client") and not self._client.is_closed:
            try:
                import asyncio
                loop = asyncio.get_running_loop()
                loop.create_task(self.close())
            except RuntimeError:
                # No running event loop; best-effort sync close
                pass

    async def _request_with_retry(
        self,
        method: str,
        url: str,
        *,
        json: dict | None = None,
        headers: dict[str, str] | None = None,
    ) -> httpx.Response:
        """Send an HTTP request with retry + exponential backoff for transient errors."""
        last_exc: Exception | None = None
        for attempt in range(_MAX_RETRIES):
            try:
                resp = await self._client.request(
                    method, url, json=json, headers=headers,
                )
                if resp.status_code in _RETRYABLE_STATUS_CODES and attempt < _MAX_RETRIES - 1:
                    retry_after = resp.headers.get("retry-after")
                    if retry_after is not None:
                        delay = float(retry_after)
                    else:
                        delay = _BASE_BACKOFF * (2 ** attempt)
                    logger.warning(
                        "LLM request returned %d, retrying in %.1fs (attempt %d/%d)",
                        resp.status_code, delay, attempt + 1, _MAX_RETRIES,
                    )
                    await asyncio.sleep(delay)
                    continue
                resp.raise_for_status()
                return resp
            except httpx.HTTPStatusError:
                raise
            except (httpx.ConnectError, httpx.ReadTimeout, httpx.WriteTimeout) as exc:
                last_exc = exc
                if attempt < _MAX_RETRIES - 1:
                    delay = _BASE_BACKOFF * (2 ** attempt)
                    logger.warning(
                        "LLM request failed (%s), retrying in %.1fs (attempt %d/%d)",
                        exc, delay, attempt + 1, _MAX_RETRIES,
                    )
                    await asyncio.sleep(delay)
                else:
                    raise
        # Should not reach here, but satisfy the type checker
        raise last_exc or RuntimeError("LLM request failed after retries")  # type: ignore[misc]

    async def chat_completion(
        self,
        messages: list[ChatMessage],
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        response_format: dict | None = None,
    ) -> ChatCompletionResponse:
        payload: dict = {
            "model": model or self._model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": temperature if temperature is not None else self._temperature,
            "max_tokens": max_tokens if max_tokens is not None else self._max_tokens,
        }
        if response_format:
            payload["response_format"] = response_format

        resp = await self._request_with_retry(
            "POST",
            f"{self._base_url}/chat/completions",
            json=payload,
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            },
        )
        data = resp.json()

        choice = data["choices"][0]
        return ChatCompletionResponse(
            content=choice["message"]["content"],
            model=data.get("model", ""),
            usage=data.get("usage", {}),
        )

    async def stream_chat_completion(
        self,
        messages: list[ChatMessage],
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> AsyncGenerator[str, None]:
        payload: dict = {
            "model": model or self._model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": temperature if temperature is not None else self._temperature,
            "max_tokens": max_tokens if max_tokens is not None else self._max_tokens,
            "stream": True,
        }

        # Streaming uses a longer timeout (120s) for the connection.
        async with httpx.AsyncClient(timeout=httpx.Timeout(120.0, connect=10.0)) as streaming_client:
            last_exc: Exception | None = None
            for attempt in range(_MAX_RETRIES):
                try:
                    async with streaming_client.stream(
                        "POST",
                        f"{self._base_url}/chat/completions",
                        json=payload,
                        headers={
                            "Authorization": f"Bearer {self._api_key}",
                            "Content-Type": "application/json",
                        },
                    ) as resp:
                        if resp.status_code in _RETRYABLE_STATUS_CODES and attempt < _MAX_RETRIES - 1:
                            retry_after = resp.headers.get("retry-after")
                            if retry_after is not None:
                                delay = float(retry_after)
                            else:
                                delay = _BASE_BACKOFF * (2 ** attempt)
                            logger.warning(
                                "LLM stream returned %d, retrying in %.1fs (attempt %d/%d)",
                                resp.status_code, delay, attempt + 1, _MAX_RETRIES,
                            )
                            await asyncio.sleep(delay)
                            continue
                        resp.raise_for_status()
                        async for line in resp.aiter_lines():
                            if not line.startswith("data: "):
                                continue
                            data_str = line[6:]
                            if data_str.strip() == "[DONE]":
                                break
                            try:
                                chunk = json.loads(data_str)
                                delta = chunk["choices"][0].get("delta", {})
                                content = delta.get("content", "")
                                if content:
                                    yield content
                            except (json.JSONDecodeError, KeyError, IndexError):
                                continue
                        return  # successfully finished streaming
                except (httpx.ConnectError, httpx.ReadTimeout, httpx.WriteTimeout) as exc:
                    last_exc = exc
                    if attempt < _MAX_RETRIES - 1:
                        delay = _BASE_BACKOFF * (2 ** attempt)
                        logger.warning(
                            "LLM stream failed (%s), retrying in %.1fs (attempt %d/%d)",
                            exc, delay, attempt + 1, _MAX_RETRIES,
                        )
                        await asyncio.sleep(delay)
                    else:
                        raise
            raise last_exc or RuntimeError("LLM stream failed after retries")  # type: ignore[misc]


_client: LLMClient | None = None


def get_llm_client() -> LLMClient:
    global _client
    if _client is None:
        _client = LLMClient()
    return _client
