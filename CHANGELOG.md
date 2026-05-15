# Changelog

All notable changes to Quorum Court are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.2.0] - 2026-05-15

### Added

- **Mock mode** (`QC_MOCK_MODE=1`) — runs the full four-phase pipeline with no
  provider API keys and no network calls. `QC_MOCK_SCENARIO` selects one of
  three canned, internally consistent debates: `value`, `factual`, `causal`.
  Implemented in `quorum_court/mock.py`; `validate_api_keys()` and the three
  `call_*` functions in `models.py` short-circuit when mock mode is on.
- **`quorum-court` CLI** — `quorum-court "question"`, with `--mock`,
  `--scenario`, `--json`, and `--verbose` flags. Registered as a console
  script via `[project.scripts]`.
- **GitHub Actions CI** — runs the test suite on Python 3.11 and 3.12 and
  executes an example keyless to prove mock mode needs no API keys.
- Contribution scaffolding: `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, issue
  and pull-request templates.
- `docs/ARCHITECTURE.md` — contributor-facing tour of the four phases, the
  provider-isolation invariant, the call-budget math, and where mock mode
  plugs in.
- `__version__` on the `quorum_court` package; PyPI-ready packaging metadata
  (`classifiers`, `keywords`, `[project.urls]`).

### Changed

- The three example scripts now document a keyless `QC_MOCK_MODE=1`
  invocation and default to their matching mock scenario.
- **CONVERGENCE_CLASSIFIER rubric.** Replaced the flat "prefer value when in
  doubt" tiebreaker with an in-principle-resolvability test: classification
  derives from whether any observation could resolve the disagreement, rather
  than from an asserted bias. The rewrite is theory-driven — live behavioral
  verification was deferred to a future evaluation-harness phase. See
  `docs/TUNING.md` for the reasoning and the explicit "Live verification
  deferred" note.

### Removed

- Both `TODO(josh)` markers in `quorum_court/prompts.py`. The decisions they
  flagged are now resolved and documented in `docs/TUNING.md`; the
  `HEARING_ATTACKER` framing is kept unchanged, and the `CONVERGENCE_CLASSIFIER`
  tiebreaker is rewritten as described under "Changed".
- Stale `TODO(josh)` references in `README.md` and `CONTRIBUTING.md` that
  advertised the markers as open good-first-issues. Replaced with pointers
  to `docs/TUNING.md`.

## [0.1.0] - 2026-05-14

### Added

- Initial v1 implementation: four-phase adversarial debate
  (Hearing → Convergence → Bench → Verdict) with cross-provider verification.
- Disagreement taxonomy: `converged`, `diverge_factual`, `diverge_causal`,
  `diverge_value`. Value disagreements are surfaced honestly rather than
  synthesized.
- Provider isolation as a structural invariant (Anthropic / OpenAI / Google),
  enforced by `tests/test_provider_isolation.py`.
- Production-readiness hardening: `MIT` `LICENSE`, typed error hierarchy
  (`QuorumCourtError`, `MissingAPIKeyError`, `MalformedResponseError`),
  retry-once-then-fail parsing, per-case call-accounting logs, and opt-in
  real-API smoke tests.
- HTML diagrams for the architecture, deliberation flow, and disagreement
  taxonomy.

[Unreleased]: https://github.com/swanson-dev/quorum-court/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/swanson-dev/quorum-court/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/swanson-dev/quorum-court/releases/tag/v0.1.0
