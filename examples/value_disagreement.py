"""Example case where the disagreement is a values choice.

The Bench should NOT pick a winner. The Verdict should surface the tradeoff
explicitly so the user can make the call. ``unresolved_tradeoff`` will be
populated; ``winning_advocate`` will stay None.

Run: python -m examples.value_disagreement
"""

from __future__ import annotations

import asyncio

from dotenv import load_dotenv

# Must run before importing quorum_court — models.py reads QC_*_MODEL env
# vars at import time, so .env-pinned model overrides need to be loaded first.
load_dotenv()

from quorum_court import run_case  # noqa: E402


QUESTION = (
    "For a 15-engineer startup at Series A, should the founding team prioritize "
    "shipping features fast or investing in code quality and tests?"
)


async def main() -> None:
    verdict = await run_case(QUESTION)
    print(f"Question: {QUESTION}\n")
    print(f"Disagreement type: {verdict.disagreement_type.value}")
    print(f"Winning advocate: {verdict.winning_advocate}  (expected: None)")
    print(f"Calls: {verdict.call_count}  by provider: {verdict.calls_by_provider}\n")
    print("Unresolved tradeoff (the honest part):\n")
    print(verdict.unresolved_tradeoff)
    print("\nVerdict text:\n")
    print(verdict.transcript.verdict_text)


if __name__ == "__main__":
    asyncio.run(main())
