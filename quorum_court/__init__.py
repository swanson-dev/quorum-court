"""Quorum Court — adversarial debate with cross-provider verification."""

__version__ = "0.2.0"

from quorum_court.case_types import (
    AdvocateTurn,
    CallRecord,
    CaseRecord,
    Claim,
    ClaimType,
    ConvergenceCheck,
    DisagreementType,
    HearingRound,
    VerificationResult,
    Verdict,
)
from quorum_court.court import run_case
from quorum_court.errors import (
    MalformedResponseError,
    MissingAPIKeyError,
    QuorumCourtError,
)

__all__ = [
    "AdvocateTurn",
    "CallRecord",
    "CaseRecord",
    "Claim",
    "ClaimType",
    "ConvergenceCheck",
    "DisagreementType",
    "HearingRound",
    "MalformedResponseError",
    "MissingAPIKeyError",
    "QuorumCourtError",
    "VerificationResult",
    "Verdict",
    "__version__",
    "run_case",
]
