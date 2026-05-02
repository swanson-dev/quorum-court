"""Tests #2, #3, #6 — Bench: convergence classification, output schema,
parallel verification."""

from __future__ import annotations

import asyncio
import json
import time
from unittest.mock import AsyncMock, patch

import pytest
from pydantic import ValidationError

from quorum_court.bench import (
    classify_convergence,
    verify_claim,
    verify_claims_parallel,
)
from quorum_court.case_types import (
    AdvocateTurn,
    Claim,
    ClaimType,
    ConvergenceCheck,
    DisagreementType,
    HearingRound,
    VerificationResult,
)


def _stub_round() -> HearingRound:
    return HearingRound(
        round_number=1,
        proposer_turn=AdvocateTurn(
            advocate="A",
            role="proposer",
            position="A's position",
            claims=[
                Claim(id="A1", statement="s", reasoning="r", type=ClaimType.FACTUAL)
            ],
        ),
        attacker_turn=AdvocateTurn(
            advocate="B",
            role="attacker",
            position="B's attack",
            claims=[
                Claim(id="B1", statement="s", reasoning="r", type=ClaimType.FACTUAL)
            ],
        ),
    )


# ---------------------------------------------------------------------------
# Test #2 — convergence classification across all four outcomes.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "classifier_output,expected",
    [
        ("converged", DisagreementType.CONVERGED),
        ("diverge_factual", DisagreementType.DIVERGE_FACTUAL),
        ("diverge_causal", DisagreementType.DIVERGE_CAUSAL),
        ("diverge_value", DisagreementType.DIVERGE_VALUE),
    ],
)
@pytest.mark.asyncio
async def test_convergence_classification_covers_all_four_types(
    classifier_output: str, expected: DisagreementType
) -> None:
    fake = json.dumps(
        {
            "disagreement_type": classifier_output,
            "disputed_claim_ids": [],
            "reasoning": "test",
        }
    )
    with patch(
        "quorum_court.bench.call_gemini", new=AsyncMock(return_value=fake)
    ):
        check = await classify_convergence(
            question="Q?", rounds=[_stub_round(), _stub_round()]
        )
    assert isinstance(check, ConvergenceCheck)
    assert check.disagreement_type == expected


# ---------------------------------------------------------------------------
# Test #3 — Bench output schema cannot carry a position field. Structural
# guarantee that the Bench does not generate new positions.
# ---------------------------------------------------------------------------


def test_verification_result_schema_has_no_position_field() -> None:
    assert "position" not in VerificationResult.model_fields


def test_verification_result_rejects_extra_fields() -> None:
    """extra='forbid' makes 'no new positions' a parse-time guarantee."""
    with pytest.raises(ValidationError):
        VerificationResult(
            claim_id="A1",
            verdict="supported",
            reasoning="x",
            sources_needed=False,
            position="should not be allowed",  # type: ignore[call-arg]
        )


@pytest.mark.asyncio
async def test_verify_claim_returns_valid_verification_result() -> None:
    fake = json.dumps(
        {
            "claim_id": "A1",
            "verdict": "supported",
            "reasoning": "Survey corroborates.",
            "sources_needed": False,
        }
    )
    with patch(
        "quorum_court.bench.call_gemini", new=AsyncMock(return_value=fake)
    ):
        result = await verify_claim(
            Claim(id="A1", statement="s", reasoning="r", type=ClaimType.FACTUAL)
        )
    assert isinstance(result, VerificationResult)
    assert result.claim_id == "A1"
    assert result.verdict in {"supported", "refuted", "unverifiable"}


# ---------------------------------------------------------------------------
# Test #6 — parallel verification. Sequential implementation will fail this.
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_phase_3_runs_bench_calls_concurrently() -> None:
    sleep_duration = 0.1
    n_claims = 4

    async def slow_gemini(prompt: str, *, model: str | None = None) -> str:
        await asyncio.sleep(sleep_duration)
        return json.dumps(
            {
                "claim_id": "stub",
                "verdict": "supported",
                "reasoning": "x",
                "sources_needed": False,
            }
        )

    claims = [
        Claim(id=f"C{i}", statement="s", reasoning="r", type=ClaimType.FACTUAL)
        for i in range(n_claims)
    ]

    with patch("quorum_court.bench.call_gemini", new=slow_gemini):
        start = time.monotonic()
        results = await verify_claims_parallel(claims)
        elapsed = time.monotonic() - start

    assert len(results) == n_claims
    sequential_lower_bound = sleep_duration * n_claims
    # Parallel should finish in ~one sleep, well under the sequential bound.
    assert elapsed < sequential_lower_bound * 0.6, (
        f"Phase 3 ran sequentially: elapsed={elapsed:.3f}s "
        f"(sequential would take >= {sequential_lower_bound:.3f}s)"
    )
