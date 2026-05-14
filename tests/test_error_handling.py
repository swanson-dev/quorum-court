"""Error handling — retry-once-then-fail for malformed LLM responses.

Strategy under test: when an Advocate or the Bench returns unparseable
output, ``call_and_parse`` retries exactly once with a reprimand appended.
If the retry also fails, it raises ``MalformedResponseError``. Every call,
including the retry, counts toward the case's API budget.
"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch

import pytest

from quorum_court.court import _empty_case_record, run_case
from quorum_court.errors import MalformedResponseError, QuorumCourtError
from quorum_court.parsing import RETRY_REPRIMAND, call_and_parse


# ---------------------------------------------------------------------------
# Unit — call_and_parse retry semantics.
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_call_and_parse_succeeds_without_retry() -> None:
    call_fn = AsyncMock(side_effect=['{"ok": true}'])
    record = _empty_case_record("Q")

    result = await call_and_parse(
        call_fn=call_fn,
        prompt="P",
        parser=json.loads,
        phase="hearing",
        provider="anthropic",
        model="m",
        case_record=record,
    )

    assert result == {"ok": True}
    assert call_fn.await_count == 1
    assert len(record.calls) == 1


@pytest.mark.asyncio
async def test_call_and_parse_retries_once_then_succeeds() -> None:
    # First response is junk; the retry returns valid JSON.
    call_fn = AsyncMock(side_effect=["not json at all", '{"ok": true}'])
    record = _empty_case_record("Q")

    result = await call_and_parse(
        call_fn=call_fn,
        prompt="P",
        parser=json.loads,
        phase="hearing",
        provider="anthropic",
        model="m",
        case_record=record,
    )

    assert result == {"ok": True}
    assert call_fn.await_count == 2
    # The retry is a real API call — it must count toward the budget.
    assert len(record.calls) == 2


@pytest.mark.asyncio
async def test_call_and_parse_raises_after_failed_retry() -> None:
    call_fn = AsyncMock(side_effect=["garbage", "still garbage"])

    with pytest.raises(MalformedResponseError) as exc_info:
        await call_and_parse(
            call_fn=call_fn,
            prompt="P",
            parser=json.loads,
            phase="convergence",
            provider="google",
            model="m",
        )

    assert call_fn.await_count == 2
    assert exc_info.value.phase == "convergence"
    assert "still garbage" in exc_info.value.raw_response
    # MalformedResponseError must be catchable as the base error type.
    assert isinstance(exc_info.value, QuorumCourtError)


@pytest.mark.asyncio
async def test_call_and_parse_retry_appends_reprimand() -> None:
    """The retry prompt must differ from the original — a reprimand is appended."""
    seen_prompts: list[str] = []

    async def recording_call(prompt: str) -> str:
        seen_prompts.append(prompt)
        return "never valid json"

    with pytest.raises(MalformedResponseError):
        await call_and_parse(
            call_fn=recording_call,
            prompt="ORIGINAL PROMPT",
            parser=json.loads,
            phase="hearing",
            provider="anthropic",
            model="m",
        )

    assert seen_prompts == ["ORIGINAL PROMPT", "ORIGINAL PROMPT" + RETRY_REPRIMAND]


@pytest.mark.asyncio
async def test_call_and_parse_does_not_retry_on_network_error() -> None:
    """Retry is for *parse* failures only — transient call errors propagate."""

    call_fn = AsyncMock(side_effect=ConnectionError("provider unreachable"))

    with pytest.raises(ConnectionError):
        await call_and_parse(
            call_fn=call_fn,
            prompt="P",
            parser=json.loads,
            phase="bench",
            provider="google",
            model="m",
        )

    assert call_fn.await_count == 1


# ---------------------------------------------------------------------------
# Integration — malformed responses inside a full case.
# ---------------------------------------------------------------------------


def _advocate(advocate: str, role: str, claim_type: str = "value") -> str:
    return json.dumps(
        {
            "advocate": advocate,
            "role": role,
            "position": f"{advocate}'s position",
            "claims": [
                {
                    "id": f"{advocate}1",
                    "statement": "s",
                    "reasoning": "r",
                    "type": claim_type,
                }
            ],
        }
    )


@pytest.mark.asyncio
async def test_run_case_surfaces_malformed_response_error() -> None:
    """A persistently malformed advocate response fails the case cleanly."""
    with (
        patch(
            "quorum_court.advocates.call_claude",
            new=AsyncMock(return_value="I am prose, not JSON."),
        ),
        patch(
            "quorum_court.advocates.call_codex",
            new=AsyncMock(return_value=_advocate("B", "attacker")),
        ),
        patch(
            "quorum_court.bench.call_gemini",
            new=AsyncMock(return_value="{}"),
        ),
    ):
        with pytest.raises(MalformedResponseError):
            await run_case("Q")


@pytest.mark.asyncio
async def test_retry_counts_toward_call_budget() -> None:
    """One advocate retry pushes a converged case from 6 calls to 7."""
    convergence = json.dumps(
        {
            "disagreement_type": "converged",
            "disputed_claim_ids": [],
            "reasoning": "agreement",
        }
    )
    # Claude R1-propose: junk, then valid (retry). Claude R2-attack: valid.
    claude = AsyncMock(
        side_effect=[
            "NOT JSON",
            _advocate("A", "proposer"),
            _advocate("A", "attacker"),
        ]
    )
    codex = AsyncMock(
        side_effect=[_advocate("B", "attacker"), _advocate("B", "proposer")]
    )
    gemini = AsyncMock(side_effect=[convergence, "Converged verdict."])

    with (
        patch("quorum_court.advocates.call_claude", new=claude),
        patch("quorum_court.advocates.call_codex", new=codex),
        patch("quorum_court.bench.call_gemini", new=gemini),
    ):
        verdict = await run_case("Q")

    # 4 hearing + 1 retry + 1 convergence + 0 bench + 1 verdict = 7.
    assert verdict.call_count == 7
    assert verdict.calls_by_provider["anthropic"] == 3
    assert verdict.calls_by_provider["openai"] == 2
    assert verdict.calls_by_provider["google"] == 2
