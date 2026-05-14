# Quorum Court

> A quorum, not a council.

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
cp .env.example .env   # fill in three keys
pytest                  # 23 mocked tests, ~3 seconds — no API calls, no cost
python -m examples.value_disagreement
```

The default `pytest` run mocks every SDK call: fast, free, deterministic.
To verify the pinned model strings and SDK call shapes against live
providers, run the opt-in smoke tests (real keys + real cost):

```bash
QC_RUN_SMOKE_TESTS=1 pytest tests/test_smoke_real_api.py -v
```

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
│   ├── __init__.py          # Public re-exports (incl. error types)
│   ├── case_types.py        # Pydantic contracts; extra="forbid" everywhere
│   ├── court.py             # run_case() orchestrator + 9-call bench cap
│   ├── advocates.py         # Phase 1: Hearing
│   ├── bench.py             # Phases 2, 3, 4
│   ├── models.py            # Three native call functions, no abstraction
│   ├── parsing.py           # call_and_parse: retry-once-then-fail wrapper
│   ├── errors.py            # QuorumCourtError + typed subclasses
│   └── prompts.py           # All prompts; two TODO(josh) markers for tuning
├── tests/                   # 23 mocked tests + 3 opt-in real-API smoke tests
└── examples/                # One per non-converged disagreement type
```

## Non-goals (v1)

- No personas, no roles, no N×M matrix.
- No peer review or ranking among advocates.
- No local-model support.
- No web UI, streaming, or MCP integration.
- No same-provider Bench fallback. If Gemini is down, the case fails loudly.

## License

[MIT](LICENSE) © 2026 Swanson Creative Studios.
