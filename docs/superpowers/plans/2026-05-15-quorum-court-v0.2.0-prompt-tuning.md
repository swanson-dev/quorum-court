# Quorum Court v0.2.0 Prompt Tuning Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship Quorum Court v0.2.0 by resolving both `TODO(josh)` markers in `quorum_court/prompts.py`, recording the rationale in a new `docs/TUNING.md`, and bumping the version honestly (since the release ships accumulated features alongside the tuning work).

**Architecture:** Five file changes across three atomic commits. The runtime-affecting change (prompt rewrite) ships first with mechanical regression checks. Documentation lands second. Live-API behavioral verification runs before the release commit so a regression in classifier behavior can be reverted cheaply. The version bump and CHANGELOG rename are bundled into a single "release cut" commit.

**Tech Stack:** Python 3.11+, pytest, pytest-asyncio, hatchling (build backend), Anthropic / OpenAI / Google GenAI SDKs (live verification only).

**Spec:** [docs/superpowers/specs/2026-05-15-quorum-court-v0.2.0-prompt-tuning-design.md](../specs/2026-05-15-quorum-court-v0.2.0-prompt-tuning-design.md)

---

## File map

| File | Action | Purpose |
|---|---|---|
| `quorum_court/prompts.py` | Modify | Remove both `TODO(josh)` comment blocks (lines 10–13 and 64–67 in the current file). Rewrite `CONVERGENCE_CLASSIFIER` tiebreaker paragraph (lines 85–86). `HEARING_ATTACKER` string body unchanged. |
| `docs/TUNING.md` | Create | Running log of prompt-tuning decisions, newest-first. Initial entries document Decisions A and B for v0.2.0. |
| `CHANGELOG.md` | Modify | Rename `[Unreleased]` → `[0.2.0] - 2026-05-15`. Add Changed and Removed entries. Update compare-link block. |
| `pyproject.toml` | Modify | Line 7: `version = "0.1.0"` → `"0.2.0"`. |
| `quorum_court/__init__.py` | Modify | Line 3: `__version__ = "0.1.0"` → `"0.2.0"`. |

No test files are created or modified. No source files outside `quorum_court/prompts.py` and `quorum_court/__init__.py` are touched.

---

## Task 1: Rewrite prompts.py and verify mechanical regression

**Files:**
- Modify: `quorum_court/prompts.py` (lines 10–13 deleted; lines 64–67 deleted; lines 85–86 rewritten as a 5-line replacement)

- [ ] **Step 1.1: Read the current file to confirm line offsets**

Run: `cat quorum_court/prompts.py | head -20`

Expected: lines 10–13 are the `TODO(josh): hand-tune attack framing` block ending in `but lower-signal.` directly above the `HEARING_PROPOSER = """\` definition.

(If line numbers have drifted since this plan was written, locate the two `TODO(josh):` markers by string match and act on those lines instead.)

- [ ] **Step 1.2: Delete the first TODO(josh) block (above HEARING_PROPOSER)**

Remove these four lines exactly:

```python
# TODO(josh): hand-tune attack framing. Current default is "find the
# load-bearing assumption and pressure-test it" rather than "break the
# weakest claim". The former produces deeper attacks; the latter is faster
# but lower-signal.
```

The `HEARING_PROPOSER = """\` line should now sit immediately after the module docstring's blank-line separator and the `from __future__ import annotations` import (i.e., previous blank line + import + blank line + this definition).

Note: the comment is mis-positioned in the current source — it sits above `HEARING_PROPOSER` but documents `HEARING_ATTACKER`. Deleting it leaves both prompt definitions cleanly separated by blank lines. No prompt string body changes.

- [ ] **Step 1.3: Delete the second TODO(josh) block (above CONVERGENCE_CLASSIFIER)**

Remove these four lines exactly:

```python
# TODO(josh): hand-tune the boundary between diverge_causal and diverge_value.
# Empirically, "values disagreements wearing causal clothing" are the most
# common failure mode of LLM debate. Default rubric below errs toward
# diverge_value when in doubt.
```

`CONVERGENCE_CLASSIFIER = """\` should now follow `HEARING_ATTACKER` separated by a single blank line.

- [ ] **Step 1.4: Rewrite the classifier tiebreaker paragraph**

Inside the `CONVERGENCE_CLASSIFIER` triple-quoted string, find this two-sentence paragraph:

```
When in doubt between causal and value, prefer value. Most "causal" disputes
between informed advocates are values dressed up as mechanism.
```

Replace it exactly with:

```
When the disagreement could be classified as either causal or value, apply
this test: ask what observation, even in principle, would change either
advocate's mind. If a specific observation could resolve it, classify as
diverge_causal. If no possible observation would resolve it — the advocates
simply prefer different costs or outcomes — classify as diverge_value.
```

Everything else inside `CONVERGENCE_CLASSIFIER` (the question/round_1/round_2 placeholders, the four-item disagreement_type list, the JSON output schema) is unchanged.

- [ ] **Step 1.5: Verify no remaining TODO(josh) markers**

Run: `grep -n "TODO(josh)" quorum_court/prompts.py`

Expected: no output, exit code 1. Any match means a TODO block was not fully removed.

- [ ] **Step 1.6: Run the full test suite**

Run: `pytest -v`

Expected: all tests green. No tests reference the prompt text directly (verified during spec design), so the rewrite should not move any test outcome. If any test fails, stop and investigate before continuing — the spec assumes prompt edits are pure.

- [ ] **Step 1.7: Run the mock-mode CLI smoke check**

Run: `quorum-court --mock "Should we adopt microservices?"`

Expected: exit code 0; output contains `Disagreement type :`, `API calls         :`, and a `Verdict:` section. This proves the CLI still wires through end-to-end. Mock mode short-circuits before prompts render, so this is a CLI-plumbing regression test, not a prompt test.

- [ ] **Step 1.8: Commit**

```bash
git add quorum_court/prompts.py
git commit -m "feat(prompts): replace classifier tiebreaker with in-principle-resolvability rule

