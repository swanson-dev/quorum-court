"""Phases 2, 3, 4 — Convergence, Bench verification, Verdict. All Gemini.

The Bench has no persona and never generates new positions. The Pydantic
schema enforces this structurally; the prompt reinforces it; the test suite
asserts both layers.

Phases 2 and 3 parse JSON, so they go through ``call_and_parse`` and inherit
the retry-once-then-fail policy. Phase 4 (the Verdict) returns prose — there
is nothing to parse, so it records its call directly.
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
from quorum_court.parsing import call_and_parse, strip_fences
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


def _record_call(case_record: CaseRecord | None, phase: str) -> None:
    """Record a non-parsing Bench call (Phase 4). Parsing phases use
    ``call_and_parse``, which records internally."""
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

    def _parse(raw: str) -> ConvergenceCheck:
        return ConvergenceCheck.model_validate(json.loads(strip_fences(raw)))

    return await call_and_parse(
        call_fn=call_gemini,
        prompt=prompt,
        parser=_parse,
        phase="convergence",
        provider=BENCH_PROVIDER,
        model=DEFAULT_BENCH_MODEL,
        case_record=case_record,
    )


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

    def _parse(raw: str) -> VerificationResult:
        data = json.loads(strip_fences(raw))
        # Defensive override: claim_id must match the input, not the LLM's
        # echo. Skip the override on non-dict payloads — model_validate will
        # raise a ValidationError, which call_and_parse knows how to retry.
        if isinstance(data, dict):
            data["claim_id"] = claim.id
        return VerificationResult.model_validate(data)

    return await call_and_parse(
        call_fn=call_gemini,
        prompt=prompt,
        parser=_parse,
        phase="bench",
        provider=BENCH_PROVIDER,
        model=DEFAULT_BENCH_MODEL,
        case_record=case_record,
    )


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
    """Phase 4 — render the final verdict prose.

    Returns free text, not JSON — there is nothing to parse and therefore
    nothing to retry. The call is recorded directly.
    """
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
