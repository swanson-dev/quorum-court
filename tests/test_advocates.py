"""Test #1 — claim parsing distinguishes types correctly."""

from __future__ import annotations

import json

from quorum_court.advocates import parse_advocate_response
from quorum_court.case_types import AdvocateTurn, ClaimType


_RAW_RESPONSE = {
    "advocate": "A",
    "role": "proposer",
    "position": (
        "Microservices add operational complexity that exceeds gains "
        "for sub-50-engineer teams."
    ),
    "claims": [
        {
            "id": "A1",
            "statement": "Median microservice migration takes 18 months.",
            "reasoning": "Reported in industry surveys (DORA, Stack Overflow).",
            "type": "factual",
        },
        {
            "id": "A2",
            "statement": "Inter-service network calls multiply cascading-failure surface area.",
            "reasoning": "Distributed-systems primer; failure modes compound.",
            "type": "causal",
        },
        {
            "id": "A3",
            "statement": "Operational simplicity matters more than scaling headroom for small teams.",
            "reasoning": "Resource-constrained teams cannot afford operational tax.",
            "type": "value",
        },
    ],
}


def test_claim_parsing_distinguishes_types_dict_input() -> None:
    turn = parse_advocate_response(_RAW_RESPONSE)
    assert isinstance(turn, AdvocateTurn)
    assert turn.advocate == "A"
    assert turn.role == "proposer"
    assert len(turn.claims) == 3
    assert turn.claims[0].type == ClaimType.FACTUAL
    assert turn.claims[1].type == ClaimType.CAUSAL
    assert turn.claims[2].type == ClaimType.VALUE
    assert turn.claims[0].id == "A1"


def test_claim_parsing_accepts_json_string_input() -> None:
    turn = parse_advocate_response(json.dumps(_RAW_RESPONSE))
    assert isinstance(turn, AdvocateTurn)
    assert {c.type for c in turn.claims} == {
        ClaimType.FACTUAL,
        ClaimType.CAUSAL,
        ClaimType.VALUE,
    }
