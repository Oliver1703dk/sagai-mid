"""Async OpenAI wrapper with structured output parsing and retry logic."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TypeVar

from openai import AsyncOpenAI, LengthFinishReasonError
from pydantic import BaseModel

from sagai_mid.config import Settings, get_settings
from sagai_mid.llm.schemas import LLMResult, TokenUsage

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"


def _model_supports_temperature(model: str) -> bool:
    """Check whether *model* accepts the ``temperature`` parameter.

    GPT-5.2 supports temperature only when ``reasoning_effort="none"``.
    Older GPT-5 family models (gpt-5, gpt-5-mini, gpt-5-nano, gpt-5.1)
    never support temperature.
    Grok reasoning models (e.g. grok-4-1-fast-reasoning) do not support
    temperature.
    """
    if model.startswith("gpt-5.2"):
        return True  # requires reasoning_effort="none"
    if model.startswith("gpt-5"):
        return False
    if "reasoning" in model and model.startswith("grok"):
        return False
    return True


def _is_reasoning_model(model: str) -> bool:
    """Check whether *model* is a reasoning model that needs longer timeouts.

    GPT-5 family (gpt-5, gpt-5-mini, gpt-5-nano, gpt-5.1) are always
    reasoning models.  GPT-5.2 is used with ``reasoning_effort="none"``
    in this codebase, so it behaves like a regular model.
    Grok reasoning models (e.g. grok-4-1-fast-reasoning) need longer
    timeouts but do NOT accept the ``reasoning_effort`` parameter.
    """
    if model.startswith("gpt-5.2"):
        return False
    if model.startswith("gpt-5"):
        return True
    return "reasoning" in model and model.startswith("grok")


# Minimum timeout (seconds) for reasoning models.
_REASONING_MIN_TIMEOUT: float = 120.0


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class LLMClientError(Exception):
    """Base exception for LLM client errors."""


class LLMRefusalError(LLMClientError):
    """Raised when the model refuses to produce structured output."""


class LLMParseError(LLMClientError):
    """Raised when the model output cannot be parsed into the target schema."""


# ---------------------------------------------------------------------------
# Client
# ---------------------------------------------------------------------------


class LLMClient:
    """Async wrapper around OpenAI's structured output API.

    Uses `client.chat.completions.parse()` with Pydantic models as
    `response_format` to get type-safe, validated responses from the LLM.
    """

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        api_key = self._settings.openai_api_key.get_secret_value()
        if (
            self._settings.grok_api_key is not None
            and self._settings.openai_base_url
            and "x.ai" in self._settings.openai_base_url
        ):
            api_key = self._settings.grok_api_key.get_secret_value()

        # Reasoning models need longer timeouts (internal chain-of-thought
        # can easily exceed 30 s).  Ensure at least _REASONING_MIN_TIMEOUT.
        timeout = self._settings.llm_request_timeout
        if _is_reasoning_model(self._settings.openai_model):
            timeout = max(timeout, _REASONING_MIN_TIMEOUT)

        self._client = AsyncOpenAI(
            api_key=api_key,
            timeout=timeout,
            max_retries=self._settings.llm_max_retries,
            base_url=self._settings.openai_base_url,
        )

    async def parse(
        self,
        model_class: type[T],
        system_prompt_file: str,
        user_content: str,
        *,
        temperature: float | None = None,
        max_retries: int = 2,
    ) -> LLMResult:
        """Send a structured output request and return a parsed LLMResult.

        Args:
            model_class: Pydantic model to parse the response into.
            system_prompt_file: Filename in the prompts/ directory (e.g. "detect_mismatch.txt").
            user_content: The user message content (typically JSON schemas/data).
            temperature: Override default temperature. None uses settings default.
            max_retries: Application-level retries for refusals/parse failures.
                         (HTTP-level retries are handled by the SDK.)

        Returns:
            LLMResult with parsed response, token usage, and model info.

        Raises:
            LLMRefusalError: Model refused after all retries.
            LLMParseError: Output couldn't be parsed after all retries.
            LLMClientError: Unexpected errors (length truncation, content filter, etc.).
        """
        system_prompt = self._load_prompt(system_prompt_file)
        temp = temperature if temperature is not None else self._settings.llm_temperature
        model = self._settings.openai_model
        last_error: Exception | None = None

        # Build model-dependent kwargs for the API call.
        # GPT-5 reasoning models: no temperature, pass reasoning_effort.
        # GPT-5.2: temperature only with reasoning_effort="none".
        # Grok reasoning models: no temperature, no reasoning_effort.
        # Everything else: temperature as normal.
        extra_kwargs: dict = {}
        if _is_reasoning_model(model):
            # Grok reasoning models don't accept reasoning_effort;
            # only GPT-5 family does.
            if model.startswith("gpt-5"):
                extra_kwargs["reasoning_effort"] = self._settings.reasoning_effort
            logger.debug(
                "Reasoning model %s: temperature omitted",
                model,
            )
        elif _model_supports_temperature(model):
            extra_kwargs["temperature"] = temp
            if model.startswith("gpt-5.2"):
                extra_kwargs["reasoning_effort"] = "none"

        for attempt in range(1, max_retries + 1):
            try:
                completion = await self._client.chat.completions.parse(
                    model=model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_content},
                    ],
                    response_format=model_class,
                    **extra_kwargs,
                )
            except LengthFinishReasonError as exc:
                raise LLMClientError("Response was truncated due to max_tokens limit") from exc

            message = completion.choices[0].message

            # Extract token usage
            usage = TokenUsage()
            if completion.usage:
                usage = TokenUsage(
                    prompt_tokens=completion.usage.prompt_tokens,
                    completion_tokens=completion.usage.completion_tokens,
                    total_tokens=completion.usage.total_tokens,
                )

            # Check for refusal
            if message.parsed is None:
                refusal_text = message.refusal or "No parsed output and no refusal message"
                logger.warning(
                    "LLM refusal (attempt %d/%d): %s", attempt, max_retries, refusal_text
                )
                last_error = LLMRefusalError(refusal_text)
                continue

            logger.info(
                "LLM parse success: model=%s, tokens=%d",
                completion.model,
                usage.total_tokens,
            )
            return LLMResult(
                parsed=message.parsed,
                usage=usage,
                model=completion.model,
                refusal=message.refusal,
            )

        # All retries exhausted
        raise last_error or LLMParseError("Failed to parse LLM output after all retries")

    @staticmethod
    def _load_prompt(filename: str) -> str:
        """Load a system prompt from the prompts directory.

        Reads at call time (not cached) so prompts can be edited without restart.
        """
        path = PROMPTS_DIR / filename
        if not path.exists():
            raise FileNotFoundError(f"Prompt file not found: {path}")
        return path.read_text(encoding="utf-8").strip()

    async def close(self) -> None:
        """Close the underlying HTTP client."""
        await self._client.close()