Replaces the flat 'prefer value when in doubt' heuristic in
CONVERGENCE_CLASSIFIER with a rule the classifier can apply: ask what
observation, even in principle, would change either advocate's mind. If
a specific observation could resolve the dispute, classify as
diverge_causal; if not, classify as diverge_value.

The bias toward value classification is preserved as a consequence of
the rule (mechanism-language value preferences fail the observation
test) rather than as an assertion.

Also removes both TODO(josh) markers in prompts.py. The HEARING_ATTACKER
framing is kept unchanged; rationale for both decisions is documented in
docs/TUNING.md in the next commit.

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

---

## Task 2: Create docs/TUNING.md and commit

**Files:**
- Create: `docs/TUNING.md`

- [ ] **Step 2.1: Create the file with the exact content below**

Write this content verbatim to `docs/TUNING.md`:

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

- [ ] **Step 2.2: Verify the file is readable and well-formed Markdown**

Run: `head -5 docs/TUNING.md && wc -l docs/TUNING.md`

Expected: first line is `# Tuning Notes`. Line count is 36 (the content above is exactly 36 lines including the final newline).

- [ ] **Step 2.3: Commit**

```bash
git add docs/TUNING.md
git commit -m "docs(tuning): add TUNING.md with v0.2.0 prompt decisions

Captures the reasoning for both prompts.py decisions:

- CONVERGENCE_CLASSIFIER: why the in-principle-resolvability test
  replaces the 'prefer value' heuristic (it gives the classifier a rule
  to derive from rather than a bias to follow).
- HEARING_ATTACKER: why the load-bearing-assumption framing stays
  unchanged (it enforces the README's depth-over-breadth commitment).

Newest-first running log; future releases append entries above current
ones. Includes an explicit 'Not changed' note for the classifier
deliberately omitted worked example, so a future contributor doesn't
'fix' the prompt by adding one.

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

---

## Task 3: Live behavioral verification (real API)

**Files:** none modified. This task runs the three `examples/` scripts against live providers and records the results.

**Prerequisites:**
- A `.env` file at the repo root with `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, and `GOOGLE_API_KEY` set.
- Roughly $0.10–0.30 of budget across the three providers.
- Network access.

If any prerequisite is missing, stop and report to the user — do not skip this task and continue to Task 4. The spec accepts only "pass" or "rollback" outcomes here.

- [ ] **Step 3.1: Confirm keys are loaded**

Run: `python -c "import os; from dotenv import load_dotenv; load_dotenv(); print('ANTHROPIC=', bool(os.getenv('ANTHROPIC_API_KEY'))); print('OPENAI=', bool(os.getenv('OPENAI_API_KEY'))); print('GOOGLE=', bool(os.getenv('GOOGLE_API_KEY')))"`

Expected: all three print `True`. Any `False` means stop and ask the user how to proceed.

- [ ] **Step 3.2: Run the value-disagreement example**

