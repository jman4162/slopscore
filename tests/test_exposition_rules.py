"""Exposition tropes: staged and packaged technical prose (v0.17)."""

from __future__ import annotations

import pytest

from slopscore import scan_text
from slopscore.config import Settings
from slopscore.core import SlopScorer
from slopscore.models import Dimension
from slopscore.scoring.profiles import profile_multipliers
from slopscore.scoring.weights import CORROBORATING_DIMENSIONS, WEAK_DIMENSIONS


def _ids(text: str, broad: bool = False) -> set[str]:
    report = SlopScorer(settings=Settings(broad_rules=broad)).scan_text(text)
    return {e.rule_id for e in report.evidence if not e.is_summary}


@pytest.mark.parametrize(
    ("rule", "text"),
    [
        ("EXPO_ECONOMIC_METAPHOR", "The next table shows what the low-rank term buys here."),
        ("EXPO_ECONOMIC_METAPHOR", "We ask how much the second stage buys over plain OLS."),
        ("EXPO_ECONOMIC_METAPHOR", "The rate reflects the information purchased by smoothness."),
        ("EXPO_ECONOMIC_METAPHOR", "In this model the spike prices hidden signal in the tail."),
        (
            "EXPO_MISCONCEPTION_REVEAL",
            "Dropout is often described as a cheap ensemble. That picture is incomplete.",
        ),
        ("EXPO_UNRAISED_OBJECTION", "The proof skips the boundary case. That is not an oversight."),
        ("EXPO_UNRAISED_OBJECTION", "The two rates differ. The gap is not a contradiction."),
        ("EXPO_ONE_SENTENCE", "Here is the whole argument in one sentence."),
        ("EXPO_ONE_SENTENCE", "The chapter's claim fits in one sentence."),
        ("EXPO_COUNTED_PACKAGE", "Looking at the sweep, three patterns emerge."),
        ("EXPO_COUNTED_PACKAGE", "The noisy case adds two lessons for practice."),
        (
            "EXPO_QUESTION_STAGING",
            "Sparsity raises a deeper question: which basis should the data choose?",
        ),
        ("EXPO_QUESTION_STAGING", "With correlated noise the question shifts."),
        ("EXPO_MORALIZED_PRECISION", "We use honest baselines throughout the study."),
        ("EXPO_MORALIZED_PRECISION", "Reviewers asked for calibrated language in the summary."),
        ("EXPO_HEADING_FORMULA", "Setup.\n\nWhat the theorem says\n\nThe theorem bounds the risk."),
        ("EXPO_HEADING_FORMULA", "Setup.\n\nWhy it holds\n\nThe proof uses a coupling."),
        ("EXPO_HEADING_FORMULA", "Setup.\n\nOne estimator, two derivations\n\nWe start."),
        ("EXPO_HEADING_FORMULA", "Setup.\n\nTwo Metrics Answer Two Questions\n\nWe start."),
        ("EXPO_HEADING_FORMULA", "Setup.\n\nData beats architecture\n\nWe start."),
    ],
)
def test_rule_fires(rule: str, text: str) -> None:
    assert rule in _ids(text)


@pytest.mark.parametrize(
    "text",
    [
        # Standard statistics terms (Li 1989; Wager & Athey 2018).
        "We report honest confidence intervals and fit an honest forest with honest splitting.",
        "This is not a coincidence, since both maps share a fixed point.",
        "This is not a contradiction because the two sets are disjoint.",
        "In the next section we derive the bound, and the next chapter treats the general case.",
        "How much the household buys each month depends on income.",
        "How much the average household buys each month depends on income.",
        "What the new customer buys first predicts retention.",
        "How much a ten dollar bill buys has changed since 1990.",
        "You can print the result in one line with a list comprehension.",
        "Setup.\n\nWhat experts say\n\nThe panel met in May.",
        "Setup.\n\nWhat the data says\n\nThe panel met in May.",
        "The ledger records what the customer buys and when.",
        "The market prices the risk of default into the spread.",
        "Two things are worth noting about the second panel.",
        "This raises a further question about stability under noise.",
        "The question becomes harder when the noise is heavy-tailed.",
        "Setup.\n\nHow it works\n\nThe sensor reads the field.",
        "Setup.\n\nWhat this means for operators\n\nThe sensor reads the field.",
        # A wrapped line of running text is never a heading.
        "The final result of the long derivation is that\nstructure beats tuning\nin our tests.",
        # Either sentence of the reveal alone is ordinary exposition.
        "Ridge regression is often described as a fix for collinearity.",
        "That description is incomplete without the noise model.",
    ],
)
def test_rule_quiet(text: str) -> None:
    assert not {i for i in _ids(text) if i.startswith("EXPO_")}


@pytest.mark.parametrize(
    ("rule", "text"),
    [
        ("EXPO_BROAD_TOUR_GUIDE", "We now have the estimator. Back to finance. The returns are."),
        ("EXPO_BROAD_THEATRICAL_SCOPE", "This is not a survey of every conceivable kernel."),
        (
            "EXPO_BROAD_CORRECTIVE_ABOUT",
            "The answer is about the joint spectrum, not the condition number of one matrix.",
        ),
        ("EXPO_BROAD_ADMONITION", "More computation is not always better."),
    ],
)
def test_broad_rules_need_broad(rule: str, text: str) -> None:
    assert rule not in _ids(text)
    assert rule in _ids(text, broad=True)


def test_dimension_is_full_weight_but_never_corroborates() -> None:
    assert Dimension.exposition_tropes not in WEAK_DIMENSIONS
    assert Dimension.exposition_tropes not in CORROBORATING_DIMENSIONS


def test_academic_and_technical_profiles_boost_it() -> None:
    for profile in ("academic", "technical"):
        assert profile_multipliers(profile)[Dimension.exposition_tropes] > 1.0
        assert profile_multipliers(profile)[Dimension.metadiscourse] < 1.0


def test_quoted_example_is_not_charged() -> None:
    text = 'The checklist warns against headings such as "Four facts stand out" in a survey.'
    assert "EXPO_COUNTED_PACKAGE" not in _ids(text)


def test_dimension_scores_on_dense_exposition() -> None:
    text = (
        "Ridge regression is often introduced as a repair for collinearity. That description is "
        "incomplete. Four facts stand out. The argument in one sentence: shrinkage trades bias "
        "for variance. We ask how much the penalty buys. That is not an omission."
    )
    report = scan_text(text)
    assert report.dimensions.exposition_tropes > 0.5
