"""Command-line entry point — ``quorum-court "question"``.

Registered as the ``quorum-court`` console script (see pyproject.toml). The
``--mock`` flag is the keyless front door: it runs the full four-phase
pipeline with canned scenarios and no API keys.

    quorum-court --mock "Should a Series A startup ship fast or invest in tests?"
    quorum-court --mock --scenario factual --json "Is Rust outpacing Go?"
    quorum-court "Should we adopt microservices?"   # real run, needs 3 keys
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import sys

from dotenv import load_dotenv

from quorum_court.court import run_case
from quorum_court.errors import QuorumCourtError
from quorum_court.mock import SCENARIO_NAMES

__all__ = ["build_parser", "main"]


def build_parser() -> argparse.ArgumentParser:
    """Construct the argument parser. Separated out so tests can exercise it."""
    parser = argparse.ArgumentParser(
        prog="quorum-court",
        description=(
            "Adversarial debate with cross-provider verification. Use --mock to "
            "run the full pipeline with no API keys and no cost."
        ),
    )
    parser.add_argument("question", help="the question to put to the court")
    parser.add_argument(
        "--mock",
        action="store_true",
        help="run with canned scenarios — no API keys, no network, no cost",
    )
    parser.add_argument(
        "--scenario",
        choices=SCENARIO_NAMES,
        help="which canned debate to run in --mock mode (default: value)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="print the full Verdict as JSON instead of a human summary",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="enable INFO logging (per-case call accounting)",
    )
    return parser


def _print_summary(verdict: object) -> None:
    """Human-readable summary of a Verdict. Typed loosely to avoid an import cycle."""
    v = verdict  # local alias; attributes are on quorum_court.case_types.Verdict
    print(f"Disagreement type : {v.disagreement_type.value}")  # type: ignore[attr-defined]
    if v.winning_advocate is not None:  # type: ignore[attr-defined]
        print(f"Winning advocate  : {v.winning_advocate}")  # type: ignore[attr-defined]
    if v.unresolved_tradeoff is not None:  # type: ignore[attr-defined]
        print(f"Unresolved tradeoff:\n  {v.unresolved_tradeoff}")  # type: ignore[attr-defined]
    print(
        f"API calls         : {v.call_count}  "  # type: ignore[attr-defined]
        f"({v.calls_by_provider})"  # type: ignore[attr-defined]
    )
    print(f"\nVerdict:\n{v.transcript.verdict_text}")  # type: ignore[attr-defined]


def main(argv: list[str] | None = None) -> int:
    """Parse arguments, run a case, print the result. Returns a process exit code."""
    args = build_parser().parse_args(argv)

    if args.verbose:
        logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    # --mock / --scenario are surfaced to the rest of the system via env vars,
    # which is the same channel a user would use directly.
    if args.mock:
        os.environ["QC_MOCK_MODE"] = "1"
    if args.scenario:
        os.environ["QC_MOCK_SCENARIO"] = args.scenario

    load_dotenv()

    try:
        verdict = asyncio.run(run_case(args.question))
    except QuorumCourtError as exc:
        print(f"quorum-court: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(verdict.model_dump_json(indent=2))
    else:
        _print_summary(verdict)
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
