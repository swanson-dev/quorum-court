"""Test fixtures.

Auto-set dummy provider keys so ``validate_api_keys()`` succeeds during unit
tests without exposing real credentials. SDK calls themselves are always
mocked at the function boundary.
"""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _set_dummy_api_keys(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Smoke tests make real API calls — they need real keys from the
    # environment, so dummy values must NOT be injected for them.
    if request.node.get_closest_marker("smoke") is not None:
        return
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-anthropic-key")
    monkeypatch.setenv("OPENAI_API_KEY", "test-openai-key")
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
