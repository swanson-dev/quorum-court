"""Mock mode — keyless, costless, deterministic runs of the full phase flow.

Set ``QC_MOCK_MODE=1`` and ``run_case`` executes all four phases without any
provider API keys and without touching the network. ``QC_MOCK_SCENARIO``
selects one of three canned debates (``value`` | ``factual`` | ``causal``);
the default is ``value``.

This is NOT a provider abstraction. It mirrors the "three native idioms, no
false unification" rule of models.py: ``mock_claude`` / ``mock_codex`` /
``mock_gemini`` are three separate functions, each standing in for exactly
one provider's role in the debate. They are pure and synchronous — the
``call_*`` functions in models.py call them behind a one-line guard.

Each scenario is a single, internally consistent debate: every claim id named
in the convergence step exists in a hearing turn, and every disputed
factual/causal claim has a matching verification. The mock functions detect
which phase they are serving by matching stable anchor substrings from
prompts.py.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

# --- Mode + scenario selection -----------------------------------------------

_TRUTHY = {"1", "true", "yes", "on"}


def mock_enabled() -> bool:
    """True when ``QC_MOCK_MODE`` is set to a truthy value. Read at call time."""
    return os.environ.get("QC_MOCK_MODE", "").strip().lower() in _TRUTHY


def _active_scenario() -> dict[str, Any]:
    name = os.environ.get("QC_MOCK_SCENARIO", "value").strip().lower()
    scenario = _SCENARIOS.get(name)
    if scenario is None:
        raise ValueError(
            f"Unknown QC_MOCK_SCENARIO {name!r}. "
            f"Valid scenarios: {', '.join(sorted(_SCENARIOS))}."
        )
    return scenario


SCENARIO_NAMES: tuple[str, ...] = ("value", "factual", "causal")

# Stable anchor substrings, lifted from prompts.py. If a prompt is reworded,
# update these together with the prompt.
_PROPOSER_ANCHOR = '"role": "proposer"'
_ATTACKER_ANCHOR = '"role": "attacker"'
_CONVERGENCE_ANCHOR = "Choose ONE disagreement_type"
_BENCH_ANCHOR = "Verify ONE claim"
_VERDICT_ANCHOR = "rendering the final Verdict"

_CLAIM_ID_RE = re.compile(r"(?m)^\s*id:\s*(\S+)\s*$")


# --- The three native mock functions -----------------------------------------


def mock_claude(prompt: str) -> str:
    """Stand in for Advocate A (Anthropic). Serves the two Claude hearing calls."""
    scenario = _active_scenario()
    if _PROPOSER_ANCHOR in prompt:
        return json.dumps(scenario["a_proposer"])
    if _ATTACKER_ANCHOR in prompt:
        return json.dumps(scenario["a_attacker"])
    raise ValueError("mock_claude received a prompt it could not classify as a hearing turn")


def mock_codex(prompt: str) -> str:
    """Stand in for Advocate B (OpenAI). Serves the two Codex hearing calls."""
    scenario = _active_scenario()
    if _PROPOSER_ANCHOR in prompt:
        return json.dumps(scenario["b_proposer"])
    if _ATTACKER_ANCHOR in prompt:
        return json.dumps(scenario["b_attacker"])
    raise ValueError("mock_codex received a prompt it could not classify as a hearing turn")


def mock_gemini(prompt: str) -> str:
    """Stand in for the Bench (Google). Serves convergence, verification, verdict."""
    scenario = _active_scenario()
    if _CONVERGENCE_ANCHOR in prompt:
        return json.dumps(scenario["convergence"])
    if _BENCH_ANCHOR in prompt:
        match = _CLAIM_ID_RE.search(prompt)
        if match is None:
            raise ValueError("mock_gemini could not find a claim id in a Bench prompt")
        claim_id = match.group(1)
        result = scenario["verifications"].get(claim_id)
        if result is None:
            raise ValueError(
                f"Scenario is inconsistent: no canned verification for claim {claim_id!r}"
            )
        return json.dumps(result)
    if _VERDICT_ANCHOR in prompt:
        return scenario["verdict"]
    raise ValueError("mock_gemini received a prompt it could not classify as a Bench phase")


# --- Canned scenarios --------------------------------------------------------
#
# Claim id scheme (unique across a case, prefix encodes the advocate):
#   a_proposer -> A1, A2     a_attacker -> A3, A4
#   b_attacker -> B1, B2     b_proposer -> B3, B4

_VALUE_SCENARIO: dict[str, Any] = {
    "a_proposer": {
        "advocate": "A",
        "role": "proposer",
        "position": (
            "For a Series A startup, speed to market dominates: the existential "
            "risk is failing to find product-market fit, not accumulating "
            "technical debt."
        ),
        "claims": [
            {
                "id": "A1",
                "statement": "At Series A, reaching product-market fit is the priority that outranks all others.",
                "reasoning": "Runway is finite; nothing else matters if the product never finds a market.",
                "type": "value",
            },
            {
                "id": "A2",
                "statement": "Most early-stage startups fail from lack of market traction rather than technical failure.",
                "reasoning": "Post-mortems of failed startups overwhelmingly cite 'no market need' over engineering collapse.",
                "type": "factual",
            },
        ],
    },
    "a_attacker": {
        "advocate": "A",
        "role": "attacker",
        "position": (
            "B's case for upfront quality assumes the company survives long "
            "enough to benefit from it — a luxury a Series A startup has not "
            "yet earned."
        ),
        "claims": [
            {
                "id": "A3",
                "statement": "Investing in broad test coverage before product-market fit is a premature optimization.",
                "reasoning": "Tests lock in behavior the team will likely throw away as the product pivots.",
                "type": "value",
            },
            {
                "id": "A4",
                "statement": "Slowing delivery to harden code lengthens the learning loop that locates product-market fit.",
                "reasoning": "Every week spent on infrastructure is a week not spent testing the market.",
                "type": "causal",
            },
        ],
    },
    "b_attacker": {
        "advocate": "B",
        "role": "attacker",
        "position": (
            "A's speed-first stance trades a short-term velocity gain for "
            "compounding long-term drag that arrives well before Series B."
        ),
        "claims": [
            {
                "id": "B1",
                "statement": "Sustainable engineering velocity matters more than maximal initial speed.",
                "reasoning": "A team that can keep shipping in month 18 beats one that sprinted in month 3 and stalled.",
                "type": "value",
            },
            {
                "id": "B2",
                "statement": "Unmanaged technical debt compounds until it halts feature delivery entirely.",
                "reasoning": "Each shortcut raises the cost of the next change until the team is firefighting full time.",
                "type": "causal",
            },
        ],
    },
    "b_proposer": {
        "advocate": "B",
        "role": "proposer",
        "position": (
            "A 15-engineer team should invest in code quality and tests now, "
            "because the cost of retrofitting them rises super-linearly with "
            "codebase size."
        ),
        "claims": [
            {
                "id": "B3",
                "statement": "Engineering discipline is a foundation, not a phase the team graduates into later.",
                "reasoning": "Quality habits are far cheaper to keep than to install retroactively.",
                "type": "value",
            },
            {
                "id": "B4",
                "statement": "Teams operating without automated tests spend a large, measurable share of their time on rework.",
                "reasoning": "Manual regression checking and bug-chasing crowd out feature work.",
                "type": "factual",
            },
        ],
    },
    "convergence": {
        "disagreement_type": "diverge_value",
        "disputed_claim_ids": ["A1", "B1"],
        "reasoning": (
            "Both advocates accept the same facts about debt and traction; they "
            "disagree on which to prioritize at Series A. That is a values "
            "choice, not an empirical dispute."
        ),
    },
    "verifications": {},
    "verdict": (
        "Advocate A prioritizes speed to product-market fit, accepting technical "
        "debt as the cost of fast learning. Advocate B prioritizes sustainable "
        "velocity, treating engineering discipline as a foundation rather than a "
        "later phase. Both reason from the same facts — early startups die from "
        "lack of traction, and unmanaged debt compounds — so no verification can "
        "settle this. This is a values choice the user must make: how much "
        "near-term speed to trade against long-term durability."
    ),
}

_FACTUAL_SCENARIO: dict[str, Any] = {
    "a_proposer": {
        "advocate": "A",
        "role": "proposer",
        "position": (
            "Rust adoption in large engineering organizations is accelerating "
            "faster than Go's, driven by memory-safety priorities at the systems "
            "layer."
        ),
        "claims": [
            {
                "id": "A1",
                "statement": "Rust has ranked as the most-admired programming language in the Stack Overflow Developer Survey for several consecutive years.",
                "reasoning": "The survey is large and repeated annually, making the trend hard to dismiss as noise.",
                "type": "factual",
            },
            {
                "id": "A2",
                "statement": "Microsoft, Amazon Web Services, and Cloudflare have all shipped production systems written in Rust.",
                "reasoning": "These are public engineering disclosures from large organizations.",
                "type": "factual",
            },
        ],
    },
    "a_attacker": {
        "advocate": "A",
        "role": "attacker",
        "position": (
            "B's job-posting argument measures Go's installed base, not its "
            "trajectory — a backward-looking metric for a forward-looking "
            "question."
        ),
        "claims": [
            {
                "id": "A3",
                "statement": "Growth in new open-source projects started in Go has slowed since 2023.",
                "reasoning": "Public repository-creation data shows the curve flattening.",
                "type": "factual",
            },
            {
                "id": "A4",
                "statement": "Regulatory and customer pressure for memory safety is steering new systems work toward Rust.",
                "reasoning": "Memory-safety guidance from public agencies changes the default calculus for new projects.",
                "type": "causal",
            },
        ],
    },
    "b_attacker": {
        "advocate": "B",
        "role": "attacker",
        "position": (
            "A mistakes visible enthusiasm for displacement: Rust's survey "
            "popularity has not translated into proportional production share."
        ),
        "claims": [
            {
                "id": "B1",
                "statement": "Go accounts for a larger absolute share of backend job postings than Rust.",
                "reasoning": "Aggregated job-board data consistently shows more Go than Rust openings.",
                "type": "factual",
            },
            {
                "id": "B2",
                "statement": "Go's fast compile times and small language surface keep it the default for cloud-service teams.",
                "reasoning": "Operational simplicity is a recurring reason teams cite for choosing Go.",
                "type": "factual",
            },
        ],
    },
    "b_proposer": {
        "advocate": "B",
        "role": "proposer",
        "position": (
            "Go remains the dominant choice for backend and cloud services in "
            "large organizations; Rust's gains are real but concentrated and "
            "niche."
        ),
        "claims": [
            {
                "id": "B3",
                "statement": "Rust's steep learning curve measurably slows onboarding in large engineering organizations.",
                "reasoning": "Borrow-checker fluency takes time that shows up as reduced early throughput.",
                "type": "factual",
            },
            {
                "id": "B4",
                "statement": "Rust's production use is concentrated in a small number of large firms rather than being broad-based.",
                "reasoning": "The visible case studies recur from the same handful of companies.",
                "type": "causal",
            },
        ],
    },
    "convergence": {
        "disagreement_type": "diverge_factual",
        "disputed_claim_ids": ["A1", "A3", "B1", "B3"],
        "reasoning": (
            "The advocates disagree about empirically checkable facts — survey "
            "rankings, project-growth rates, job-posting share, and onboarding "
            "cost. Each disputed claim can be checked against evidence."
        ),
    },
    "verifications": {
        "A1": {
            "claim_id": "A1",
            "verdict": "supported",
            "reasoning": "Rust has indeed topped the most-admired language category of the Stack Overflow survey for multiple consecutive years.",
            "sources_needed": False,
        },
        "A3": {
            "claim_id": "A3",
            "verdict": "supported",
            "reasoning": "Public ecosystem data shows Go's share of newly created repositories flattening after 2023.",
            "sources_needed": True,
        },
        "B1": {
            "claim_id": "B1",
            "verdict": "supported",
            "reasoning": "Aggregated job-board data consistently shows more Go than Rust backend postings in absolute terms.",
            "sources_needed": False,
        },
        "B3": {
            "claim_id": "B3",
            "verdict": "refuted",
            "reasoning": "Onboarding-time evidence is mixed; the claim that Rust 'measurably' slows large-org onboarding is not well supported as stated.",
            "sources_needed": True,
        },
    },
    "verdict": (
        "On the verified record, Advocate A's position holds. A's claims that "
        "Rust leads the most-admired-language rankings and that Go's new-project "
        "growth has flattened both check out. Advocate B is correct that Go still "
        "has the larger absolute job-posting share, but B's claim that Rust "
        "measurably slows large-org onboarding is not supported by the evidence "
        "as stated. Resolved position: Rust adoption in large organizations is "
        "genuinely accelerating relative to Go, even though Go retains the larger "
        "installed base today."
    ),
}

_CAUSAL_SCENARIO: dict[str, Any] = {
    "a_proposer": {
        "advocate": "A",
        "role": "proposer",
        "position": (
            "Trunk-based development is a direct cause of higher deploy "
            "frequency: by removing long-lived branches it eliminates the "
            "integration friction that throttles release cadence."
        ),
        "claims": [
            {
                "id": "A1",
                "statement": "Trunk-based development removes merge-integration bottlenecks, which directly raises how often a team can deploy.",
                "reasoning": "Small, continuously integrated changes are individually deployable in a way large merges are not.",
                "type": "causal",
            },
            {
                "id": "A2",
                "statement": "Industry DORA research reports that trunk-based development co-occurs with elite-tier deploy frequency.",
                "reasoning": "The association is reported consistently across multiple years of the survey.",
                "type": "factual",
            },
        ],
    },
    "a_attacker": {
        "advocate": "A",
        "role": "attacker",
        "position": (
            "B's 'capability precedes practice' framing is unfalsifiable — it "
            "can dismiss any practice as merely a symptom of an already-good "
            "team."
        ),
        "claims": [
            {
                "id": "A3",
                "statement": "Long-lived feature branches cause integration delays that suppress deploy cadence regardless of team maturity.",
                "reasoning": "Delayed integration is a mechanical bottleneck independent of how skilled the team is.",
                "type": "causal",
            },
            {
                "id": "A4",
                "statement": "Pairing feature flags with trunk-based development decouples deploy from release, which mechanically increases deploy frequency.",
                "reasoning": "Once deploy and release are separated, deploying carries less risk and happens more often.",
                "type": "causal",
            },
        ],
    },
    "b_attacker": {
        "advocate": "B",
        "role": "attacker",
        "position": (
            "A reads correlation as causation: the teams that adopt trunk-based "
            "development are the same teams that have already invested in the "
            "capabilities that raise deploy frequency."
        ),
        "claims": [
            {
                "id": "B1",
                "statement": "High-performing teams adopt trunk-based development because they are already capable; the capability precedes the practice.",
                "reasoning": "Adoption case studies usually describe capable teams choosing the practice, not the practice creating capability.",
                "type": "causal",
            },
            {
                "id": "B2",
                "statement": "The cross-sectional structure of DORA survey data cannot establish the direction of causation.",
                "reasoning": "A one-shot survey observes correlation; it cannot separate cause from effect.",
                "type": "factual",
            },
        ],
    },
    "b_proposer": {
        "advocate": "B",
        "role": "proposer",
        "position": (
            "Trunk-based development correlates with frequent deploys, but the "
            "causal driver is CI/CD investment and team autonomy, not the "
            "branching strategy itself."
        ),
        "claims": [
            {
                "id": "B3",
                "statement": "Deploy frequency is driven primarily by CI/CD pipeline investment, not by branching strategy on its own.",
                "reasoning": "Without automated build, test, and release, no branching model produces frequent deploys.",
                "type": "causal",
            },
            {
                "id": "B4",
                "statement": "Organizational culture and team autonomy confound the observed trunk-based-development / deploy-frequency relationship.",
                "reasoning": "Autonomous teams both adopt the practice and deploy more, inflating the apparent link.",
                "type": "causal",
            },
        ],
    },
    "convergence": {
        "disagreement_type": "diverge_causal",
        "disputed_claim_ids": ["A1", "A3", "B1", "B3"],
        "reasoning": (
            "The advocates agree trunk-based development and deploy frequency "
            "move together; they disagree about the mechanism — whether the "
            "practice causes the cadence or merely accompanies the capabilities "
            "that do."
        ),
    },
    "verifications": {
        "A1": {
            "claim_id": "A1",
            "verdict": "unverifiable",
            "reasoning": "The mechanism is plausible, but isolating trunk-based development's causal contribution from confounders requires controlled evidence that does not exist at scale.",
            "sources_needed": True,
        },
        "A3": {
            "claim_id": "A3",
            "verdict": "refuted",
            "reasoning": "Long-lived branches can be integrated frequently with discipline; the blanket 'regardless of team maturity' claim overstates the evidence.",
            "sources_needed": True,
        },
        "B1": {
            "claim_id": "B1",
            "verdict": "supported",
            "reasoning": "Longitudinal accounts do show capability investment typically preceding trunk-based adoption, supporting the 'capability precedes practice' direction.",
            "sources_needed": False,
        },
        "B3": {
            "claim_id": "B3",
            "verdict": "unverifiable",
            "reasoning": "CI/CD investment is clearly a major driver, but ranking it definitively above branching strategy is not established.",
            "sources_needed": True,
        },
    },
    "verdict": (
        "This is a dispute about mechanism, and the verified record leans toward "
        "Advocate B. B's claim that engineering capability typically precedes "
        "trunk-based adoption is supported, while A's strongest causal claim — "
        "that long-lived branches suppress cadence 'regardless of team maturity' "
        "— is refuted as overstated. A's core mechanism remains plausible but "
        "unverifiable: isolating trunk-based development's causal contribution "
        "from CI/CD investment and team culture requires controlled evidence "
        "that does not exist at scale. Resolved position: trunk-based "
        "development is best read as a marker and enabler of high deploy "
        "frequency rather than its independent cause."
    ),
}

_SCENARIOS: dict[str, dict[str, Any]] = {
    "value": _VALUE_SCENARIO,
    "factual": _FACTUAL_SCENARIO,
    "causal": _CAUSAL_SCENARIO,
}
