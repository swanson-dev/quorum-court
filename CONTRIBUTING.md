# Contributing to Quorum Court

Thanks for your interest in Quorum Court. This is a deliberately small,
opinionated project — the bar for changes is "does it sharpen the core thesis
(adversarial pressure + cross-provider verification + honest disagreement)?"
Contributions that add breadth at the cost of that focus will likely be
declined; see [Non-goals](README.md#non-goals-v1).

## Getting started — no API keys required

You can develop and test the entire pipeline without any provider keys or
cost, thanks to **mock mode**:

```bash
git clone https://github.com/swanson-dev/quorum-court.git
cd quorum-court
python -m pip install -e ".[dev]"

# Run the whole test suite — mocked, fast, free, deterministic.
pytest

# Run the full four-phase pipeline keyless via the CLI.
quorum-court --mock "Should a Series A startup ship fast or invest in tests?"
quorum-court --mock --scenario factual --json "Is Rust outpacing Go?"

# Or run an example keyless.
QC_MOCK_MODE=1 python -m examples.value_disagreement
```

Mock mode (`QC_MOCK_MODE=1`) swaps the three provider calls for canned,
internally consistent scenarios. `QC_MOCK_SCENARIO` picks the debate:
`value` (default), `factual`, or `causal`. It exercises the real orchestrator,
parsing, retry, and call-accounting code — only the network boundary is faked.

To run against live providers, copy `.env.example` to `.env`, fill in all
three keys, and drop the `--mock` flag.

## Development workflow

This project is **test-first**. For any behavior change:

1. Write a failing test that defines the expected behavior.
2. Confirm it fails for the right reason.
3. Write the minimum code to make it pass.
4. Refactor while keeping the suite green.

Doc-only changes (README, this file, `docs/`) don't need tests.

```bash
pytest                  # mocked + mock-mode + CLI tests — what CI runs
pytest -q tests/test_mock_mode.py        # one module
QC_RUN_SMOKE_TESTS=1 pytest -m smoke     # opt-in, real keys + real cost
```

CI (`.github/workflows/ci.yml`) runs `pytest` on Python 3.11 and 3.12 and
executes an example keyless. Smoke tests are never run in CI.

## Invariants — do not break these

These are enforced structurally, not by convention. A PR that violates one
will fail CI:

- **Provider isolation.** The Bench must be a different provider than either
  Advocate. `tests/test_provider_isolation.py` fails if this ever stops being
  true. There is no same-provider fallback.
- **The Bench has no positions.** `VerificationResult` has no `position`
  field and every schema uses `extra="forbid"`. The Bench verifies; it never
  advocates.
- **Honest value disagreement.** When Phase 2 returns `diverge_value`,
  value-typed claims never reach the Bench and `winning_advocate` stays
  `None`. Don't add synthesis.
- **Call budget.** The happy path stays within 6–15 API calls. A
  parse-retry is a real, counted call.

## Good first issues

The two `TODO(josh)` markers in `quorum_court/prompts.py` are open, well-scoped
prompt-tuning problems and a good way in:

1. **Attack framing** in `HEARING_PROPOSER` / `HEARING_ATTACKER` — "find the
   load-bearing assumption" vs. "break the weakest claim".
2. **The `diverge_causal` / `diverge_value` boundary** in
   `CONVERGENCE_CLASSIFIER` — "values disagreements wearing causal clothing"
   are the most common failure mode of LLM debate.

Prompt changes should come with reasoning and, ideally, a smoke-test
observation. If you change a prompt's wording, update the matching anchor
substrings in `quorum_court/mock.py` so mock mode still detects the phase.

## Commits and pull requests

- Use [Conventional Commits](https://www.conventionalcommits.org/):
  `type(scope): short description` (e.g. `feat(cli): add --json flag`).
- Keep commits atomic and the PR focused on one change.
- Update `CHANGELOG.md` under `[Unreleased]` for any user-visible change.
- Fill out the pull-request template checklist.
- Be ready to explain *why* the change sharpens the core thesis.

## Releasing (maintainers)

Publishing to PyPI is a maintainer action and is not automated:

1. Move `[Unreleased]` entries in `CHANGELOG.md` under a new version heading.
2. Bump `version` in `pyproject.toml` and `__version__` in
   `quorum_court/__init__.py`.
3. `python -m build` then `twine upload dist/*`.
4. Tag the release (`vX.Y.Z`) and push the tag.

## Code of Conduct

This project follows the [Contributor Covenant](CODE_OF_CONDUCT.md). By
participating, you agree to uphold it.
