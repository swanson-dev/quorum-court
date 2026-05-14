# Quorum Court

> A quorum, not a council.

[![CI](https://github.com/swanson-dev/quorum-court/actions/workflows/ci.yml/badge.svg)](https://github.com/swanson-dev/quorum-court/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

A minimal Python implementation of an adversarial debate LLM system with a
verification layer. Counter-design to N×M multi-model councils — fewer
models, more verification, honest disagreement reporting.

**Core thesis:** most multi-agent LLM setups add deliberation rounds for
their own sake. Quorum Court spends tokens on adversarial pressure and
claim verification, and is honest about what kind of disagreement remains.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│  Phase 1 — The Hearing                              4 calls         │
│                                                                     │
│   Round 1:  Claude (A) proposes  ──►  Codex (B) attacks             │
│   Round 2:  Codex  (B) proposes  ──►  Claude (A) attacks            │
│                                                                     │
│   Output: 2× HearingRound{proposer_turn, attacker_turn}             │
│           Each turn carries typed claims (factual|causal|value)     │
└─────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│  Phase 2 — Convergence Check                        1 call (Gemini) │
│                                                                     │
│   Output ∈ {converged, diverge_factual, diverge_causal,             │
│             diverge_value}                                          │
│                                                                     │
│   converged ──────► skip Phase 3                                    │
│   anything else ──► Phase 3                                         │
└─────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│  Phase 3 — The Bench (parallel)                  ≤ 9 calls (Gemini) │
│                                                                     │
│   For each disputed factual or causal claim:                        │
│     verify → {supported | refuted | unverifiable}                   │
│                                                                     │
│   Value claims are NOT sent here (no fact resolves a values clash). │
│   asyncio.gather — wall time is one call, not N.                    │
└─────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│  Phase 4 — Verdict                                  1 call (Gemini) │
│                                                                     │
│   Factual / causal disputes resolved by evidence  → name a winner.  │
│   Value disputes                                   → surface the    │
│                                                       tradeoff.     │
│                                                       Don't fake-   │
│                                                       synthesize.   │
└─────────────────────────────────────────────────────────────────────┘

Total budget: 6 (converged) … 15 (max) on the happy path. Asserted in tests.
A malformed-response retry (see "Error handling") is a real extra call and
can push an individual case above 15.
```

### Provider isolation

| Role         | Model                | Provider   |
|--------------|----------------------|------------|
| Advocate A   | `claude-opus-4-7`    | Anthropic  |
| Advocate B   | `gpt-5`              | OpenAI     |
| Bench        | `gemini-2.5-pro`     | Google     |

The Bench **must** be a different provider than either Advocate. No advocate
grades their own arguments. This is a structural property — enforced by
`tests/test_provider_isolation.py`, not by convention.

Override defaults via `QC_ADVOCATE_A_MODEL` / `QC_ADVOCATE_B_MODEL` /
`QC_BENCH_MODEL` env vars.

---

## Quick start

```bash
python -m pip install -e ".[dev]"
```

### Try it with zero API keys

Mock mode runs the full four-phase pipeline against canned, internally
consistent scenarios — no provider keys, no network, no cost:

```bash
quorum-court --mock "Should a Series A startup ship fast or invest in tests?"
quorum-court --mock --scenario factual --json "Is Rust outpacing Go?"

# Or via an example script:
QC_MOCK_MODE=1 python -m examples.value_disagreement
```

`QC_MOCK_SCENARIO` picks the debate: `value` (default), `factual`, or
`causal`. Mock mode exercises the real orchestrator, parsing, retry, and
call-accounting code — only the network boundary is faked. See
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md#mock-mode) for how it plugs in.

### Run against live providers

```bash
cp .env.example .env   # fill in three keys
quorum-court "Should we adopt microservices?"
python -m examples.value_disagreement
```

### Tests

```bash
pytest                  # mocked + mock-mode + CLI tests — fast, free, deterministic
QC_RUN_SMOKE_TESTS=1 pytest -m smoke   # opt-in: verifies live SDK call shapes (real keys + cost)
```

## CLI

```
quorum-court [--mock] [--scenario {value,factual,causal}] [--json] [-v] "question"
```

| Flag | Effect |
|------|--------|
| `--mock` | Run keyless against canned scenarios (sets `QC_MOCK_MODE`) |
| `--scenario` | Which canned debate to run in mock mode |
| `--json` | Print the full `Verdict` as JSON instead of a human summary |
| `-v`, `--verbose` | Enable INFO logging (per-case call accounting) |

## Entry point

```python
from quorum_court import run_case

verdict = await run_case("Should we adopt microservices?")

print(verdict.disagreement_type)        # "diverge_value" (likely)
print(verdict.winning_advocate)         # None — values disagreement
print(verdict.unresolved_tradeoff)      # The surfaced tradeoff
print(verdict.call_count)               # ≤ 15
print(verdict.calls_by_provider)        # {"anthropic": 2, "openai": 2, "google": 4}
print(verdict.transcript.verdict_text)  # Full prose
```

### Example run output

```
Question: Should we adopt microservices?

Disagreement type: diverge_value
Winning advocate: None
Calls: 6  by provider: {'anthropic': 2, 'openai': 2, 'google': 2}

Verdict:
Advocate A prioritizes operational simplicity and minimizing the cognitive
overhead small teams pay for distributed-systems failure modes. Advocate B
prioritizes the optionality and independent-deploy velocity that service
boundaries unlock at scale. The verified factual claims (median migration
duration, network-call cost, on-call burden) do not resolve the question
because both advocates accept them — they disagree about which costs to
prefer paying. This is a values choice the user must make, conditional on
team size, product velocity, and organizational tolerance for ops complexity.
```

---

## Error handling

Quorum Court fails loudly, never silently. All errors subclass
`QuorumCourtError`.

**Missing keys.** `run_case` calls `validate_api_keys()` first. Any missing
provider key raises `MissingAPIKeyError` naming the offender — before a
single API call is made. There is no same-provider fallback.

**Malformed LLM responses.** When an Advocate or the Bench returns
unparseable output (prose instead of JSON, a broken schema), the call is
retried **exactly once** with an explicit reprimand appended to the prompt.
If the retry also fails, `MalformedResponseError` is raised carrying the
phase and the raw response text. The retry is a real API call and is
counted in `call_count` / `calls_by_provider` — the budget accounting stays
honest. Transient errors from the SDK itself (network, rate limit) are *not*
retried here; they propagate unchanged.

```python
from quorum_court import run_case, QuorumCourtError

try:
    verdict = await run_case(question)
except QuorumCourtError as e:
    # MissingAPIKeyError or MalformedResponseError — both carry context.
    ...
```

---

## Why Quorum Court, not a Council

**Cross-provider Bench.** The biggest bias risk in any LLM-judge setup is
self-grading. A council of N Claude variants debating, with Claude as judge,
does not eliminate that bias — it averages over it. Quorum Court routes
verification to a third provider so no advocate is grading its own
arguments. Tested as a structural invariant: if the Bench ever becomes the
same provider as an Advocate, `test_provider_isolation.py` fails.

**Fewer models.** Two advocates, one verifier. Three providers, no matrix.
N×M councils trade compute for the appearance of rigor — more rounds, more
voices, more averaging. Quorum Court trades the same budget for adversarial
pressure (one strong attacker beats four mild ones) and verification depth
(parallel claim checks instead of additional speculation).

**Verification-first.** The Bench has no opinions. Its only job is to
stress-test claims. The output schema (`VerificationResult`) literally has
no `position` field, and `extra="forbid"` rejects any attempt to smuggle
one in. This is the architectural commitment that turns the Bench into a
fact-checker rather than a third advocate.

**Honest value disagreement.** When advocates disagree about what to
prioritize, Quorum Court refuses to synthesize. `unresolved_tradeoff` is
populated, `winning_advocate` stays `None`, and the verdict surfaces the
tradeoff explicitly. Faking consensus on a values clash is the failure mode
councils fall into most often. Here the system is structurally incapable of
it: when Phase 2 returns `diverge_value`, value-typed claims never reach
the Bench, and Phase 4 is told to surface the tradeoff verbatim.

---

## Project layout

```
quorum-court/
├── quorum_court/
│   ├── __init__.py          # Public re-exports (incl. error types) + __version__
│   ├── case_types.py        # Pydantic contracts; extra="forbid" everywhere
│   ├── court.py             # run_case() orchestrator + 9-call bench cap
│   ├── advocates.py         # Phase 1: Hearing
│   ├── bench.py             # Phases 2, 3, 4
│   ├── models.py            # Three native call functions, no abstraction
│   ├── mock.py              # Keyless mock mode: scenarios + phase detection
│   ├── parsing.py           # call_and_parse: retry-once-then-fail wrapper
│   ├── errors.py            # QuorumCourtError + typed subclasses
│   ├── prompts.py           # All prompts; two TODO(josh) markers for tuning
│   └── cli.py               # quorum-court console-script entry point
├── tests/                   # mocked + mock-mode + CLI tests; 3 opt-in smoke tests
├── examples/                # One per non-converged disagreement type
└── docs/ARCHITECTURE.md     # Contributor-facing architecture tour
```

## Non-goals (v1)

- No personas, no roles, no N×M matrix.
- No peer review or ranking among advocates.
- No local-model support.
- No web UI, streaming, or MCP integration.
- No same-provider Bench fallback. If Gemini is down, the case fails loudly.

## Contributing

Contributions are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md). You can
develop and test the entire pipeline keyless via mock mode, so no API keys or
cost are needed to get started. The two `TODO(josh)` markers in `prompts.py`
are well-scoped good first issues. Changes are tracked in
[CHANGELOG.md](CHANGELOG.md).

## License

[MIT](LICENSE) © 2026 Swanson Creative Studios.
