"""CLI entry point — ``quorum-court "question"``.

The CLI is the keyless front door: ``quorum-court --mock "..."`` runs the full
pipeline with no API keys. These tests cover argument parsing, the mock path
end to end, JSON output, and error handling.
"""

from __future__ import annotations

import json

import pytest

from quorum_court import cli
from quorum_court.errors import MissingAPIKeyError


@pytest.fixture(autouse=True)
def _isolate_mock_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let the CLI mutate QC_MOCK_* freely; restore the environment afterward."""
    monkeypatch.delenv("QC_MOCK_MODE", raising=False)
    monkeypatch.delenv("QC_MOCK_SCENARIO", raising=False)


def test_parser_requires_a_question() -> None:
    parser = cli.build_parser()
    with pytest.raises(SystemExit):
        parser.parse_args([])


def test_parser_reads_all_flags() -> None:
    parser = cli.build_parser()
    args = parser.parse_args(
        ["--mock", "--scenario", "causal", "--json", "--verbose", "why?"]
    )
    assert args.question == "why?"
    assert args.mock is True
    assert args.scenario == "causal"
    assert args.json is True
    assert args.verbose is True


def test_parser_rejects_unknown_scenario() -> None:
    parser = cli.build_parser()
    with pytest.raises(SystemExit):
        parser.parse_args(["--scenario", "bogus", "q?"])


def test_main_runs_end_to_end_in_mock_mode(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = cli.main(["--mock", "--scenario", "factual", "Is Rust outpacing Go?"])
    assert exit_code == 0
    out = capsys.readouterr().out
    assert "diverge_factual" in out


def test_main_json_output_is_parseable(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = cli.main(["--mock", "--scenario", "value", "--json", "ship or polish?"])
    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["disagreement_type"] == "diverge_value"
    assert payload["winning_advocate"] is None
    assert "transcript" in payload


def test_main_reports_quorum_court_errors(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    async def _boom(_question: str) -> None:
        raise MissingAPIKeyError(["ANTHROPIC_API_KEY"])

    monkeypatch.setattr(cli, "run_case", _boom)
    exit_code = cli.main(["does this fail cleanly?"])
    assert exit_code == 1
    assert "ANTHROPIC_API_KEY" in capsys.readouterr().err
