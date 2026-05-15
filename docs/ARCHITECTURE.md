# Architecture

A contributor-facing tour of how Quorum Court is put together. For the
*why* — the design thesis — see the [README](../README.md). For the visual
version, open `docs/diagrams/index.html`.

## The four phases

`run_case(question)` in `quorum_court/court.py` is the orchestrator. It owns a
single `CaseRecord` and drives four phases in order:

| Phase | Module | Provider(s) | Calls | Output |
|-------|--------|-------------|-------|--------|
| 1 — Hearing | `advocates.py` | Anthropic + OpenAI | 4 | `2× HearingRound` |
| 2 — Convergence | `bench.py` | Google | 1 | `ConvergenceCheck` |
| 3 — Bench | `bench.py` | Google | 0–9 | `list[VerificationResult]` |
| 4 — Verdict | `bench.py` | Google | 1 | verdict prose |

**Phase 1 — Hearing.** Two rounds. Round 1: Claude proposes, Codex attacks.
Round 2: Codex proposes, Claude attacks. Roles are forced by the orchestrator
via `model_copy` *after* parsing — the prompt asks for them, but the system
stays coherent even if a model ignores the schema instruction.

**Phase 2 — Convergence.** A single Gemini call classifies the disagreement
into one of four `DisagreementType` values: `converged`, `diverge_factual`,
`diverge_causal`, `diverge_value`. If `converged`, Phase 3 is skipped.

**Phase 3 — Bench.** `_select_claims_for_bench` (`court.py`) filters the
disputed claims to **factual and causal only** — value claims are never
verified — then caps the list at `MAX_BENCH_CALLS` (9). `verify_claims_parallel`
fans the survivors out with `asyncio.gather`, so wall time is one call, not N.

**Phase 4 — Verdict.** A final Gemini call renders prose. For factual/causal
disputes, `_score_advocates` tallies verified claims (`supported` = +1,
`refuted` = −1, attributed by the `A`/`B` claim-id prefix) and names a winner.
For `diverge_value`, `winning_advocate` stays `None` and the verdict text
becomes `unresolved_tradeoff`.

## The call-budget math

```
4 (hearing) + 1 (convergence) + N (bench, N ≤ 9) + 1 (verdict)  ≤  15
```

`MAX_BENCH_CALLS = 9` is what keeps the ceiling at 15 on the happy path. A
parse-retry (see below) is a real, counted call and can push an individual
case above 15 — that is intentional and accounted for, not a bug.

## Choke points

Two functions are the seams every contributor should know:

- **`parsing.py::call_and_parse`** — every *JSON-returning* call goes through
  it. It records a `CallRecord`, parses, and on a parse failure
  (`JSONDecodeError` / pydantic `ValidationError`) retries **exactly once**
  with a reprimand appended. The retry is recorded too. After a second
  failure it raises `MalformedResponseError`. Transient SDK errors (network,
  rate limit) are *not* caught here — they propagate unchanged. Note Phase 4
  (verdict) returns prose, not JSON, so it calls `call_gemini` directly and
  records its own call.

- **`models.py::call_claude` / `call_codex` / `call_gemini`** — the three
  native provider functions. They share no base class and no `Provider`
  protocol *by design*: the SDKs disagree on async, reasoning params, and
  response shape, and a false abstraction would hide the bugs you need to
  see. This is the layer **100% of LLM traffic** passes through — which is
  exactly why mock mode plugs in here.

## Mock mode

`quorum_court/mock.py` makes the whole pipeline runnable with no API keys and
no network. When `QC_MOCK_MODE` is truthy:

- `validate_api_keys()` returns immediately — no keys required.
- Each `call_*` function in `models.py` returns from a one-line guard that
  delegates to `mock_claude` / `mock_codex` / `mock_gemini`.

The mock functions are pure and synchronous, and mirror the "three native
idioms" rule — one function per provider's role, no unification. Each detects
which phase it is serving by matching **stable anchor substrings** lifted from
`prompts.py` (and, for the Bench verifier, the `claim_id` interpolated into
the prompt).

`QC_MOCK_SCENARIO` selects one of three canned debates — `value` (default),
`factual`, `causal`. Each scenario is **internally consistent end to end**:
every claim id named in the convergence step exists in a hearing turn, and
every disputed factual/causal claim has a matching verification. Because the
mock returns through the normal `call_and_parse` / `_record_call` path, call
accounting (`call_count`, `calls_by_provider`, the budget ceiling, the
per-case log) behaves exactly as in a real run.

> If you reword a prompt in `prompts.py`, update the matching anchor
> substring in `mock.py` (`_PROPOSER_ANCHOR`, `_CONVERGENCE_ANCHOR`, etc.) or
> mock mode will fail to classify the phase.

## Structural invariants

These are enforced by schemas and tests, not by convention — see
[CONTRIBUTING.md](../CONTRIBUTING.md#invariants--do-not-break-these):

- **Provider isolation.** The Bench is always a different provider than either
  Advocate (`tests/test_provider_isolation.py`). No same-provider fallback.
- **The Bench has no positions.** `VerificationResult` has no `position`
  field; every model in `case_types.py` uses `extra="forbid"`, so a model
  cannot smuggle one in.
- **Honest value disagreement.** `diverge_value` keeps value claims out of the
  Bench and leaves `winning_advocate` as `None`. There is no synthesis path.

## Source map

```
quorum_court/
├── __init__.py      Public re-exports + __version__
├── case_types.py    Pydantic contracts between phases (extra="forbid")
├── court.py         run_case() orchestrator, bench-call cap, scoring
├── advocates.py     Phase 1 — Hearing
├── bench.py         Phases 2, 3, 4 — Convergence, Bench, Verdict
├── models.py        Three native provider call functions + mock guards
├── mock.py          Keyless mock mode: scenarios + phase detection
├── parsing.py       call_and_parse: retry-once-then-fail wrapper
├── prompts.py       All four phase prompts. Hand-tuned; see docs/TUNING.md.
├── errors.py        QuorumCourtError + typed subclasses
└── cli.py           quorum-court console-script entry point
```
