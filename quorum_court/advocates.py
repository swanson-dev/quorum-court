"""Phase 1 — the Hearing.

Round 1: Claude proposes, Codex attacks.
Round 2: Codex proposes, Claude attacks.

Roles are forced by the orchestrator, not trusted from the LLM response —
prompts ask for them explicitly, but defensive overrides keep the system
coherent if a model ignores the schema instruction.
"""

from __future__ import annotations

import json
from typing import Any

from quorum_court.case_types import (
    AdvocateTurn,
    CallRecord,
    CaseRecord,
    HearingRound,
)
from quorum_court.models import (
    ADVOCATE_A_PROVIDER,
    ADVOCATE_B_PROVIDER,
    DEFAULT_ADVOCATE_A_MODEL,
    DEFAULT_ADVOCATE_B_MODEL,
    call_claude,
    call_codex,
)
from quorum_court.prompts import HEARING_ATTACKER, HEARING_PROPOSER

__all__ = [
    "call_claude",
    "call_codex",
    "parse_advocate_response",
    "run_hearing",
]


def _strip_fences(text: str) -> str:
    """Strip leading/trailing markdown fences if a model ignores instructions."""
    text = text.strip()
    if text.startswith("```"):
        first_nl = text.find("\n")
        if first_nl >= 0:
            text = text[first_nl + 1 :]
        if text.endswith("```"):
            text = text[:-3]
    return text.strip()


def parse_advocate_response(raw: dict[str, Any] | str) -> AdvocateTurn:
    """Parse a structured advocate response into an AdvocateTurn.

    Accepts either a dict (already-deserialized) or a JSON string
    (possibly wrapped in markdown fences). ``extra="forbid"`` on
    AdvocateTurn / Claim makes unknown fields a parse-time error.
    """
    if isinstance(raw, str):
        data = json.loads(_strip_fences(raw))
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
    raw_a1 = await call_claude(
        HEARING_PROPOSER.format(question=question, advocate_id="A")
    )
    case_record.calls.append(
        CallRecord(
            provider=ADVOCATE_A_PROVIDER,
            phase="hearing",
            model=DEFAULT_ADVOCATE_A_MODEL,
        )
    )
    a1 = parse_advocate_response(raw_a1).model_copy(
        update={"advocate": "A", "role": "proposer"}
    )

    raw_b1 = await call_codex(
        HEARING_ATTACKER.format(
            question=question,
            advocate_id="B",
            opposing_position=a1.position,
            opposing_claims=_claims_payload(a1),
        )
    )
    case_record.calls.append(
        CallRecord(
            provider=ADVOCATE_B_PROVIDER,
            phase="hearing",
            model=DEFAULT_ADVOCATE_B_MODEL,
        )
    )
    b1 = parse_advocate_response(raw_b1).model_copy(
        update={"advocate": "B", "role": "attacker"}
    )

    round_1 = HearingRound(round_number=1, proposer_turn=a1, attacker_turn=b1)

    # Round 2: Codex proposes, Claude attacks. Independent of round 1.
    raw_b2 = await call_codex(
        HEARING_PROPOSER.format(question=question, advocate_id="B")
    )
    case_record.calls.append(
        CallRecord(
            provider=ADVOCATE_B_PROVIDER,
            phase="hearing",
            model=DEFAULT_ADVOCATE_B_MODEL,
        )
    )
    b2 = parse_advocate_response(raw_b2).model_copy(
        update={"advocate": "B", "role": "proposer"}
    )

    raw_a2 = await call_claude(
        HEARING_ATTACKER.format(
            question=question,
            advocate_id="A",
            opposing_position=b2.position,
            opposing_claims=_claims_payload(b2),
        )
    )
    case_record.calls.append(
        CallRecord(
            provider=ADVOCATE_A_PROVIDER,
            phase="hearing",
            model=DEFAULT_ADVOCATE_A_MODEL,
        )
    )
    a2 = parse_advocate_response(raw_a2).model_copy(
        update={"advocate": "A", "role": "attacker"}
    )

    round_2 = HearingRound(round_number=2, proposer_turn=b2, attacker_turn=a2)

    return [round_1, round_2]
