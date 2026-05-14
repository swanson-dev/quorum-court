"""Main orchestrator — ``run_case(question) -> Verdict``.

Owns the CaseRecord, drives the four phases, applies the bench-call cap to
keep total calls ≤ 15.
"""

from __future__ import annotations

import logging
from collections import Counter

from quorum_court.advocates import run_hearing
from quorum_court.bench import (
    classify_convergence,
    render_verdict,
    verify_claims_parallel,
)
from quorum_court.case_types import (
    AdvocateId,
    CaseRecord,
    Claim,
    ClaimType,
    ConvergenceCheck,
    DisagreementType,
    HearingRound,
    Verdict,
    VerificationResult,
)
from quorum_court.models import validate_api_keys

logger = logging.getLogger(__name__)

# 4 hearing + 1 convergence + N bench + 1 verdict ≤ 15 ⇒ N ≤ 9.
# This is the *happy-path* ceiling: a parse-failure retry (see parsing.py)
# is a real extra call and can push a given case above 15.
MAX_BENCH_CALLS: int = 9


def _empty_case_record(question: str) -> CaseRecord:
    """Seed a CaseRecord with placeholders that get overwritten as phases complete."""
    placeholder_convergence = ConvergenceCheck(
        disagreement_type=DisagreementType.CONVERGED,
        disputed_claim_ids=[],
        reasoning="(pre-phase-2 placeholder)",
    )
    return CaseRecord(
        question=question,
        rounds=[],
        convergence=placeholder_convergence,
        verifications=[],
        verdict_text="",
        calls=[],
    )


def _index_claims(rounds: list[HearingRound]) -> dict[str, Claim]:
    """Flat id → Claim map across all rounds. Last write wins on duplicate ids."""
    out: dict[str, Claim] = {}
    for r in rounds:
        for c in r.proposer_turn.claims:
            out[c.id] = c
        for c in r.attacker_turn.claims:
            out[c.id] = c
    return out


def _select_claims_for_bench(
    convergence: ConvergenceCheck, rounds: list[HearingRound]
) -> list[Claim]:
    """Filter disputed claims to factual+causal only, then apply the budget cap.

    Value claims are excluded because the spec says Phase 3 verifies "each
    disputed factual or causal claim" — values aren't fact-checkable. This
    is also what makes value-disagreement honesty cheap: no Bench calls
    burned on unresolvable disputes.
    """
    by_id = _index_claims(rounds)
    candidates: list[Claim] = []
    for cid in convergence.disputed_claim_ids:
        claim = by_id.get(cid)
        if claim is None:
            continue
        if claim.type == ClaimType.VALUE:
            continue
        candidates.append(claim)
    return candidates[:MAX_BENCH_CALLS]


def _score_advocates(
    verifications: list[VerificationResult],
) -> AdvocateId | None:
    """Pick a winner only if the verified-claim ledger leans clearly to one side.

    Each ``supported`` claim is +1 for that advocate; ``refuted`` is -1.
    Tie or no signal → None. Claim ids are conventionally prefixed with the
    advocate letter ("A1", "B3"), which is how we attribute claims here.
    """
    a_score = 0
    b_score = 0
    for v in verifications:
        delta = (
            1 if v.verdict == "supported"
            else -1 if v.verdict == "refuted"
            else 0
        )
        if v.claim_id.startswith("A"):
            a_score += delta
        elif v.claim_id.startswith("B"):
            b_score += delta
    if a_score > b_score:
        return "A"
    if b_score > a_score:
        return "B"
    return None


async def run_case(question: str) -> Verdict:
    """Run a full Quorum Court case and return the Verdict.

    Total API call budget is bounded to ≤ 15 by ``MAX_BENCH_CALLS``.
    """
    validate_api_keys()
    case_record = _empty_case_record(question)

    # Phase 1 — Hearing (4 calls).
    rounds = await run_hearing(question, case_record=case_record)
    case_record.rounds = rounds

    # Phase 2 — Convergence (1 call).
    convergence = await classify_convergence(
        question=question, rounds=rounds, case_record=case_record
    )
    case_record.convergence = convergence

    # Phase 3 — Bench (0 to MAX_BENCH_CALLS, parallel).
    verifications: list[VerificationResult] = []
    if convergence.disagreement_type != DisagreementType.CONVERGED:
        bench_claims = _select_claims_for_bench(convergence, rounds)
        verifications = await verify_claims_parallel(
            bench_claims, case_record=case_record
        )
        case_record.verifications = verifications

    # Phase 4 — Verdict (1 call).
    verdict_text = await render_verdict(
        question=question,
        rounds=rounds,
        convergence=convergence,
        verifications=verifications,
        case_record=case_record,
    )
    case_record.verdict_text = verdict_text

    # Build the Verdict. Honest-disagreement encoding lives in these two fields.
    unresolved_tradeoff: str | None = None
    winning_advocate: AdvocateId | None = None
    if convergence.disagreement_type == DisagreementType.DIVERGE_VALUE:
        unresolved_tradeoff = verdict_text
    elif convergence.disagreement_type in (
        DisagreementType.DIVERGE_FACTUAL,
        DisagreementType.DIVERGE_CAUSAL,
    ):
        winning_advocate = _score_advocates(verifications)

    provider_counts = dict(Counter(c.provider for c in case_record.calls))

    verdict = Verdict(
        disagreement_type=convergence.disagreement_type,
        resolved_claims=verifications,
        unresolved_tradeoff=unresolved_tradeoff,
        winning_advocate=winning_advocate,
        transcript=case_record,
        call_count=len(case_record.calls),
        calls_by_provider=provider_counts,
    )

    # Spec requirement: log call count + per-provider breakdown every case.
    breakdown = ", ".join(
        f"{provider}={count}" for provider, count in sorted(provider_counts.items())
    )
    logger.info(
        "Case complete (%s): %d API call(s) — %s",
        verdict.disagreement_type.value,
        verdict.call_count,
        breakdown,
    )

    return verdict
