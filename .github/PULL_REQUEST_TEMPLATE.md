# Pull request

## What and why

<!-- What does this change, and why? Link any related issue. -->

## How does this sharpen the core thesis?

<!-- Adversarial pressure / cross-provider verification / honest disagreement.
     If it's a pure bug fix or docs change, say so. -->

## Checklist

- [ ] Tests added or updated, and `pytest` passes locally (test-first for
      behavior changes — see [CONTRIBUTING.md](../CONTRIBUTING.md))
- [ ] `CHANGELOG.md` updated under `[Unreleased]` (for user-visible changes)
- [ ] No structural invariant broken: provider isolation, Bench-has-no-position,
      honest value disagreement, call budget
- [ ] If a prompt in `prompts.py` changed, the matching anchor substrings in
      `mock.py` were updated too
- [ ] Commits follow [Conventional Commits](https://www.conventionalcommits.org/)
