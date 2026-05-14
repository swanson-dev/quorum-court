"""Provider clients and model defaults.

Three native idioms, no false unification. ``call_claude``, ``call_codex``,
``call_gemini`` are deliberately three separate functions with no shared
base class and no Provider protocol. The SDKs disagree on async, on
reasoning params, on response shape — papering over those differences would
hide the bugs you actually need to see.

If a v2 ever justifies unification, the duplication makes the refactor
mechanical. The abstraction would make it painful.
"""

from __future__ import annotations

import os
from typing import Literal

from anthropic import AsyncAnthropic
from google import genai
from openai import AsyncOpenAI

from quorum_court.errors import MissingAPIKeyError
from quorum_court.mock import mock_claude, mock_codex, mock_enabled, mock_gemini

DEFAULT_ADVOCATE_A_MODEL: str = os.environ.get("QC_ADVOCATE_A_MODEL", "claude-opus-4-7")
DEFAULT_ADVOCATE_B_MODEL: str = os.environ.get("QC_ADVOCATE_B_MODEL", "gpt-5")
DEFAULT_BENCH_MODEL: str = os.environ.get("QC_BENCH_MODEL", "gemini-2.5-pro")

ADVOCATE_A_PROVIDER: Literal["anthropic"] = "anthropic"
ADVOCATE_B_PROVIDER: Literal["openai"] = "openai"
BENCH_PROVIDER: Literal["google"] = "google"

REQUIRED_ENV_KEYS: tuple[str, ...] = (
    "ANTHROPIC_API_KEY",
    "OPENAI_API_KEY",
    "GEMINI_API_KEY",
)


def validate_api_keys() -> None:
    """Fail fast if any provider key is missing.

    No same-provider fallback by design — if Gemini is unavailable, the case
    fails. Don't silently downgrade to Claude-judges-Claude.

    Mock mode (``QC_MOCK_MODE=1``) skips the check entirely: it never reaches
    a real provider, so no keys are required.
    """
    if mock_enabled():
        return
    missing = [k for k in REQUIRED_ENV_KEYS if not os.environ.get(k)]
    if missing:
        raise MissingAPIKeyError(missing)


# --- Anthropic ---------------------------------------------------------------

_anthropic_client: AsyncAnthropic | None = None


def _get_anthropic() -> AsyncAnthropic:
    global _anthropic_client
    if _anthropic_client is None:
        _anthropic_client = AsyncAnthropic()
    return _anthropic_client


async def call_claude(
    prompt: str,
    *,
    model: str = DEFAULT_ADVOCATE_A_MODEL,
    max_tokens: int = 4096,
) -> str:
    """Anthropic native: messages.create + content-block text join."""
    if mock_enabled():
        return mock_claude(prompt)
    client = _get_anthropic()
    response = await client.messages.create(
        model=model,
        max_tokens=max_tokens,
        messages=[{"role": "user", "content": prompt}],
    )
    return "".join(
        block.text for block in response.content if getattr(block, "type", None) == "text"
    )


# --- OpenAI ------------------------------------------------------------------

_openai_client: AsyncOpenAI | None = None


def _get_openai() -> AsyncOpenAI:
    global _openai_client
    if _openai_client is None:
        _openai_client = AsyncOpenAI()
    return _openai_client


async def call_codex(prompt: str, *, model: str = DEFAULT_ADVOCATE_B_MODEL) -> str:
    """OpenAI native: responses.create with output_text convenience.

    The responses API is the right surface for reasoning-tier models —
    proper reasoning-token handling and structured output support.
    """
    if mock_enabled():
        return mock_codex(prompt)
    client = _get_openai()
    response = await client.responses.create(model=model, input=prompt)
    return response.output_text


# --- Google ------------------------------------------------------------------

_gemini_client: genai.Client | None = None


def _get_gemini() -> genai.Client:
    global _gemini_client
    if _gemini_client is None:
        _gemini_client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))
    return _gemini_client


async def call_gemini(prompt: str, *, model: str = DEFAULT_BENCH_MODEL) -> str:
    """Google native: client.aio.models.generate_content (native async).

    The historical asyncio.to_thread workaround is no longer needed — the
    google-genai SDK exposes async natively under ``client.aio``. If that
    ever regresses, swap the body of this function only; nothing else
    needs to change.
    """
    if mock_enabled():
        return mock_gemini(prompt)
    client = _get_gemini()
    response = await client.aio.models.generate_content(
        model=model,
        contents=prompt,
    )
    return response.text or ""
