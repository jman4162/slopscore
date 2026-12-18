"""Signs of HUMAN writing — a negative signal that LOWERS the SlopScore.

WP:AISIGNS "Signs of human writing": plain copulas (is/has), plain verbs (wrote/used/tried vs
authored/utilized/attempted), superlatives/definitive statements ("the first", "one of the"),
hedges ("perhaps", "tends to"), and concrete numbers/dates. Empirically these are MORE common
in human Wikipedia prose than in LLM output (Geng & Trotta; PNAS Reinhart et al.).

Returns a [0,1] score (1 = dense human markers) and NO spans — it is a counterweight, not a
finding. The scorer gives this dimension a negative weight.
"""

from __future__ import annotations

import regex as re

from slopscore.document import Document
from slopscore.features.base import per_hundred_words, register, saturating
from slopscore.models import Dimension, FeatureResult

# Plain past-tense verbs LLMs tend to dress up (wrote->authored, used->utilized, tried->attempted).
# "told" excludes "truth be told": that span is penalized by CANDOR_DISCLOSURE_MARKER, and a slop
# rule and this reward must never fire on the same characters.
_PLAIN_VERBS = re.compile(
    r"\b(?:wrote|used|made|found|showed|(?<!truth be )told|said|gave|took|went|began|built|tried|"
    r"died|moved|bought|sold|won|lost|ran|led|kept|held)\b",
    re.IGNORECASE,
)
# Definitive/superlative statements of fact (LLMs hedge away from these).
_SUPERLATIVE = re.compile(
    r"\b(?:the first|the only|the last|the oldest|the largest|the smallest|"
    r"one of the|the (?:first|second|third)\b)",
    re.IGNORECASE,
)
# Genuine hedges/intensifiers common in human prose (distinct from AI 'it is worth noting').
# v0.18: an approximator before a number ("about 8,600", "roughly $3") is not counted, because
# _CONCRETE already counts the number: one token used to score twice.
_HEDGES = re.compile(
    r"\b(?:perhaps|maybe|arguably|likely|seems? to|tends? to|a (?:bit|little)|sort of|kind of)\b"
    r"|\b(?:roughly|about|around|nearly)\b(?![ \t]+[$€£]?\d)",
    re.IGNORECASE,
)
# Concrete numbers, years, measurements, money. One alternative: a digit run already covers
# years and the digits after a currency sign (the old "$\d" and year alternatives were
# unreachable because the first branch consumed them).
_CONCRETE = re.compile(r"\b\d[\d,.]*\b")

# Rate (per 100 words) of combined human markers at which the signal saturates.
_FULL_SCALE_PER_100 = 6.0


class HumanWritingSignals:
    dimension = Dimension.human_writing_signals

    def extract(self, doc: Document, profile: str) -> FeatureResult:
        text = doc.cleaned_text
        count = (
            len(_PLAIN_VERBS.findall(text))
            + 1.5 * len(_SUPERLATIVE.findall(text))
            + len(_HEDGES.findall(text))
            + len(_CONCRETE.findall(text))
        )
        rate = per_hundred_words(count, doc.word_count)
        return FeatureResult(
            dimension=self.dimension,
            score=saturating(rate, _FULL_SCALE_PER_100),
            spans=[],
        )


register(HumanWritingSignals())
