"""Phase 1 — the Hearing.

Round 1: Claude proposes, Codex attacks.
Round 2: Codex proposes, Claude attacks.

Roles are forced by the orchestrator, not trusted from the LLM response —
prompts ask for them explicitly, but defensive overrides keep the system
coherent if a model ignores the schema instruction.

Every LLM call goes through ``call_and_parse``: a malformed response is
retried once with a reprimand, then surfaces as ``MalformedResponseError``.
"""

from __future__ import annotations

import json
from typing import Any

from quorum_court.case_types import AdvocateTurn, CaseRecord, HearingRound
from quorum_court.models import (
    ADVOCATE_A_PROVIDER,
    ADVOCATE_B_PROVIDER,
    DEFAULT_ADVOCATE_A_MODEL,
    DEFAULT_ADVOCATE_B_MODEL,
    call_claude,
    call_codex,
)
from quorum_court.parsing import call_and_parse, strip_fences
from quorum_court.prompts import HEARING_ATTACKER, HEARING_PROPOSER

__all__ = [
    "call_claude",
    "call_codex",
    "parse_advocate_response",
    "run_hearing",
]


def parse_advocate_response(raw: dict[str, Any] | str) -> AdvocateTurn:
    """Parse a structured advocate response into an AdvocateTurn.

    Accepts either a dict (already-deserialized) or a JSON string
    (possibly wrapped in markdown fences). ``extra="forbid"`` on
    AdvocateTurn / Claim makes unknown fields a parse-time error. Raises
    ``json.JSONDecodeError`` or pydantic ``ValidationError`` on bad input —
    both of which ``call_and_parse`` knows how to retry.
    """
    if isinstance(raw, str):
        data = json.loads(strip_fences(raw))
    else:
        data = raw
    return AdvocateTurn.model_validate(data)


def _claims_payload(turn: AdvocateTurn) -> str:
    return json.dumps(
        [c.model_dump(mode="json") for c in turn.claims], indent=2
    )


async def run_hearing(
    question: str, *, case_record: CaseRecord
) -> list[HearingRound]:
    """Run both rounds and append CallRecords to ``case_record.calls``."""

    # Round 1: Claude proposes, Codex attacks.
    a1 = (
        await call_and_parse(
            call_fn=call_claude,
            prompt=HEARING_PROPOSER.format(question=question, advocate_id="A"),
            parser=parse_advocate_response,
            phase="hearing",
            provider=ADVOCATE_A_PROVIDER,
            model=DEFAULT_ADVOCATE_A_MODEL,
            case_record=case_record,
        )
    ).model_copy(update={"advocate": "A", "role": "proposer"})

    b1 = (
        await call_and_parse(
            call_fn=call_codex,
            prompt=HEARING_ATTACKER.format(
                question=question,
                advocate_id="B",
                opposing_position=a1.position,
                opposing_claims=_claims_payload(a1),
            ),
            parser=parse_advocate_response,
            phase="hearing",
            provider=ADVOCATE_B_PROVIDER,
            model=DEFAULT_ADVOCATE_B_MODEL,
            case_record=case_record,
        )
    ).model_copy(update={"advocate": "B", "role": "attacker"})

    round_1 = HearingRound(round_number=1, proposer_turn=a1, attacker_turn=b1)

    # Round 2: Codex proposes, Claude attacks. Independent of round 1.
    b2 = (
        await call_and_parse(
            call_fn=call_codex,
            prompt=HEARING_PROPOSER.format(question=question, advocate_id="B"),
            parser=parse_advocate_response,
            phase="hearing",
            provider=ADVOCATE_B_PROVIDER,
            model=DEFAULT_ADVOCATE_B_MODEL,
            case_record=case_record,
        )
    ).model_copy(update={"advocate": "B", "role": "proposer"})

    a2 = (
        await call_and_parse(
            call_fn=call_claude,
            prompt=HEARING_ATTACKER.format(
                question=question,
                advocate_id="A",
                opposing_position=b2.position,
                opposing_claims=_claims_payload(b2),
            ),
            parser=parse_advocate_response,
            phase="hearing",
            provider=ADVOCATE_A_PROVIDER,
            model=DEFAULT_ADVOCATE_A_MODEL,
            case_record=case_record,
        )
    ).model_copy(update={"advocate": "A", "role": "attacker"})

    round_2 = HearingRound(round_number=2, proposer_turn=b2, attacker_turn=a2)

    return [round_1, round_2]
