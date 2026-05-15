# Quorum Court v0.2.0 — Prompt Tuning + Tuning Notes (Design)

**Status:** Approved (pending user spec review)
**Date:** 2026-05-15
**Author:** Josh (with Claude as brainstorming partner)
**Release:** v0.2.0 (SemVer-honest; accumulates merged feature work plus this phase)

---

## Summary

Resolve both `TODO(josh)` markers in `quorum_court/prompts.py`, record the
rationale for each decision in a new `docs/TUNING.md`, ship as v0.2.0 along
with the mock-mode / CLI / CI / scaffolding work already merged to `main`.

The phase is intentionally narrow: two prompt-file edits, one new doc, one
CHANGELOG bump, two version-string bumps. No new code paths, no test edits,
no public-API change, no new error types, no CLI changes.

## Why v0.2.0 and not v0.1.1

The phase was scoped as "polish v0.1 → ship v0.1.1," but the next release
ships features already merged to `main` (mock mode, `quorum-court` CLI,
GitHub Actions CI, contribution scaffolding, `docs/ARCHITECTURE.md`,
PyPI-ready packaging). Per SemVer those are MINOR-version changes. The
classifier rubric rewrite below is also a behavior change. Calling the
release v0.1.1 would mis-signal "patch / fixes only" to consumers reading
the changelog or pinning a version range. v0.2.0 is the honest label.

## Scope

### In scope

1. **Decision A (no prompt text change):** Remove the `TODO(josh)` comment
   block above `HEARING_ATTACKER` in `quorum_court/prompts.py`. The prompt
   string itself is unchanged byte-for-byte. Rationale moves to
   `docs/TUNING.md`.

2. **Decision B (prompt text change):** In `CONVERGENCE_CLASSIFIER`,
   replace the two-sentence tiebreaker paragraph with a five-line
   in-principle-resolvability rule (exact text below). Remove the
   accompanying `TODO(josh)` comment block.

3. **New file `docs/TUNING.md`:** Running log of prompt and rubric
   decisions, newest-first, with one entry per release. Initial entries
   document Decisions A and B.

4. **`CHANGELOG.md` update:** Rename `[Unreleased]` to `[0.2.0] - 2026-05-15`,
   add a new `Changed` entry for the classifier rewrite, add a new `Removed`
   entry for the TODO markers, update the compare-links section.

5. **Version bumps:** `pyproject.toml` and `quorum_court/__init__.py` from
   `0.1.0` to `0.2.0`.

### Out of scope (deferred to future phases)

- Evaluation harness — its own design phase; explicitly cancelled in this
  brainstorming session.
- CLI UX work (`--version`, `--quiet`, stdin support, progress indicator).
- New error types (e.g. `BenchBudgetExceededError`).
- Differentiated exit codes.
- README updates — the classifier rewrite preserves the original bias as a
  consequence of the new rule, so user-visible behavior should be
  substantively the same. If live verification (Section 4b) reveals
  otherwise, that is a signal to back off the rewrite, not to update README.

## File changes

### `quorum_court/prompts.py`

**Decision A — `HEARING_ATTACKER`.** Delete the 4-line `TODO(josh)` comment
block immediately above the triple-quoted string. The string body is
unchanged.

**Decision B — `CONVERGENCE_CLASSIFIER`.** Delete the 4-line `TODO(josh)`
comment block immediately above the triple-quoted string. Inside the
string, replace the existing tiebreaker paragraph:

```
When in doubt between causal and value, prefer value. Most "causal" disputes
between informed advocates are values dressed up as mechanism.
```

with:

```
When the disagreement could be classified as either causal or value, apply
this test: ask what observation, even in principle, would change either
advocate's mind. If a specific observation could resolve it, classify as
diverge_causal. If no possible observation would resolve it — the advocates
simply prefer different costs or outcomes — classify as diverge_value.
```

The JSON output schema in the prompt is unchanged. The list of four
`disagreement_type` values is unchanged.

### `docs/TUNING.md` (new file)

Newest-first running log. Initial content:

```markdown
# Tuning Notes

Decisions about prompts and classifier rubrics, with the reasoning that led
to them. Newer entries on top. Each entry names the prompt or rubric, the
question that was open, the decision, and why.

---

## v0.2.0 — 2026-05-15

### CONVERGENCE_CLASSIFIER — causal-vs-value boundary

**Question.** The original prompt used a flat heuristic ("when in doubt,
prefer value"). The classifier had no rule to apply — only an instruction to
follow. Open question: replace the heuristic with a principle, or leave it.

**Decision.** Replace the heuristic with an in-principle-resolvability test:
"Ask what observation, even in principle, would change either advocate's
mind. If a specific observation could resolve it, classify as diverge_causal.
If not, classify as diverge_value."

**Why.** The bias toward value classification was correct empirically but
unjustified in the prompt. The replacement preserves the same bias as a
consequence of the rule, not as an assertion — mechanism-language value
preferences typically fail the observation test on their own merits. The
rule echoes Popper's falsifiability criterion applied at the claim layer;
the classifier now has something to reason from, not just a thumb on the
scale.

**Not changed.** Worked examples deliberately omitted. Without an evaluation
harness, an anchoring example is a guess that could overfit the classifier
to its surface features.

### HEARING_ATTACKER — attack framing

**Question.** Should attackers target the load-bearing assumption of the
opposing position (depth) or its weakest individual claim (breadth)?

**Decision.** Keep the current "load-bearing assumption" framing. No prompt
text change.

**Why.** The README states "one strong attacker beats four mild ones" as an
architectural commitment to depth over breadth. The current attacker prompt
is what enforces that commitment. Switching to a "weakest claim" framing
would silently contradict a stated architectural property. The TODO is
removed because the answer is not "to be decided" — it is "decided, and
already in the prompt."
```

