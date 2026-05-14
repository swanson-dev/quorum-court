"""Exception types for Quorum Court.

``QuorumCourtError`` is the base — catch it to handle any Quorum Court
failure. Subclasses carry structured debugging context so a failed case is
diagnosable without re-running it.
"""

from __future__ import annotations


class QuorumCourtError(Exception):
    """Base class for all Quorum Court failures."""


class MissingAPIKeyError(QuorumCourtError):
    """Raised at startup when one or more provider API keys are absent.

    No same-provider fallback by design — a missing key fails the case
    rather than silently downgrading to one provider grading itself.
    """

    def __init__(self, missing_keys: list[str]) -> None:
        self.missing_keys = missing_keys
        joined = ", ".join(missing_keys)
        super().__init__(
            f"Missing required API key(s): {joined}. Quorum Court requires "
            f"all three providers — there is no same-provider fallback."
        )


class MalformedResponseError(QuorumCourtError):
    """Raised when an LLM response cannot be parsed even after one retry.

    Carries the phase and the raw (post-retry) response text so the failure
    is debuggable from the exception alone.
    """

    def __init__(self, *, phase: str, raw_response: str) -> None:
        self.phase = phase
        self.raw_response = raw_response
        preview = raw_response[:200] + ("…" if len(raw_response) > 200 else "")
        super().__init__(
            f"Malformed LLM response in phase '{phase}' after one retry. "
            f"Raw response (truncated): {preview!r}"
        )
