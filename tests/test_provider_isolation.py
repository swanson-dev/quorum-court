"""Test #7 — provider isolation.

This is the architectural guarantee of the whole system. The Bench must be a
different provider than either Advocate. If this ever fails, the design has
silently regressed to "council" territory.
"""

from __future__ import annotations

from quorum_court.models import (
    ADVOCATE_A_PROVIDER,
    ADVOCATE_B_PROVIDER,
    BENCH_PROVIDER,
)


def test_bench_provider_differs_from_both_advocates() -> None:
    assert BENCH_PROVIDER != ADVOCATE_A_PROVIDER
    assert BENCH_PROVIDER != ADVOCATE_B_PROVIDER


def test_all_three_providers_distinct() -> None:
    providers = {ADVOCATE_A_PROVIDER, ADVOCATE_B_PROVIDER, BENCH_PROVIDER}
    assert len(providers) == 3, (
        f"All three roles must use distinct providers; got {providers}"
    )
