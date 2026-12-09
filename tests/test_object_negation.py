"""Object negation: "adds no X", "changes nothing" (v0.17)."""

from __future__ import annotations

import pytest

from slopscore import scan_text
from slopscore.config import Settings
from slopscore.core import SlopScorer, build_document
from slopscore.features.catalog import all_rule_ids
from slopscore.features.phrase_packs import ObjectNegation
from slopscore.ingest import from_string
from slopscore.models import Dimension
from slopscore.scoring.model import FEATURE_ORDER
from slopscore.scoring.profiles import profile_multipliers
from slopscore.scoring.weights import (
    CORROBORATING_DIMENSIONS,
    NON_CORROBORATING_DIMENSIONS,
    WEAK_DIMENSIONS,
)

_CORE = {"NEG_ACTION_NO", "NEG_ACTION_NOTHING", "NEG_NEEDS_NO"}
_BROAD = {"NEG_REPORTING_VERB", "NEG_GENERIC_VERB"}


def _ids(text: str, broad: bool = False) -> set[str]:
    report = SlopScorer(settings=Settings(broad_rules=broad)).scan_text(text)
    return {e.rule_id for e in report.evidence if not e.is_summary}


@pytest.mark.parametrize(
    ("rule", "text"),
    [
        ("NEG_ACTION_NO", "The plugin adds no latency to the request path."),
        ("NEG_ACTION_NO", "The tip screen adds no service charge."),
        ("NEG_ACTION_NO", "The rename touched no rows in the orders table."),
        ("NEG_ACTION_NO", "The card charges no foreign transaction fee."),
        ("NEG_ACTION_NO", "The new build publishes no analytics events."),
        ("NEG_ACTION_NO", "Caching the result would add no measurable overhead."),
        ("NEG_ACTION_NO", "We change no public interfaces in this release."),
        ("NEG_ACTION_NO", "Moving the job to Friday changed no outputs."),
        ("NEG_ACTION_NOTHING", "The flag is cosmetic and changes nothing."),
        ("NEG_ACTION_NOTHING", "Keeping the card costs nothing in the first year."),
        ("NEG_ACTION_NOTHING", "The watch app stores nothing on the server."),
        ("NEG_ACTION_NOTHING", "A second rerun settles nothing."),
        ("NEG_ACTION_NOTHING", "The rerun changed nothing."),
        ("NEG_ACTION_NOTHING", "Keeping the card will cost nothing."),
        ("NEG_ACTION_NOTHING", "It cost nothing to switch."),
        ("NEG_ACTION_NOTHING", "The patch changes none of the defaults."),
        ("NEG_NEEDS_NO", "The migration needs no downtime."),
        ("NEG_NEEDS_NO", "The renewal needed no signature."),
        ("NEG_NEEDS_NO", "The extension needs nothing from the host page."),
    ],
)
def test_core_rule_fires(rule: str, text: str) -> None:
    assert rule in _ids(text)


@pytest.mark.parametrize(
    "text",
    [
        # be, have, and existential there: ordinary no-negation in every register.
        "The function has no side effects and there is no global state.",
        "The patch is no improvement, and the log contains no errors.",
        # Comparatives and the exclusive reading are different constructions.
        "The basic plan costs no more than five dollars a month.",
        "Submit the form no later than Friday.",
        "The extra layer adds nothing but noise to the estimate.",
        "The label adds nothing more than a color.",
        # Idioms.
        "The argument makes no sense, and the choice makes no difference.",
        "The court lost no time in ruling, and the proof loses no generality.",
        "This assumption costs no generality.",
        "Please pay no attention to the draft numbers.",
        "The guest of honor needs no introduction.",
        "The result needs no further comment.",
        # Negation on the verb, or "nothing" as subject: the target style.
        "Nothing changes when the flag is off.",
        "The plugin does not add any latency.",
        # Imperatives stay quiet: base forms count only after a modal or a plural pronoun.
        "Add no salt until the sauce has reduced.",
        # The noun "cost", and finance and time collocations.
        "Low cost no frills airlines dominate the route.",
        "The company pays no dividend, and the account earns no interest.",
        "He spent no time on the appendix.",
        # Refusal and "no one".
        "She said no to the second offer.",
        "The service sends no one an alert after midnight.",
    ],
)
def test_core_rules_quiet(text: str) -> None:
    assert not _ids(text) & (_CORE | _BROAD)


@pytest.mark.parametrize(
    ("rule", "text"),
    [
        ("NEG_REPORTING_VERB", "The second scan found no matches in the archive."),
        ("NEG_REPORTING_VERB", "The access log shows nothing after midnight."),
        ("NEG_REPORTING_VERB", "The theorem says nothing about the rate."),
        ("NEG_REPORTING_VERB", "The helper returns nothing when the cache is cold."),
        ("NEG_GENERIC_VERB", "The setting does nothing on Linux."),
        ("NEG_GENERIC_VERB", "The installer requires no account."),
        ("NEG_GENERIC_VERB", "The draft gives no date for the launch."),
        ("NEG_GENERIC_VERB", "The proposal makes no claim about cost."),
    ],
)
def test_broad_rules_need_broad(rule: str, text: str) -> None:
    assert rule not in _ids(text)
    assert rule in _ids(text, broad=True)


@pytest.mark.parametrize(
    "text",
    [
        "Changing the bin width makes no material difference to the fit.",
        "The committee took no part in the vote.",
        "The court took no prisoners in its opinion.",
        "The landlord told no one about the leak.",
    ],
)
def test_broad_idioms_quiet(text: str) -> None:
    assert not _ids(text, broad=True) & _BROAD


def test_quoted_example_is_not_charged() -> None:
    text = 'Style guides flag sentences such as "the flag changes nothing" in release notes.'
    assert "NEG_ACTION_NOTHING" not in _ids(text)


def test_offsets_round_trip() -> None:
    doc = build_document(
        from_string(
            "The plugin adds no latency. It changes nothing, needs no restart, and\n"
            "would add no cost. The scan found nothing and the flag does nothing."
        )
    )
    spans = ObjectNegation.extract(doc, "blog", broad=True).spans
    assert {e.rule_id for e in spans} == _CORE | _BROAD
    for e in spans:
        assert doc.original_text[e.start_char : e.end_char] == e.span


def test_rule_ids_are_known_to_the_catalog() -> None:
    assert _CORE | _BROAD <= all_rule_ids()


def test_dimension_is_full_weight_but_never_corroborates() -> None:
    assert Dimension.object_negation not in WEAK_DIMENSIONS
    assert Dimension.object_negation in NON_CORROBORATING_DIMENSIONS
    assert Dimension.object_negation not in CORROBORATING_DIMENSIONS


def test_rules_only_dimension_stays_out_of_the_model() -> None:
    assert Dimension.object_negation not in FEATURE_ORDER


def test_marketing_and_social_soften_it() -> None:
    for profile in ("marketing", "social"):
        assert profile_multipliers(profile)[Dimension.object_negation] < 1.0
    for profile in ("blog", "technical", "academic"):
        assert profile_multipliers(profile).get(Dimension.object_negation, 1.0) == 1.0


def test_dimension_scores_on_dense_use() -> None:
    text = (
        "The plugin adds no latency. The flag changes nothing. The migration needs no downtime. "
        "Keeping the card costs nothing. The watch stores nothing on the server."
    )
    report = scan_text(text)
    assert report.dimensions.object_negation > 0.5
