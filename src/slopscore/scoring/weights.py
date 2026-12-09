"""Default linear weights combining dimensions into a SlopScore logit.

Hand-set (a trained model is the opt-in ``--scorer ml``). The scorer computes
``BIAS + gain * sum(w_d * m_d * gate_d * dim_d) + w_human * human`` and applies a sigmoid.
``human_writing_signals`` has a NEGATIVE weight: dense human-writing markers pull the score down.
``WEAK_DIMENSIONS`` are always damped by the corroboration gate unless a strong, span-backed
dimension is also elevated (a lone fancy word or em dash should not, by itself, reach "severe").
"""

from __future__ import annotations

from slopscore.models import Dimension

BIAS = -2.6

DEFAULT_WEIGHTS: dict[Dimension, float] = {
    # high-confidence / strong
    Dimension.prompt_residue: 4.5,
    Dimension.superficial_analysis: 2.8,
    Dimension.significance_inflation: 2.8,
    Dimension.formulaic_structure: 2.6,
    # Insight-signaling (v0.7): a real tell when dense, but more register-dependent than the
    # legacy-puffery of significance_inflation, so it sits a notch lower and is genre-softened.
    Dimension.insight_signaling: 2.4,
    Dimension.weasel_attribution: 2.0,
    Dimension.unsupported_claims: 1.6,
    # Genericity is statistical and span-less, and it reads 1.0 on abstract HUMAN prose (a
    # reflective first-person paragraph with no names or numbers) exactly as it does on slop. At
    # 1.6 it put such prose at ~44 "mild" with zero findings; at 0.8 it stays under 25.
    Dimension.genericity: 0.8,
    Dimension.redundancy: 1.2,
    Dimension.cadence_sameness: 0.9,
    # weak-alone (damped by the corroboration gate unless a strong dimension co-fires)
    Dimension.lexical_markers: 2.2,
    Dimension.parallelism: 1.6,
    Dimension.copula_avoidance: 1.4,
    Dimension.formatting_tells: 0.8,
    # Structure tells (v0.13): the chatbot listicle shape. Weak-alone: READMEs and docs use
    # headings, bullets, and bold labels legitimately.
    Dimension.structure_tells: 1.0,
    # Performative candor (v0.9): sits below weasel_attribution because sincerity markers are core
    # spoken English in a way that "studies show" is not. Weak-alone, so a chatty-but-concrete
    # human post is damped rather than convicted on candor alone.
    Dimension.performative_candor: 1.8,
    # Metadiscourse (v0.14): prose about the prose. In NEITHER WEAK_DIMENSIONS nor
    # CORROBORATING_DIMENSIONS. Not weak, because weak means damped x0.3 when alone, which is the
    # exact failure this dimension exists to fix (a 2,592-word post whose other dimensions were
    # clean scored 7.0 with the flagged passage unflagged). Not corroborating either: see
    # NON_CORROBORATING_DIMENSIONS below. The core rule tier is high-precision only and the broad
    # tier holds every ESL-risky code gloss for their own sake, not to make it safe to corroborate.
    Dimension.metadiscourse: 2.0,
    # Exposition tropes (v0.17): staging, packaging, and branding of technical results. One core
    # rule matched 1 of 1,000 pre-2018 arXiv papers and the rest matched none, but recall rests on
    # one book's examples, so it sits with metadiscourse: full weight for itself, no vote on
    # anyone else.
    Dimension.exposition_tropes: 2.0,
    # Object negation (v0.17): "adds no latency", "changes nothing". About 0.1 hits per 100,000
    # words of human text against 15 to 27 in Claude output, but every hit is a single
    # construction that humans also use, so the weight sits below exposition_tropes and the
    # dimension never unlocks the weak ones.
    Dimension.object_negation: 1.6,
    # negative counterweight
    Dimension.human_writing_signals: -2.2,
}

# Dimensions that are weak on their own and need corroboration to count at full weight.
WEAK_DIMENSIONS: frozenset[Dimension] = frozenset(
    {
        Dimension.lexical_markers,
        Dimension.parallelism,
        Dimension.copula_avoidance,
        Dimension.formatting_tells,
        Dimension.structure_tells,
        Dimension.performative_candor,
    }
)

# Statistical dimensions: no evidence spans, and (for genericity) a high resting value on almost
# all prose. They never unlock a weak dimension, otherwise genericity alone would corroborate
# everything and the gate would be decorative.
STATISTICAL_DIMENSIONS: frozenset[Dimension] = frozenset(
    {
        Dimension.genericity,
        Dimension.cadence_sameness,
        Dimension.redundancy,
        Dimension.human_writing_signals,
    }
)

# Span-backed dimensions that still must not unlock the weak ones. metadiscourse (v0.14) scores
# a length-invariant concentration term: a run of three sentences reads 0.55 whatever the
# document length, which clears the gate's RAMP_HI on its own. Left in the derived set, three
# sentences of prose-about-the-prose took an otherwise identical 600-word document from 46.4
# "mild" to 97.6 "severe" by counting every weak dimension at full weight document-wide. It is
# not weak either — that damping is the failure it exists to fix — so it sits in neither set:
# full weight for itself, no vote on anyone else.
NON_CORROBORATING_DIMENSIONS: frozenset[Dimension] = frozenset(
    {Dimension.metadiscourse, Dimension.exposition_tropes, Dimension.object_negation}
)

# The dimensions whose elevation unlocks full weight for the weak ones: strong AND span-backed.
CORROBORATING_DIMENSIONS: frozenset[Dimension] = (
    frozenset(DEFAULT_WEIGHTS)
    - WEAK_DIMENSIONS
    - STATISTICAL_DIMENSIONS
    - NON_CORROBORATING_DIMENSIONS
)

# How much a weak dimension's contribution is kept when nothing strong corroborates it.
LONE_WEAK_DAMP = 0.3

# The gate ramps linearly from LONE_WEAK_DAMP at a strongest-corroborator value of RAMP_LO to
# full weight at RAMP_HI, so the score is continuous and non-decreasing in every dimension.
RAMP_LO = 0.25
RAMP_HI = 0.5

# A dimension counts as "elevated" above this score (reporting only; the gate uses the ramp).
ELEVATED = 0.5

# The negative human-signal logit is clipped to this fraction of the positive evidence sum, so
# concrete filler appended to intact slop cannot erase the slop (v0.13). On clean text the
# positive sum is near zero and the counterweight is moot: the floor is the bias alone.
HUMAN_CAP = 0.5


def weak_gate(strongest_corroborator: float) -> float:
    """Multiplier applied to every weak dimension, in [LONE_WEAK_DAMP, 1.0]."""
    ramp = (strongest_corroborator - RAMP_LO) / (RAMP_HI - RAMP_LO)
    ramp = min(1.0, max(0.0, ramp))
    return LONE_WEAK_DAMP + (1.0 - LONE_WEAK_DAMP) * ramp
