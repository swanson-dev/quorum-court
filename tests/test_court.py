"""Tests #4, #5, #8 — full-case integration:
- value-disagreement honesty (no fake synthesis)
- call budget ≤ 15
- converged case skips Phase 3 entirely
- end-of-case call-summary logging
"""

from __future__ import annotations

import json
import logging
from unittest.mock import AsyncMock, patch

import pytest

from quorum_court.case_types import DisagreementType
from quorum_court.court import run_case


def _hearing_response(advocate: str, claims: list[dict], role: str = "proposer") -> str:
    return json.dumps(
        {
            "advocate": advocate,
            "role": role,
            "position": f"{advocate}'s position",
            "claims": claims,
        }
    )


# ---------------------------------------------------------------------------
# Test #4 — value disagreement: no synthesis, surfaced tradeoff.
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_value_disagreement_does_not_synthesize() -> None:
    a_resp = _hearing_response(
        "A",
        [{"id": "A1", "statement": "Speed matters most", "reasoning": "r", "type": "value"}],
    )
    b_resp = _hearing_response(
        "B",
        [
            {
                "id": "B1",
                "statement": "Reliability matters most",
                "reasoning": "r",
                "type": "value",
            }
        ],
        role="attacker",
    )
    convergence = json.dumps(
        {
            "disagreement_type": "diverge_value",
            "disputed_claim_ids": ["A1", "B1"],
            "reasoning": "Pure value clash.",
        }
    )
    verdict_text = (
        "Advocate A prioritizes shipping speed. Advocate B prioritizes reliability. "
        "This is a values choice the user must make."
    )

    # Hearing: claude called twice (R1 proposer, R2 attacker), codex twice
    # (R1 attacker, R2 proposer). For diverge_value, gemini is called for
    # convergence + verdict only (no bench — value claims aren't verifiable).
    with (
        patch(
            "quorum_court.advocates.call_claude",
            new=AsyncMock(side_effect=[a_resp, b_resp]),
        ),
        patch(
            "quorum_court.advocates.call_codex",
            new=AsyncMock(side_effect=[b_resp, a_resp]),
        ),
        patch(
            "quorum_court.bench.call_gemini",
            new=AsyncMock(side_effect=[convergence, verdict_text]),
        ),
    ):
        verdict = await run_case("Should we ship fast or reliably?")

    assert verdict.disagreement_type == DisagreementType.DIVERGE_VALUE
    assert verdict.unresolved_tradeoff is not None
    assert verdict.winning_advocate is None
    text = verdict.transcript.verdict_text.lower()
    assert any(
        marker in text for marker in ("values choice", "tradeoff", "values disagreement")
    ), f"Verdict text missing values-marker tripwire: {text!r}"


# ---------------------------------------------------------------------------
# Test #5 — call budget ≤ 15 even with many disputed claims.
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_full_case_call_budget_is_at_most_15() -> None:
    a_resp = _hearing_response(
        "A",
        [
            {
                "id": f"A{i}",
                "statement": f"claim A{i}",
                "reasoning": "r",
                "type": "factual",
            }
            for i in range(10)
        ],
    )
    b_resp = _hearing_response(
        "B",
        [
            {
                "id": f"B{i}",
                "statement": f"claim B{i}",
                "reasoning": "r",
                "type": "factual",
            }
            for i in range(10)
        ],
        role="attacker",
    )
    # Convergence flags 20 disputed claims — orchestrator must cap.
    convergence = json.dumps(
        {
            "disagreement_type": "diverge_factual",
            "disputed_claim_ids": [f"A{i}" for i in range(10)]
            + [f"B{i}" for i in range(10)],
            "reasoning": "Many factual disputes.",
        }
    )
    verify_resp = json.dumps(
        {
            "claim_id": "x",
            "verdict": "supported",
            "reasoning": "r",
            "sources_needed": False,
        }
    )
    final = "Resolved with Advocate A on most verified claims."

    # Provide more responses than needed. Budget cap means many won't be consumed.
    gemini_responses = [convergence] + [verify_resp] * 20 + [final]

    with (
        patch(
            "quorum_court.advocates.call_claude",
            new=AsyncMock(side_effect=[a_resp, b_resp]),
        ),
        patch(
            "quorum_court.advocates.call_codex",
            new=AsyncMock(side_effect=[b_resp, a_resp]),
        ),
        patch(
            "quorum_court.bench.call_gemini",
            new=AsyncMock(side_effect=gemini_responses),
        ),
    ):
        verdict = await run_case("Q with many factual disputes")

    assert verdict.call_count <= 15, (
        f"Call budget exceeded: {verdict.call_count}. "
        f"By provider: {verdict.calls_by_provider}"
    )
    # Sanity: provider breakdown adds up.
    assert sum(verdict.calls_by_provider.values()) == verdict.call_count


