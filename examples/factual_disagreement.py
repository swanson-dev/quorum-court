"""Example case where the disagreement is empirical and resolvable.

The Bench should verify which claims are correct and the Verdict should
state which advocate prevailed on which claims.

Run: python -m examples.factual_disagreement
"""

from __future__ import annotations

import asyncio

from quorum_court import run_case


QUESTION = (
    "Is Rust adoption in production backend services growing faster than Go "
    "adoption among Fortune 500 companies in 2025?"
)


async def main() -> None:
    verdict = await run_case(QUESTION)
    print(f"Question: {QUESTION}\n")
    print(f"Disagreement type: {verdict.disagreement_type.value}")
    print(f"Winning advocate: {verdict.winning_advocate}")
    print(f"Calls: {verdict.call_count}  by provider: {verdict.calls_by_provider}\n")
    print("Verdict:\n")
    print(verdict.transcript.verdict_text)


if __name__ == "__main__":
    asyncio.run(main())
