"""Example case where the disagreement is about mechanism / cause-and-effect.

The Bench should verify the load-bearing causal claims and the Verdict
should state which causal model the verified evidence supports.

Run: python -m examples.causal_disagreement
"""

from __future__ import annotations

import asyncio

from dotenv import load_dotenv

# Must run before importing quorum_court — models.py reads QC_*_MODEL env
# vars at import time, so .env-pinned model overrides need to be loaded first.
load_dotenv()

from quorum_court import run_case  # noqa: E402


QUESTION = (
    "Does adopting trunk-based development cause measurable improvements in "
    "deployment frequency, or does the correlation come from teams that were "
    "already high-performing for other reasons?"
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
