"""Phrase-pack dimensions: significance inflation, weasel/over-attribution, unsupported claims,
insight signaling, performative candor, exposition tropes, and object negation.

Both are pure regex phrase packs loaded from ``data/patterns/<category>/``, scored by
severity-weighted density per 100 words (same shape as formulaic_patterns). New patterns are
added by dropping a YAML file in the category directory — no code change.
"""

from __future__ import annotations

from functools import cached_property

from slopscore.document import Document
from slopscore.features._ruleset import Rule, find_matches, load_rules_from_directory
from slopscore.features.base import register, severity_rate_score
from slopscore.models import Dimension, Evidence, FeatureResult

# Phrase packs that carry an opt-in broad tier (populated in __init__). The scorer re-scores each
# of these over core+broad rules when --broad is set.
_BROAD_PACKS: list[PhrasePack] = []


def broad_packs() -> list[PhrasePack]:
    """Phrase packs that have a ``--broad`` tier, in registration order."""
    return list(_BROAD_PACKS)


class PhrasePack:
    """A dimension backed by a directory of YAML phrase rules.

    Subclassed by ``features/metadiscourse.py``, which keeps this rule loading and the
    ``--broad`` registration but adds a second, length-invariant term to the score.

    An optional ``broad_category`` holds an extra, opt-in tier of higher-false-positive rules that
    only score when ``extract(..., broad=True)`` is requested (the scorer sets this from the
    ``--broad`` flag). The core tier stays the default so the dimension is conservative by default.
    """

    def __init__(
        self,
        dimension: Dimension,
        category: str,
        full_scale: float,
        broad_category: str | None = None,
        skip_quoted: bool = False,
    ) -> None:
        self.dimension = dimension
        self._category = category
        self._full_scale = full_scale
        self._broad_category = broad_category
        # Packs that judge the author's own sincerity or sourcing ignore quoted speech.
        self._skip_quoted = skip_quoted
        if broad_category is not None:
            _BROAD_PACKS.append(self)

    # cached_property, not lru_cache(maxsize=1) on the method: that cache lived on the function
    # and was shared by all five packs, so each call evicted the previous pack's rules and every
    # scan re-read and re-compiled every YAML pack (0% hit rate).
    @cached_property
    def _rules(self) -> list[Rule]:
        return load_rules_from_directory("patterns", self._category)

    @cached_property
    def _broad_rules(self) -> list[Rule]:
        if self._broad_category is None:
            return []
        return load_rules_from_directory("patterns", self._broad_category)

    def rule_ids(self) -> frozenset[str]:
        return frozenset(r.rule_id for r in self._rules + self._broad_rules)

    def score_spans(self, doc: Document, profile: str, spans: list[Evidence]) -> float:
        return severity_rate_score(doc, spans, self._full_scale)

    def extract(self, doc: Document, profile: str, broad: bool = False) -> FeatureResult:
        rules = self._rules + (self._broad_rules if broad else [])
        spans = find_matches(doc, rules, skip_quoted=self._skip_quoted)
        return FeatureResult(
            dimension=self.dimension,
            score=self.score_spans(doc, profile, spans),
            spans=spans,
        )


SignificanceInflation = PhrasePack(Dimension.significance_inflation, "significance", full_scale=3.0)
WeaselAttribution = PhrasePack(
    Dimension.weasel_attribution,
    "attribution",
    full_scale=3.0,
    broad_category="attribution_broad",
    skip_quoted=True,
)
UnsupportedClaims = PhrasePack(
    Dimension.unsupported_claims, "claims", full_scale=3.0, skip_quoted=True
)
# Insight-signaling / pseudo-profundity (v0.7). The broad tier is opt-in via ``--broad``.
InsightSignaling = PhrasePack(
    Dimension.insight_signaling,
    "insight_signaling",
    full_scale=3.0,
    broad_category="insight_signaling_broad",
    # A quoted phrase is an example being discussed, not one being used: without this the repo's
    # own README flagged on the sentence documenting INSIGHT_LOAD_BEARING.
    skip_quoted=True,
)

# Performative candor / manufactured sincerity (v0.9). The broad tier is opt-in via ``--broad``.
# full_scale is 4.0 rather than the 3.0 the other packs use: candor markers have the highest
# legitimate-human overlap of any dimension here, and at 3.0 a single low-severity hit in a
# 60-word doc scores 0.56 — over the corroboration gate's ELEVATED threshold. At 4.0 it is 0.42,
# under it, with no practical difference at realistic document lengths.
PerformativeCandor = PhrasePack(
    Dimension.performative_candor,
    "performative_candor",
    full_scale=4.0,
    broad_category="performative_candor_broad",
    skip_quoted=True,
)

# Exposition tropes (v0.17): AI-revised technical prose. A quoted phrase is an example under
# discussion, so quoted spans are skipped as in insight_signaling.
ExpositionTropes = PhrasePack(
    Dimension.exposition_tropes,
    "exposition",
    full_scale=3.0,
    broad_category="exposition_broad",
    skip_quoted=True,
)

# Object negation (v0.17): "adds no latency", "changes nothing". Quoted spans are examples under
# discussion (style guides, this repo's own docs), so they are skipped.
ObjectNegation = PhrasePack(
    Dimension.object_negation,
    "object_negation",
    full_scale=3.0,
    broad_category="object_negation_broad",
    skip_quoted=True,
)

register(SignificanceInflation)
register(WeaselAttribution)
register(UnsupportedClaims)
register(InsightSignaling)
register(PerformativeCandor)
register(ExpositionTropes)
register(ObjectNegation)