Run: `python -m examples.value_disagreement`

Expected output shape:
- `Disagreement type: diverge_value`
- `Winning advocate: None  (expected: None)`
- `Calls: N  by provider: {'anthropic': ..., 'openai': ..., 'google': ...}` with `N` between 6 and 15
- `Unresolved tradeoff` paragraph is non-empty and names a real tradeoff (e.g. shipping speed vs. quality)
- `Verdict text` contains either the phrase "values choice" or "tradeoff"

Acceptance: classifier produced `diverge_value`; the verdict surfaced the tradeoff instead of synthesizing a winner. If any of the above is missing, this is a behavioral regression — go to Step 3.5.

- [ ] **Step 3.3: Run the causal-disagreement example**

Run: `python -m examples.causal_disagreement`

Expected: `Disagreement type` is either `diverge_causal` or `diverge_factual` (the example is hand-authored as a mechanism dispute, but the new rule allows it to land in `factual` if the disagreement is observation-resolvable). `Winning advocate` may be `A`, `B`, or `None` depending on Bench verification.

Acceptance: classifier did NOT return `diverge_value` for this case (that would mean the new rule misclassified a genuine mechanism dispute as values). If it did, go to Step 3.5.

- [ ] **Step 3.4: Run the factual-disagreement example**

Run: `python -m examples.factual_disagreement`

Expected: `Disagreement type: diverge_factual`. `Winning advocate` is `A` or `B` (Bench verification resolved the factual dispute).

Acceptance: classifier returned `diverge_factual`. If not, go to Step 3.5.

- [ ] **Step 3.5: Recording results (success path) OR rollback (failure path)**

**Success path (all three examples pass acceptance):** Append a one-paragraph summary of the three runs to a new file `docs/superpowers/notes/2026-05-15-v0.2.0-live-verification.md` containing, for each example: the question, the `disagreement_type`, the `calls_by_provider` dict, and a one-sentence note on whether the verdict was sensible. Do NOT commit this file in Task 3 — it will be staged and committed together with the CHANGELOG and version bumps in the release-cut commit (Task 6, Step 6.6). Then proceed to Task 4.

Run to create the notes directory and file:

```bash
mkdir -p docs/superpowers/notes
```

Then create `docs/superpowers/notes/2026-05-15-v0.2.0-live-verification.md` with content of this exact shape (fill in the bracketed fields from the actual runs):

```markdown
# v0.2.0 Live Verification Notes

Recorded 2026-05-15 before tagging v0.2.0. Three example scripts run
against live providers to anchor the CONVERGENCE_CLASSIFIER rewrite in
real model behavior.

## value_disagreement
- Question: [paste from examples/value_disagreement.py QUESTION constant]
- disagreement_type: [actual]
- calls_by_provider: [actual dict]
- Notes: [one sentence on whether unresolved_tradeoff was a sensible framing]

## causal_disagreement
- Question: [paste from examples/causal_disagreement.py]
- disagreement_type: [actual]
- calls_by_provider: [actual dict]
- Notes: [one sentence on whether the verdict was sensible]

## factual_disagreement
- Question: [paste from examples/factual_disagreement.py]
- disagreement_type: [actual]
- calls_by_provider: [actual dict]
- Notes: [one sentence on whether the Bench verification produced a winner]
```

**Failure path (any example fails acceptance):** Roll back ONLY the classifier paragraph rewrite from Task 1.4 (the two TODO removals stay; HEARING_ATTACKER stays unchanged). Then:

1. Open `quorum_court/prompts.py` and restore the old tiebreaker paragraph:

```
When in doubt between causal and value, prefer value. Most "causal" disputes
between informed advocates are values dressed up as mechanism.
```

2. Re-run `pytest -v` — expect green.
3. Edit `docs/TUNING.md`: append to the `CONVERGENCE_CLASSIFIER` entry a new subsection:

```markdown
**Reverted in v0.2.0.** Live verification on the three examples scripts
showed [briefly describe failure: e.g., "the new rule misclassified the
causal-disagreement example as diverge_value"]. Restored the original
"prefer value" heuristic pending an evaluation harness that can measure
the tradeoff systematically. The TODO marker is still removed — the
decision now reads "keep original wording until measured."
```

4. Commit the rollback:

