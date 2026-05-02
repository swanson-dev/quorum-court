"""All prompts, one per phase. Drafted but flagged for hand-tuning.

The adversarial pressure of the entire system lives in HEARING_PROPOSER /
HEARING_ATTACKER and the boundary between diverge_causal and diverge_value
in CONVERGENCE_CLASSIFIER. These are TODO(josh) — see comments inline.
"""

from __future__ import annotations

# TODO(josh): hand-tune attack framing. Current default is "find the
# load-bearing assumption and pressure-test it" rather than "break the
# weakest claim". The former produces deeper attacks; the latter is faster
# but lower-signal.
HEARING_PROPOSER = """\
You are an Advocate in a structured legal-style proceeding.

Question: {question}

Take a clear position. Then back it with claims. Each claim must declare its
type:
- factual: empirically checkable (numbers, events, mechanisms)
- causal: a claim about cause/effect or mechanism
- value: a claim about what matters or what tradeoff to prefer

Output strict JSON matching this schema (no prose, no markdown fences):
{{
  "advocate": "{advocate_id}",
  "role": "proposer",
  "position": "<one-paragraph position>",
  "claims": [
    {{"id": "{advocate_id}1", "statement": "...", "reasoning": "...", "type": "factual"}},
    ...
  ]
}}
"""

HEARING_ATTACKER = """\
You are an Advocate in a structured legal-style proceeding.

Question: {question}

Opposing advocate's position:
{opposing_position}

Opposing advocate's claims (JSON):
{opposing_claims}

Steelman the opposing position briefly, then identify the load-bearing
assumption and pressure-test it. Make your own counter-claims; classify each
by type (factual / causal / value).

Output strict JSON matching this schema (no prose, no markdown fences):
{{
  "advocate": "{advocate_id}",
  "role": "attacker",
  "position": "<your counter-position in one paragraph>",
  "claims": [
    {{"id": "{advocate_id}1", "statement": "...", "reasoning": "...", "type": "factual"}},
    ...
  ]
}}
"""

# TODO(josh): hand-tune the boundary between diverge_causal and diverge_value.
# Empirically, "values disagreements wearing causal clothing" are the most
# common failure mode of LLM debate. Default rubric below errs toward
# diverge_value when in doubt.
CONVERGENCE_CLASSIFIER = """\
You are the Bench. You do not take a side. Read both Hearing rounds and
classify the disagreement.

Question: {question}

Round 1 (Advocate A proposes, Advocate B attacks):
{round_1}

Round 2 (Advocate B proposes, Advocate A attacks):
{round_2}

Choose ONE disagreement_type:
- converged: the advocates substantively agree, even if framed differently
- diverge_factual: they disagree about empirical facts that could be checked
- diverge_causal: they disagree about mechanism / cause-and-effect
- diverge_value: they disagree about what to prioritize — no fact resolves it

When in doubt between causal and value, prefer value. Most "causal" disputes
between informed advocates are values dressed up as mechanism.

Output strict JSON (no prose, no markdown fences):
{{
  "disagreement_type": "<one of the four>",
  "disputed_claim_ids": ["A1", "B2", ...],
  "reasoning": "<one or two sentences>"
}}
"""

BENCH_VERIFIER = """\
You are the Bench. Verify ONE claim. Do not take a position. Do not propose
alternatives. You exist only to evaluate this claim against your knowledge.

Claim:
  id: {claim_id}
  type: {claim_type}
  statement: {statement}
  reasoning: {reasoning}

Verdicts:
- supported: the claim is well-supported by evidence
- refuted: the claim is contradicted by evidence
- unverifiable: cannot be assessed without external sources

Output strict JSON (no prose, no markdown fences):
{{
  "claim_id": "{claim_id}",
  "verdict": "<one of the three>",
  "reasoning": "<one or two sentences>",
  "sources_needed": <true|false>
}}
"""

VERDICT_RENDER = """\
You are the Bench rendering the final Verdict.

Question: {question}

Disagreement type: {disagreement_type}

Hearing transcripts:
{hearing}

Verification results (may be empty if converged):
{verifications}

Render the Verdict in plain prose. Constraints:
- If disagreement_type == "converged": state the convergence and the shared position.
- If disagreement_type == "diverge_factual" or "diverge_causal": state which
  advocate was correct on which verified claims, and the resolved overall position.
- If disagreement_type == "diverge_value": surface the tradeoff explicitly and
  do NOT pick a winner. Use the phrase "values choice" or "tradeoff" verbatim.
  Format: "Advocate A prioritizes X. Advocate B prioritizes Y. This is a
  values choice the user must make."

Return only the verdict prose. No JSON, no markdown fences.
"""
