"""Phases 2, 3, 4 — Convergence, Bench verification, Verdict. All Gemini.

The Bench has no persona and never generates new positions. The Pydantic
schema enforces this structurally; the prompt reinforces it; the test suite
asserts both layers.
"""

from __future__ import annotations

import asyncio
import json

from quorum_court.case_types import (
    CallRecord,
    CaseRecord,
    Claim,
    ConvergenceCheck,
    HearingRound,
    VerificationResult,
)
from quorum_court.models import (
    BENCH_PROVIDER,
    DEFAULT_BENCH_MODEL,
    call_gemini,  # re-exported for test patching
)
from quorum_court.prompts import (
    BENCH_VERIFIER,
    CONVERGENCE_CLASSIFIER,
    VERDICT_RENDER,
)

__all__ = [
    "call_gemini",
    "classify_convergence",
    "verify_claim",
    "verify_claims_parallel",
    "render_verdict",
]


def _strip_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        first_nl = text.find("\n")
        if first_nl >= 0:
            text = text[first_nl + 1 :]
        if text.endswith("```"):
            text = text[:-3]
    return text.strip()


def _record_call(case_record: CaseRecord | None, phase: str) -> None:
    if case_record is None:
        return
    case_record.calls.append(
        CallRecord(provider=BENCH_PROVIDER, phase=phase, model=DEFAULT_BENCH_MODEL)  # type: ignore[arg-type]
    )


def _round_payload(rounds: list[HearingRound]) -> tuple[str, str]:
    r1 = json.dumps(rounds[0].model_dump(mode="json"), indent=2) if len(rounds) > 0 else "{}"
    r2 = json.dumps(rounds[1].model_dump(mode="json"), indent=2) if len(rounds) > 1 else "{}"
    return r1, r2


async def classify_convergence(
    *,
    question: str,
    rounds: list[HearingRound],
    case_record: CaseRecord | None = None,
) -> ConvergenceCheck:
    """Phase 2 — single Gemini call classifying the disagreement."""
    r1, r2 = _round_payload(rounds)
    prompt = CONVERGENCE_CLASSIFIER.format(question=question, round_1=r1, round_2=r2)
    raw = await call_gemini(prompt)
    _record_call(case_record, "convergence")
    data = json.loads(_strip_fences(raw))
    return ConvergenceCheck.model_validate(data)


async def verify_claim(
    claim: Claim,
    *,
    case_record: CaseRecord | None = None,
) -> VerificationResult:
    """Phase 3 — verify a single claim. Used in parallel via gather."""
    prompt = BENCH_VERIFIER.format(
        claim_id=claim.id,
        claim_type=claim.type.value,
        statement=claim.statement,
        reasoning=claim.reasoning,
    )
    raw = await call_gemini(prompt)
    _record_call(case_record, "bench")
    data = json.loads(_strip_fences(raw))
    # Defensive override: claim_id must match the input, not the LLM's echo.
    data["claim_id"] = claim.id
    return VerificationResult.model_validate(data)


async def verify_claims_parallel(
    claims: list[Claim],
    *,
    case_record: CaseRecord | None = None,
) -> list[VerificationResult]:
    """Phase 3 — fan out verify_claim concurrently with asyncio.gather.

    O(1) wall time per claim (subject to provider rate limits) instead of
    O(n) sequential. Order of results matches order of input claims.
    """
    if not claims:
        return []
    return await asyncio.gather(
        *(verify_claim(c, case_record=case_record) for c in claims)
    )


async def render_verdict(
    *,
    question: str,
    rounds: list[HearingRound],
    convergence: ConvergenceCheck,
    verifications: list[VerificationResult],
    case_record: CaseRecord | None = None,
) -> str:
    """Phase 4 — render the final verdict prose."""
    hearing_str = json.dumps(
        [r.model_dump(mode="json") for r in rounds], indent=2
    )
    verifications_str = json.dumps(
        [v.model_dump(mode="json") for v in verifications], indent=2
    )
    prompt = VERDICT_RENDER.format(
        question=question,
        disagreement_type=convergence.disagreement_type.value,
        hearing=hearing_str,
        verifications=verifications_str,
    )
    raw = await call_gemini(prompt)
    _record_call(case_record, "verdict")
    return raw.strip()
