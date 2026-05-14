"""Opt-in real-API smoke test.

The rest of the suite mocks every SDK call — fast, free, deterministic, and
completely blind to whether the pinned model strings and SDK call shapes
actually work against live providers. This file closes that blind spot.

Skipped by default. To run:

    QC_RUN_SMOKE_TESTS=1 pytest tests/test_smoke_real_api.py -v

Requires real ANTHROPIC_API_KEY / OPENAI_API_KEY / GEMINI_API_KEY in the
environment. The ``smoke`` marker tells conftest.py NOT to inject dummy keys
for these tests.
"""

from __future__ import annotations

import os

import pytest

pytestmark = pytest.mark.smoke

_SMOKE_ENABLED = os.environ.get("QC_RUN_SMOKE_TESTS") == "1"
_SKIP_REASON = (
    "Real-API smoke test. Set QC_RUN_SMOKE_TESTS=1 and provide real "
    "ANTHROPIC_API_KEY / OPENAI_API_KEY / GEMINI_API_KEY to run."
)

_PROBE = "Reply with exactly one word: ok"


@pytest.mark.skipif(not _SMOKE_ENABLED, reason=_SKIP_REASON)
@pytest.mark.asyncio
async def test_claude_real_call_shape() -> None:
    from quorum_court.models import call_claude

    out = await call_claude(_PROBE)
    assert isinstance(out, str) and out.strip(), "Claude returned empty output"


@pytest.mark.skipif(not _SMOKE_ENABLED, reason=_SKIP_REASON)
@pytest.mark.asyncio
async def test_codex_real_call_shape() -> None:
    from quorum_court.models import call_codex

    out = await call_codex(_PROBE)
    assert isinstance(out, str) and out.strip(), "Codex/GPT returned empty output"


@pytest.mark.skipif(not _SMOKE_ENABLED, reason=_SKIP_REASON)
@pytest.mark.asyncio
async def test_gemini_real_call_shape() -> None:
    from quorum_court.models import call_gemini

    out = await call_gemini(_PROBE)
    assert isinstance(out, str) and out.strip(), "Gemini returned empty output"
