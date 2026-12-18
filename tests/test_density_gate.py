"""Density-gated rules (v0.18): PARALLEL_COMMA_NOT_DENSITY and the gate mechanism in _ruleset."""

from __future__ import annotations

from pathlib import Path

import yaml

from slopscore import scan_text
from slopscore.config import Settings
from slopscore.core import SlopScorer, build_document
from slopscore.features._ruleset import _rules_from_yaml
from slopscore.features.base import SpanPruned, registry
from slopscore.ingest.text import ingest_text
from slopscore.models import Dimension

RULE = "PARALLEL_COMMA_NOT_DENSITY"
_PATTERNS = Path(__file__).resolve().parents[1] / "src" / "slopscore" / "data" / "patterns"

# Mid-sentence contrasts: none is a sentence-initial slogan, so PARALLEL_X_NOT_Y stays quiet.
_HITS = [
    "We count bikes at the dock, not at the depot, because the dock is where riders wait.",
    "Repairs follow the schedule, not the complaints, so every bike gets the same check.",
    "The van carries tyres and chains, not frames, since frames go back to the vendor.",
    "Riders report faults in the app, not by phone, and each report opens a ticket.",
    "Each depot keeps its own stock, not a shared pool, which keeps the counts simple.",
    "We measure uptime per dock, not per bike, because riders see empty docks first.",
]
_FILLER = (
    "The north depot opens at six and the first van leaves at seven with spare parts. "
    "Mechanics log each repair in the stock screen before the bike goes back out. "
)


def _hits(text: str) -> list[str]:
    report = scan_text(text)
    found = [e for e in report.evidence if e.rule_id == RULE]
    for e in found:
        assert report.original_text[e.start_char : e.end_char] == e.span
    return [e.span for e in found]


def test_fires_at_the_gate() -> None:
    text = " ".join(_HITS[:5]) + " " + _FILLER * 4
    assert _hits(text) == ["not at", "not the", "not frames", "not by", "not a"]


def test_quiet_below_the_count() -> None:
    text = " ".join(_HITS[:4]) + " " + _FILLER * 4
    assert _hits(text) == []


def test_quiet_below_the_rate() -> None:
    # Six hits in roughly 4,300 words is about 1.4 per 1,000, under the 1.5 gate.
    text = " ".join(_HITS) + " " + _FILLER * 145
    assert _hits(text) == []


def test_idioms_and_hedges_do_not_count() -> None:
    idioms = [
        "The fix helped, not only at the busy docks but everywhere in town.",
        "The vendor has replied, not yet in writing, about the frames.",
        "We will add a dock, not that the budget allows many of them.",
        "He left the depot, not knowing the van had already gone.",
        "Supply is low, not least because of the strike last spring.",
        "Bolts are torqued to spec, not more than 12 newton metres.",
    ]
    text = " ".join(idioms) + " " + _FILLER * 4
    assert _hits(text) == []


def test_slogan_hits_count_toward_the_gate_but_are_not_charged_twice() -> None:
    text = " ".join(_HITS[:4]) + " Docks are rows, not projects. " + _FILLER * 4
    report = scan_text(text)
    ids = [e.rule_id for e in report.evidence]
    assert ids.count("PARALLEL_X_NOT_Y") == 1
    # Four own hits plus the deferred slogan clear the gate of five.
    assert ids.count(RULE) == 4
    slogan = next(e for e in report.evidence if e.rule_id == "PARALLEL_X_NOT_Y")
    for e in report.evidence:
        if e.rule_id == RULE:
            assert not (slogan.start_char <= e.start_char < slogan.end_char)


def test_suppressing_one_hit_below_the_gate_removes_the_rest() -> None:
    lines = list(_HITS[:5])
    lines.insert(2, f"<!-- slopscore-disable-next-line {RULE} -->")
    text = "\n".join(lines) + "\n" + _FILLER * 4
    report = scan_text(text)
    assert [e for e in report.evidence if e.rule_id == RULE] == []
    assert report.dimensions.parallelism == 0.0


def test_disabling_the_deferred_rule_lowers_the_count() -> None:
    # With PARALLEL_X_NOT_Y disabled its slogan no longer counts, leaving four of five.
    text = " ".join(_HITS[:4]) + " Docks are rows, not projects. " + _FILLER * 4
    settings = Settings(disabled_rules=frozenset({"PARALLEL_X_NOT_Y"}))
    report = SlopScorer(settings=settings).scan_text(text)
    assert [e for e in report.evidence if e.rule_id == RULE] == []


def test_score_spans_matches_extract() -> None:
    feature = next(f for f in registry() if f.dimension is Dimension.parallelism)
    for text in (" ".join(_HITS) + " " + _FILLER * 4, " ".join(_HITS[:3]) + " " + _FILLER):
        doc = build_document(ingest_text(text))
        result = feature.extract(doc, "blog")
        assert feature.score_spans(doc, "blog", result.spans) == result.score  # type: ignore[attr-defined]


def test_every_feature_with_a_gated_rule_re_applies_the_gate() -> None:
    gated: set[str] = set()
    for path in sorted(_PATTERNS.rglob("*.yaml")):
        if "suggestions" in path.parts:
            continue
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        gated |= {r.rule_id for r in _rules_from_yaml(raw) if r.gated}
    assert RULE in gated
    for rule_id in gated:
        owners = [
            f
            for f in registry()
            if hasattr(f, "rule_ids") and rule_id in f.rule_ids()  # type: ignore[attr-defined]
        ]
        assert owners, rule_id
        for feature in owners:
            assert isinstance(feature, SpanPruned), (rule_id, feature)


def test_quoted_examples_do_not_count() -> None:
    quoted = " ".join(f'The guide quotes "{h[:-1]}" as an example.' for h in _HITS)
    assert _hits(quoted + " " + _FILLER * 4) == []