### `CHANGELOG.md`

Rename `## [Unreleased]` to `## [0.2.0] - 2026-05-15`. Keep all existing
entries under it. Add the following inside that section.

Under `### Changed` (append to the existing entries):

```markdown
- **CONVERGENCE_CLASSIFIER rubric.** Replaced the flat "prefer value when in
  doubt" tiebreaker with an in-principle-resolvability test: classification
  derives from whether any observation could resolve the disagreement, rather
  than from an asserted bias. The classifier now has a rule to apply, not just
  a thumb to follow. Rationale in `docs/TUNING.md`.
```

Add a new `### Removed` subsection inside `[0.2.0]`, positioned immediately
after `### Changed` (Keep-a-Changelog canonical order: Added, Changed,
Deprecated, Removed, Fixed, Security):

```markdown
### Removed

- Both `TODO(josh)` markers in `quorum_court/prompts.py`. The decisions they
  flagged are now resolved and documented in `docs/TUNING.md`; the
  `HEARING_ATTACKER` framing is kept unchanged, and the `CONVERGENCE_CLASSIFIER`
  tiebreaker is rewritten as described under "Changed".
```

Replace the link-reference block at the bottom with:

```markdown
[Unreleased]: https://github.com/swanson-dev/quorum-court/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/swanson-dev/quorum-court/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/swanson-dev/quorum-court/releases/tag/v0.1.0
```

### `pyproject.toml`

Line 7: `version = "0.1.0"` → `version = "0.2.0"`. No other change.

### `quorum_court/__init__.py`

Line 3: `__version__ = "0.1.0"` → `__version__ = "0.2.0"`. No other change.

## Verification plan

### Mechanical checks (must all pass before tagging)

| # | Check | Command | Pass criterion |
|---|---|---|---|
| 1 | Full test suite | `pytest` | All green. No tests assert prompt text. |
| 2 | Provider-isolation invariant | `pytest tests/test_provider_isolation.py -v` | Green. Load-bearing structural test; run explicitly. |
| 3 | Mock-mode CLI smoke | `quorum-court --mock "any question"` | Exit 0; prints a verdict. Mock mode short-circuits before prompts render, so this is a CLI-plumbing regression check. |
| 4 | Package metadata sanity | `pip install -e .` then `python -c "import quorum_court; print(quorum_court.__version__)"` | Prints `0.2.0`. |
| 5 | CHANGELOG link validity | Manual: open both `compare/` links | Both 200; both show the correct diff range. |

### Behavioral check (one live run, real API spend)

Run the three `examples/` scripts against live providers, eyeball the
results. The scripts are hand-authored probes for each non-converged
disagreement type and serve as ad-hoc behavior anchors for the classifier
rewrite.

```bash
python -m examples.value_disagreement
python -m examples.causal_disagreement
python -m examples.factual_disagreement
```

Acceptance is qualitative: each script's verdict has the expected
`disagreement_type` and the classifier's reasoning field cites the
observation-resolvability test rather than the old "prefer value" wording.

Estimated cost: $0.10–0.30 total. Run once before tagging. Record the three
verdicts (disagreement_type, calls_by_provider, brief verdict_text) in the
release PR description so the live evidence is recoverable.

### Verification deliberately NOT performed

- No new automated eval harness. The next phase, when scoped, will own this.
- No README update. The rewrite is theory-driven and intended to preserve
  user-visible behavior. If behavioral verification surfaces a regression,
  the response is to revisit the rewrite, not to paper over it in docs.

## Risks

| Risk | Mitigation |
|---|---|
| New classifier wording behaves measurably worse on live cases than the old "prefer value" heuristic. | Behavioral check (4b) surfaces this before tagging. Rollback is a one-line revert of the prompt paragraph; the TUNING.md entry already includes the original text for context. |
| Someone reads "v0.2.0 polish release" and expects no behavior change. | CHANGELOG `Changed` entry calls out the classifier rewrite explicitly; TUNING.md captures the reasoning at depth. |
| TUNING.md becomes stale as future releases skip updating it. | Out-of-scope here. A future contribution-guideline change (CONTRIBUTING.md) could require TUNING.md entries alongside prompt edits. |

## Open questions

None. All design choices are locked in this document.

## Implementation order

The order is deliberate: prompt and doc changes first, version bumps last,
so the version string never points at an unfinished state on `main`.

1. Edit `quorum_court/prompts.py` (remove both TODO blocks, rewrite the
   classifier tiebreaker paragraph).
2. Create `docs/TUNING.md` with the v0.2.0 entries.
3. Update `CHANGELOG.md` (rename section, add entries, fix link block).
4. Bump version in `pyproject.toml` and `quorum_court/__init__.py`.
5. Run mechanical verification (Section 4a, checks 1–4).
6. Run behavioral verification (Section 4b) — live API.
7. If behavioral verification passes, commit. If not, revert only the
   `CONVERGENCE_CLASSIFIER` paragraph rewrite from step 1 (the two TODO
   removals stay), then document the rollback in `docs/TUNING.md` by
   appending a "Reverted in v0.2.0" note to the classifier entry.
