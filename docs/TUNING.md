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

**Live verification deferred.** v0.2.0 ships the rubric rewrite without
running the example scripts against live providers. The decision is
theory-driven (no observed behavioral regression, no observed improvement).
The next-phase evaluation harness will measure this rewrite against a
labeled dataset; until then, treat the rule as a plausible upgrade rather
than a measured one. If you encounter unexpected `diverge_value`
classifications on cases that should be `diverge_causal` (or vice versa),
that is real evidence and worth filing an issue against this entry.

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