# ---------------------------------------------------------------------------
# Test #8 — converged case: Phase 3 skipped entirely (0 bench calls).
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_converged_case_skips_phase_3() -> None:
    a_resp = _hearing_response(
        "A",
        [{"id": "A1", "statement": "agree", "reasoning": "r", "type": "factual"}],
    )
    b_resp = _hearing_response(
        "B",
        [{"id": "B1", "statement": "agree", "reasoning": "r", "type": "factual"}],
        role="attacker",
    )
    convergence = json.dumps(
        {
            "disagreement_type": "converged",
            "disputed_claim_ids": [],
            "reasoning": "Substantive agreement.",
        }
    )
    final_text = "Both advocates converge on the position that X."

    gemini_mock = AsyncMock(side_effect=[convergence, final_text])
    with (
        patch(
            "quorum_court.advocates.call_claude",
            new=AsyncMock(side_effect=[a_resp, b_resp]),
        ),
        patch(
            "quorum_court.advocates.call_codex",
            new=AsyncMock(side_effect=[b_resp, a_resp]),
        ),
        patch("quorum_court.bench.call_gemini", new=gemini_mock),
    ):
        verdict = await run_case("Q with agreement")

    assert verdict.disagreement_type == DisagreementType.CONVERGED
    # 4 hearing + 1 convergence + 0 bench + 1 verdict = 6
    assert verdict.call_count == 6, (
        f"Converged case should make exactly 6 calls; got {verdict.call_count}"
    )
    assert len(verdict.resolved_claims) == 0, (
        "Phase 3 was skipped, so there should be no verifications."
    )
    # Exactly one convergence + one verdict gemini call — no bench.
    assert gemini_mock.await_count == 2, (
        f"Gemini should be called only twice in a converged case (convergence + "
        f"verdict); got {gemini_mock.await_count}"
    )
    # Per-provider breakdown sanity.
    assert verdict.calls_by_provider.get("anthropic", 0) == 2
    assert verdict.calls_by_provider.get("openai", 0) == 2
    assert verdict.calls_by_provider.get("google", 0) == 2


# ---------------------------------------------------------------------------
# Spec requirement — log call count + per-provider breakdown every case.
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_run_case_logs_call_summary(caplog: pytest.LogCaptureFixture) -> None:
    a_resp = _hearing_response(
        "A",
        [{"id": "A1", "statement": "agree", "reasoning": "r", "type": "factual"}],
    )
    b_resp = _hearing_response(
        "B",
        [{"id": "B1", "statement": "agree", "reasoning": "r", "type": "factual"}],
        role="attacker",
    )
    convergence = json.dumps(
        {
            "disagreement_type": "converged",
            "disputed_claim_ids": [],
            "reasoning": "Substantive agreement.",
        }
    )

    with (
        patch(
            "quorum_court.advocates.call_claude",
            new=AsyncMock(side_effect=[a_resp, b_resp]),
        ),
        patch(
            "quorum_court.advocates.call_codex",
            new=AsyncMock(side_effect=[b_resp, a_resp]),
        ),
        patch(
            "quorum_court.bench.call_gemini",
            new=AsyncMock(side_effect=[convergence, "Converged verdict."]),
        ),
        caplog.at_level(logging.INFO, logger="quorum_court.court"),
    ):
        verdict = await run_case("Q with agreement")

    summary_records = [
        r for r in caplog.records if "call" in r.getMessage().lower()
    ]
    assert summary_records, "expected an end-of-case call-summary log record"
    message = summary_records[-1].getMessage()
    # The spec requires both the count and the per-provider breakdown.
    assert str(verdict.call_count) in message
    assert "anthropic" in message
    assert "openai" in message
    assert "google" in message
