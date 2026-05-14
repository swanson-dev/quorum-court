"""Resilient call-and-parse helper.

This is NOT a provider abstraction. ``call_and_parse`` takes a call function
as a parameter — it is orthogonal to *which* provider made the call. The
"three native call functions, no base class" rule in models.py is untouched.

The retry policy is deliberately narrow: one retry, only on *parse* failure,
with an explicit reprimand appended. Transient network/rate-limit failures
are a separate concern and propagate unchanged.
"""

from __future__ import annotations

import json
from typing import Awaitable, Callable, TypeVar

from pydantic import ValidationError

from quorum_court.case_types import CallRecord, CaseRecord, Phase, Provider
from quorum_court.errors import MalformedResponseError

T = TypeVar("T")

# Parse failures the retry is meant to recover from. Network/rate-limit
# errors are intentionally NOT here — they propagate unchanged.
_PARSE_ERRORS: tuple[type[Exception], ...] = (json.JSONDecodeError, ValidationError)

RETRY_REPRIMAND: str = (
    "\n\n---\nYour previous response could not be parsed. Return ONLY valid "
    "JSON matching the requested schema. No prose, no markdown fences, no "
    "commentary — just the JSON object."
)


def strip_fences(text: str) -> str:
    """Strip leading/trailing markdown fences if a model ignores instructions."""
    text = text.strip()
    if text.startswith("```"):
        first_nl = text.find("\n")
        if first_nl >= 0:
            text = text[first_nl + 1 :]
        if text.endswith("```"):
            text = text[:-3]
    return text.strip()


async def call_and_parse(
    *,
    call_fn: Callable[[str], Awaitable[str]],
    prompt: str,
    parser: Callable[[str], T],
    phase: Phase,
    provider: Provider,
    model: str,
    case_record: CaseRecord | None = None,
) -> T:
    """Call an LLM, parse the response, retry once on parse failure.

    Every actual API call (including the retry) is recorded as a CallRecord
    on ``case_record`` — a retry costs real budget and the accounting must
    reflect that. After one failed retry, raises ``MalformedResponseError``.

    Only parse failures (``json.JSONDecodeError`` / pydantic
    ``ValidationError``) trigger the retry. Errors raised by ``call_fn``
    itself — network, rate limit, auth — propagate unchanged.
    """

    def _record() -> None:
        if case_record is not None:
            case_record.calls.append(
                CallRecord(provider=provider, phase=phase, model=model)
            )

    raw = await call_fn(prompt)
    _record()
    try:
        return parser(raw)
    except _PARSE_ERRORS:
        # One retry, with an explicit reprimand appended to the prompt.
        raw_retry = await call_fn(prompt + RETRY_REPRIMAND)
        _record()
        try:
            return parser(raw_retry)
        except _PARSE_ERRORS as second_error:
            raise MalformedResponseError(
                phase=phase, raw_response=raw_retry
            ) from second_error
