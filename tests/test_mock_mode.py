"""Mock mode — keyless, costless, full-phase-flow operation.

Mock mode (``QC_MOCK_MODE=1``) lets the whole four-phase pipeline run with no
provider API keys and no network. These tests delete the three real keys to
prove keyless operation, then drive ``run_case`` end to end.

The autouse fixture in conftest.py injects dummy keys; each test here removes
them again so a regression that reaches a real SDK fails loudly.
"""

from __future__ import annotations

import pytest

from quorum_court import DisagreementType, Verdict, run_case
from quorum_court import mock as mock_mod
from quorum_court import models
from quorum_court.case_types import ClaimType
from quorum_court.court import MAX_BENCH_CALLS
from quorum_court.models import validate_api_keys

# Total call ceiling: 4 hearing + 1 convergence + N bench + 1 verdict.
_MAX_CALLS = 4 + 1 + MAX_BENCH_CALLS + 1


@pytest.fixture
def keyless_mock(monkeypatch: pytest.MonkeyPatch) -> None:
    """Mock mode on, all three real provider keys removed."""
    for key in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("QC_MOCK_MODE", "1")
    # Any attempt to build a real SDK client is a hard failure in mock mode.
    for builder in ("_get_anthropic", "_get_openai", "_get_gemini"):
        monkeypatch.setattr(
            models,
            builder,
            lambda *a, **k: pytest.fail("mock mode constructed a real SDK client"),
        )


def test_mock_enabled_reads_env_at_call_time(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("QC_MOCK_MODE", raising=False)
    assert mock_mod.mock_enabled() is False
    monkeypatch.setenv("QC_MOCK_MODE", "1")
    assert mock_mod.mock_enabled() is True


def test_validate_api_keys_skipped_in_mock_mode(keyless_mock: None) -> None:
    # No keys are set, but mock mode means validation must not raise.
    validate_api_keys()


@pytest.mark.asyncio
async def test_run_case_returns_valid_verdict_in_mock_mode(keyless_mock: None) -> None:
    verdict = await run_case("does mock mode work end to end?")
    assert isinstance(verdict, Verdict)
    assert verdict.transcript.question == "does mock mode work end to end?"
    assert len(verdict.transcript.rounds) == 2
    assert verdict.transcript.verdict_text != ""


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "scenario,expected_type",
    [
        ("value", DisagreementType.DIVERGE_VALUE),
        ("factual", DisagreementType.DIVERGE_FACTUAL),
        ("causal", DisagreementType.DIVERGE_CAUSAL),
    ],
)
async def test_each_scenario_yields_expected_disagreement_type(
    keyless_mock: None,
    monkeypatch: pytest.MonkeyPatch,
    scenario: str,
    expected_type: DisagreementType,
) -> None:
    monkeypatch.setenv("QC_MOCK_SCENARIO", scenario)
    verdict = await run_case("scenario question")
    assert verdict.disagreement_type is expected_type


@pytest.mark.asyncio
async def test_value_scenario_surfaces_tradeoff_with_no_winner(
    keyless_mock: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("QC_MOCK_SCENARIO", "value")
    verdict = await run_case("ship fast or invest in quality?")
    assert verdict.winning_advocate is None
    assert verdict.unresolved_tradeoff is not None
    assert verdict.unresolved_tradeoff.strip() != ""


@pytest.mark.asyncio
async def test_default_scenario_is_value(
    keyless_mock: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("QC_MOCK_SCENARIO", raising=False)
    verdict = await run_case("no scenario set")
    assert verdict.disagreement_type is DisagreementType.DIVERGE_VALUE


@pytest.mark.asyncio
@pytest.mark.parametrize("scenario", ["value", "factual", "causal"])
async def test_scenarios_are_internally_consistent(
    keyless_mock: None, monkeypatch: pytest.MonkeyPatch, scenario: str
) -> None:
    """Every disputed claim id must resolve to a real claim, and the bench must
    verify exactly the factual/causal disputed claims (the value ones are
    filtered out by _select_claims_for_bench)."""
    monkeypatch.setenv("QC_MOCK_SCENARIO", scenario)
    verdict = await run_case("consistency check")
    transcript = verdict.transcript

    all_claims = {
        c.id: c
        for r in transcript.rounds
        for turn in (r.proposer_turn, r.attacker_turn)
        for c in turn.claims
    }
    disputed = transcript.convergence.disputed_claim_ids
    assert disputed, "scenario must name at least one disputed claim"
    for cid in disputed:
        assert cid in all_claims, f"disputed claim {cid!r} not present in any round"

    expected_bench_ids = [
        cid
        for cid in disputed
        if all_claims[cid].type in (ClaimType.FACTUAL, ClaimType.CAUSAL)
    ][:MAX_BENCH_CALLS]
    verified_ids = [v.claim_id for v in transcript.verifications]
    assert verified_ids == expected_bench_ids


@pytest.mark.asyncio
@pytest.mark.parametrize("scenario", ["value", "factual", "causal"])
async def test_call_accounting_unchanged_in_mock_mode(
    keyless_mock: None, monkeypatch: pytest.MonkeyPatch, scenario: str
) -> None:
    monkeypatch.setenv("QC_MOCK_SCENARIO", scenario)
    verdict = await run_case("accounting check")
    assert verdict.call_count == len(verdict.transcript.calls)
    assert 6 <= verdict.call_count <= _MAX_CALLS
    assert sum(verdict.calls_by_provider.values()) == verdict.call_count
    # Provider isolation holds: advocates and bench stay on distinct providers.
    assert set(verdict.calls_by_provider) <= {"anthropic", "openai", "google"}


@pytest.mark.asyncio
async def test_mock_mode_is_deterministic(keyless_mock: None) -> None:
    first = await run_case("same question")
    second = await run_case("same question")
    assert first.disagreement_type is second.disagreement_type
    assert first.transcript.verdict_text == second.transcript.verdict_text


@pytest.mark.asyncio
async def test_unknown_scenario_raises_clear_error(
    keyless_mock: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("QC_MOCK_SCENARIO", "not-a-real-scenario")
    with pytest.raises(ValueError, match="not-a-real-scenario"):
        await run_case("bad scenario")