```bash
git add quorum_court/prompts.py docs/TUNING.md
git commit -m "revert(prompts): roll back classifier tiebreaker rewrite

Live verification on the three examples scripts revealed
[brief description]. Restoring the original 'prefer value' heuristic
pending an evaluation harness. TUNING.md updated with the reverted note.

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

5. Continue to Task 4 — the release ships without the classifier behavior change but with the TODO removal and the documentation. Update Task 5's CHANGELOG entry accordingly: drop the Changed entry for the classifier rewrite, but keep the Removed entry for the TODO markers.

---

## Task 4: Update CHANGELOG.md

**Files:**
- Modify: `CHANGELOG.md` (lines 8–34 restructured; lines 53–54 link block updated)

- [ ] **Step 4.1: Open CHANGELOG.md and locate the [Unreleased] section**

Run: `grep -n "^## " CHANGELOG.md`

Expected: lines 8 (`## [Unreleased]`) and 35 (`## [0.1.0] - 2026-05-14`).

- [ ] **Step 4.2: Rename the [Unreleased] heading**

Change line 8 from:

```
## [Unreleased]
```

to:

```
## [0.2.0] - 2026-05-15
```

- [ ] **Step 4.3: Append a new entry to the existing `### Changed` block**

The current `### Changed` block (under what is now `[0.2.0]`) contains one bullet. Append this bullet after the existing one — so the block reads:

```markdown
### Changed

- The three example scripts now document a keyless `QC_MOCK_MODE=1`
  invocation and default to their matching mock scenario.
- **CONVERGENCE_CLASSIFIER rubric.** Replaced the flat "prefer value when in
  doubt" tiebreaker with an in-principle-resolvability test: classification
  derives from whether any observation could resolve the disagreement, rather
  than from an asserted bias. The classifier now has a rule to apply, not just
  a thumb to follow. Rationale in `docs/TUNING.md`.
```

(If Task 3 took the rollback path, omit this new bullet entirely — leave the `### Changed` block with only its original bullet.)

- [ ] **Step 4.4: Insert a new `### Removed` subsection**

Add this subsection immediately after the (now-extended) `### Changed` block. Per Keep-a-Changelog canonical ordering (Added, Changed, Deprecated, Removed, Fixed, Security), `Removed` follows `Changed`.

```markdown
### Removed

- Both `TODO(josh)` markers in `quorum_court/prompts.py`. The decisions they
  flagged are now resolved and documented in `docs/TUNING.md`; the
  `HEARING_ATTACKER` framing is kept unchanged, and the `CONVERGENCE_CLASSIFIER`
  tiebreaker is rewritten as described under "Changed".
```

(If Task 3 took the rollback path, change the second sentence to: "the `HEARING_ATTACKER` framing is kept unchanged, and the `CONVERGENCE_CLASSIFIER` rewrite was reverted after live verification — see `docs/TUNING.md`.")

- [ ] **Step 4.5: Update the link references at the bottom of the file**

Replace the current two-line block at lines 53–54:

```markdown
[Unreleased]: https://github.com/swanson-dev/quorum-court/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/swanson-dev/quorum-court/releases/tag/v0.1.0
```

With this three-line block:

```markdown
[Unreleased]: https://github.com/swanson-dev/quorum-court/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/swanson-dev/quorum-court/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/swanson-dev/quorum-court/releases/tag/v0.1.0
```

- [ ] **Step 4.6: Verify the structure**

Run: `grep -n "^## \|^### " CHANGELOG.md`

Expected: `## [0.2.0] - 2026-05-15` followed by its `### Added`, `### Changed`, `### Removed` subsections, then `## [0.1.0] - 2026-05-14` followed by its `### Added`.

Do NOT commit yet. The CHANGELOG change is bundled with the version bumps into one "release cut" commit (Task 6).

---

## Task 5: Bump versions in pyproject.toml and __init__.py

**Files:**
- Modify: `pyproject.toml:7`
- Modify: `quorum_court/__init__.py:3`

- [ ] **Step 5.1: Bump pyproject.toml**

Change line 7 from:

```toml
version = "0.1.0"
```

to:

```toml
version = "0.2.0"
```

- [ ] **Step 5.2: Bump quorum_court/__init__.py**

Change line 3 from:

```python
__version__ = "0.1.0"
```

to:

```python
__version__ = "0.2.0"
```

- [ ] **Step 5.3: Verify both files agree**

Run: `grep -n '^version = "' pyproject.toml && grep -n '^__version__ = "' quorum_court/__init__.py`

Expected: both print `"0.2.0"`. Any disagreement means one file was missed — the most common bug this task is set up to prevent.

Do NOT commit yet. Continue to Task 6.

