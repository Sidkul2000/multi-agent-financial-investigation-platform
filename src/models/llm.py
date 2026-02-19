"""
LLM factory with multi-provider support and automatic retry logic.

Supports:
  - gemini  : Google Gemini (gemini-2.0-flash, gemini-2.0-flash-lite, gemini-1.5-flash-8b)
  - openai  : OpenAI (gpt-4o-mini recommended - cheapest)
  - groq    : Groq (free tier, very fast - llama-3.3-70b-versatile)

Set LLM_PROVIDER in .env to switch providers.
"""

import logging
import re
import site
import sys
import time
from typing import Any

# Ensure user site-packages is in sys.path.
# This matters for uvicorn reload workers which may not inherit the user site-packages
# path when packages were installed with `pip install --user`.
_user_site = site.getusersitepackages()
if _user_site and _user_site not in sys.path:
    sys.path.insert(0, _user_site)

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import BaseMessage

from src.config import settings

logger = logging.getLogger(__name__)

# Seconds to wait between retries (doubles each attempt)
_INITIAL_BACKOFF = 2.0
_MAX_BACKOFF = 60.0


def _create_gemini(model: str, temperature: float) -> BaseChatModel:
    from langchain_google_genai import ChatGoogleGenerativeAI

    if not settings.google_api_key:
        raise ValueError("GOOGLE_API_KEY is required for Gemini provider")

    return ChatGoogleGenerativeAI(
        model=model,
        google_api_key=settings.google_api_key,
        temperature=temperature,
    )


def _create_openai(model: str, temperature: float) -> BaseChatModel:
    try:
        from langchain_openai import ChatOpenAI
    except ImportError:
        raise ImportError(
            "langchain-openai is not installed. Run: pip install langchain-openai"
        )

    if not settings.openai_api_key:
        raise ValueError(
            "OPENAI_API_KEY is required for OpenAI provider. "
            "Get your key at https://platform.openai.com/api-keys"
        )

    return ChatOpenAI(
        model=model,
        api_key=settings.openai_api_key,
        temperature=temperature,
    )


def _create_groq(model: str, temperature: float) -> BaseChatModel:
    try:
        from langchain_groq import ChatGroq
    except ImportError:
        raise ImportError(
            "langchain-groq is not installed. Run: pip install langchain-groq"
        )

    if not settings.groq_api_key:
        raise ValueError(
            "GROQ_API_KEY is required for Groq provider. "
            "Get your free key at https://console.groq.com"
        )

    return ChatGroq(
        model=model,
        api_key=settings.groq_api_key,
        temperature=temperature,
    )


_FACTORIES = {
    "gemini": _create_gemini,
    "openai": _create_openai,
    "groq": _create_groq,
}


def create_llm(temperature: float = 0.0) -> "RetryingLLM":
    """
    Create an LLM instance based on the configured provider.

    Provider and model are read from settings (env vars):
      LLM_PROVIDER=gemini   LLM_MODEL=gemini-2.0-flash
      LLM_PROVIDER=openai   LLM_MODEL=gpt-4o-mini
      LLM_PROVIDER=groq     LLM_MODEL=llama-3.3-70b-versatile
    """
    provider = settings.llm_provider.lower()
    model = settings.llm_model

    factory = _FACTORIES.get(provider)
    if not factory:
        raise ValueError(
            f"Unknown LLM_PROVIDER '{provider}'. "
            f"Choose from: {list(_FACTORIES.keys())}"
        )

    logger.info(f"Initializing LLM: provider={provider}, model={model}, temperature={temperature}")
    llm = factory(model=model, temperature=temperature)
    return RetryingLLM(llm, max_retries=settings.llm_max_retries)


class RetryingLLM:
    """
    Thin wrapper that adds exponential-backoff retry around any LangChain LLM.

    Retries on:
      - 429 rate-limit / quota-exceeded errors (waits for retry-after if present)
      - 500 / 502 / 503 transient server errors
    """

    def __init__(self, llm: BaseChatModel, max_retries: int = 3):
        self._llm = llm
        self._max_retries = max_retries

    # -------------------------------------------------------------------------
    # Core invoke with retry
    # -------------------------------------------------------------------------
    def invoke(self, messages: Any, **kwargs) -> Any:
        backoff = _INITIAL_BACKOFF
        for attempt in range(self._max_retries + 1):
            try:
                return self._llm.invoke(messages, **kwargs)
            except Exception as exc:
                wait = self._classify_and_wait(exc, attempt, backoff)
                if wait is None:
                    raise  # not retryable
                logger.warning(
                    f"LLM call failed (attempt {attempt + 1}/{self._max_retries + 1}): "
                    f"{type(exc).__name__}: {exc}. Retrying in {wait:.1f}s..."
                )
                time.sleep(wait)
                backoff = min(backoff * 2, _MAX_BACKOFF)
        # Should not reach here, but raise the last exception
        raise RuntimeError("LLM retry limit exceeded")

    # -------------------------------------------------------------------------
    # Helpers
    # -------------------------------------------------------------------------
    def _classify_and_wait(self, exc: Exception, attempt: int, backoff: float) -> float | None:
        """Return seconds to wait, or None if error is not retryable."""
        if attempt >= self._max_retries:
            return None

        error_str = str(exc).lower()
        is_rate_limit = "429" in str(exc) or "quota" in error_str or "rate limit" in error_str
        is_server_error = any(code in str(exc) for code in ("500", "502", "503"))

        if not (is_rate_limit or is_server_error):
            return None

        if is_rate_limit:
            # Daily token limits (TPD) won't recover within any reasonable retry window.
            # Groq message contains "tokens per day (TPD)" — stop retrying immediately.
            if "per day" in error_str:
                return None

            # Honour the Retry-After hint from the API if present.
            # Groq format: "Please try again in 8m41.856s" or "retry in 521.856s"
            match = re.search(
                r"(?:retry|try again) in (?:(\d+)m\s*)?(\d+(?:\.\d+)?)\s*s",
                str(exc), re.IGNORECASE,
            )
            if match:
                minutes = float(match.group(1) or 0)
                seconds = float(match.group(2) or 0)
                suggested = minutes * 60 + seconds + 1.0
                return min(suggested, _MAX_BACKOFF)

        return backoff

    # -------------------------------------------------------------------------
    # Delegate everything else to the underlying LLM
    # -------------------------------------------------------------------------
    def __getattr__(self, name: str) -> Any:
        return getattr(self._llm, name)
