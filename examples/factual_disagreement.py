"""Example case where the disagreement is empirical and resolvable.

The Bench should verify which claims are correct and the Verdict should
state which advocate prevailed on which claims.

Run with real providers (needs all three API keys):
    python -m examples.factual_disagreement

Run keyless with the built-in mock scenario (no keys, no cost):
    QC_MOCK_MODE=1 python -m examples.factual_disagreement
"""

from __future__ import annotations

import asyncio
import os

# Pick the matching mock scenario unless the caller chose one explicitly. This
# only takes effect when QC_MOCK_MODE is set; a real run ignores it.
os.environ.setdefault("QC_MOCK_SCENARIO", "factual")

from dotenv import load_dotenv  # noqa: E402

# Must run before importing quorum_court — models.py reads QC_*_MODEL env
# vars at import time, so .env-pinned model overrides need to be loaded first.
load_dotenv()

from quorum_court import run_case  # noqa: E402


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