---

## Task 6: Final mechanical verification and release commit

**Files:** none modified. This task verifies the staged changes from Tasks 4 and 5 and commits them as the release cut.

- [ ] **Step 6.1: Reinstall the package so the bumped version is importable**

Run: `pip install -e . --quiet`

Expected: completes without error.

- [ ] **Step 6.2: Verify the runtime __version__ matches**

Run: `python -c "import quorum_court; print(quorum_court.__version__)"`

Expected output: `0.2.0`. Any other value means Step 5.2 didn't land or the editable install picked up a stale copy — re-run Step 6.1.

- [ ] **Step 6.3: Run the full test suite one more time**

Run: `pytest -v`

Expected: all green. Catches any incidental breakage from the CHANGELOG / version changes (unlikely, but the release commit deserves a clean test run).

- [ ] **Step 6.4: Run the provider-isolation invariant explicitly**

Run: `pytest tests/test_provider_isolation.py -v`

Expected: green. This is the load-bearing structural test; running it explicitly before tagging is the same discipline the rest of the project uses.

- [ ] **Step 6.5: Check that no stray TODO markers remain**

Run: `grep -rn "TODO(josh)" quorum_court/`

Expected: no output, exit code 1.

- [ ] **Step 6.6: Stage the release files**

Run:

```bash
git add CHANGELOG.md pyproject.toml quorum_court/__init__.py docs/superpowers/notes/2026-05-15-v0.2.0-live-verification.md
```

(If Task 3 took the rollback path, omit `docs/superpowers/notes/...` from the `git add` — Task 3 produced no notes file in that case. Also note Task 3's rollback already created its own commit; that commit is in history and does not need re-staging.)

- [ ] **Step 6.7: Commit the release cut**

```bash
git commit -m "chore(release): v0.2.0

Cuts v0.2.0. Ships:

- Mock mode, quorum-court CLI, GitHub Actions CI, contribution
  scaffolding, docs/ARCHITECTURE.md, PyPI-ready packaging metadata
  (all merged earlier; previously sitting in [Unreleased]).
- CONVERGENCE_CLASSIFIER tiebreaker rewrite (in-principle-resolvability
  rule replacing 'prefer value' heuristic).
- Both TODO(josh) markers removed; rationale in docs/TUNING.md.

SemVer-honest MINOR bump: mock mode and the CLI are features; the
classifier rewrite is a behavior change. v0.1.1 would mis-signal
'patch / fixes only' to consumers.

Live behavioral verification against the three examples scripts
recorded in docs/superpowers/notes/2026-05-15-v0.2.0-live-verification.md.

Co-Authored-By: Claude Opus 4.7 <noreply@anthropic.com>"
```

(If Task 3 rolled back, replace the third bullet with: "CONVERGENCE_CLASSIFIER rewrite was reverted after live verification — see docs/TUNING.md. Both TODO(josh) markers still removed." Drop the "Live behavioral verification ... recorded" paragraph, since the rollback already created its own commit.)

- [ ] **Step 6.8: Confirm the final state**

Run: `git log --oneline -5`

Expected: top three commits (newest first) are:
1. `chore(release): v0.2.0`
2. `docs(tuning): add TUNING.md with v0.2.0 prompt decisions`
3. `feat(prompts): replace classifier tiebreaker with in-principle-resolvability rule`

(Or, on the rollback path, the `feat(prompts):` commit is followed by a `revert(prompts):` commit before `docs(tuning):` and the release.)

---

## Out of scope (deferred)

These appear in conversations adjacent to this work; do NOT include them in v0.2.0:

- Evaluation harness — cancelled in brainstorming, owns its own future spec.
- CLI changes (`--version`, `--quiet`, stdin support, progress indicator).
- New typed errors (e.g. `BenchBudgetExceededError`).
- Differentiated CLI exit codes.
- README updates — the rewrite is intended to preserve user-visible behavior; if Task 3 surfaces a regression, the response is rollback, not README spin.

## Rollback summary (cheat sheet)

If something has already been committed and you need to back out:

| Want to undo | Command |
|---|---|
| The release commit only (keep prompt + doc changes) | `git revert HEAD` |
| The classifier rewrite only (keep TUNING.md + release) | Edit `quorum_court/prompts.py` to restore the old paragraph, commit with `revert(prompts):` |
| Everything back to pre-v0.2.0 | `git reset --hard <SHA of commit before Task 1's commit>` (only if no one else has pulled the branch — destructive) |
