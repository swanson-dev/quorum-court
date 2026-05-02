"""Pydantic models — the contract between phases.

Every model uses ``extra="forbid"`` deliberately: unknown fields are rejected
at parse time. This is what structurally prevents the Bench from smuggling
new positions into a verification result, no matter what the prompt says.
"""

from __future__ import annotations

from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class ClaimType(str, Enum):
    FACTUAL = "factual"
    CAUSAL = "causal"
    VALUE = "value"


class Claim(BaseModel):
    """A single verifiable atom of an argument."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., description="Unique within a case, e.g. 'A1' or 'B3'.")
    statement: str
    reasoning: str
    type: ClaimType


AdvocateId = Literal["A", "B"]
AdvocateRole = Literal["proposer", "attacker"]


class AdvocateTurn(BaseModel):
    """One advocate's contribution within a Hearing round."""

    model_config = ConfigDict(extra="forbid")

    advocate: AdvocateId
    role: AdvocateRole
    position: str
    claims: list[Claim]


class HearingRound(BaseModel):
    """Round 1: A proposes, B attacks. Round 2: roles swap."""

    model_config = ConfigDict(extra="forbid")

    round_number: Literal[1, 2]
    proposer_turn: AdvocateTurn
    attacker_turn: AdvocateTurn


class DisagreementType(str, Enum):
    CONVERGED = "converged"
    DIVERGE_FACTUAL = "diverge_factual"
    DIVERGE_CAUSAL = "diverge_causal"
    DIVERGE_VALUE = "diverge_value"


class ConvergenceCheck(BaseModel):
    """Phase 2 output — what kind of disagreement (or its absence)."""

    model_config = ConfigDict(extra="forbid")

    disagreement_type: DisagreementType
    disputed_claim_ids: list[str] = Field(default_factory=list)
    reasoning: str


VerifierVerdict = Literal["supported", "refuted", "unverifiable"]


class VerificationResult(BaseModel):
    """Phase 3 output — the Bench's stress-test of one claim.

    No ``position`` field. The schema itself enforces the rule that the Bench
    does not generate new positions.
    """

    model_config = ConfigDict(extra="forbid")

    claim_id: str
    verdict: VerifierVerdict
    reasoning: str
    sources_needed: bool


Provider = Literal["anthropic", "openai", "google"]
Phase = Literal["hearing", "convergence", "bench", "verdict"]


class CallRecord(BaseModel):
    """Single API call accounting record."""

    model_config = ConfigDict(extra="forbid")

    provider: Provider
    phase: Phase
    model: str


class CaseRecord(BaseModel):
    """Full transcript of a case run — what happened in every phase."""

    model_config = ConfigDict(extra="forbid")

    question: str
    rounds: list[HearingRound]
    convergence: ConvergenceCheck
    verifications: list[VerificationResult] = Field(default_factory=list)
    verdict_text: str
    calls: list[CallRecord]


class Verdict(BaseModel):
    """Final output of ``run_case``.

    ``unresolved_tradeoff`` is the explicit-honesty field: when value
    disagreement remains, this carries the surfaced tradeoff and
    ``winning_advocate`` stays ``None``.
    """

    model_config = ConfigDict(extra="forbid")

    disagreement_type: DisagreementType
    resolved_claims: list[VerificationResult]
    unresolved_tradeoff: Optional[str] = None
    winning_advocate: Optional[AdvocateId] = None
    transcript: CaseRecord
    call_count: int
    calls_by_provider: dict[str, int]
