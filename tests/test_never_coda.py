"""The "X, never Y" participle coda (v0.17.1): PARALLEL_X_NEVER_Y."""

from __future__ import annotations

import pytest

from slopscore import scan_text

RULE = "PARALLEL_X_NEVER_Y"


def _spans(text: str) -> list[str]:
    report = scan_text(text)
    hits = [e for e in report.evidence if e.rule_id == RULE]
    for e in hits:
        assert report.original_text[e.start_char : e.end_char] == e.span
    return [e.span for e in hits]


@pytest.mark.parametrize(
    ("text", "span"),
    [
        ("We ran two survey waves with separate instruments, never pooled.", "never pooled"),
        ("Pre-1929 essays (reported separately, never pooled) come last.", "never pooled"),
        ("Anything unread is listed, never guessed.", "never guessed"),
        ("Worker secrets can only be written, never read back.", "never read"),
        ("Held-out data (subjective labels, never used for training).", "never used"),
        ("The two tracks — never pooled — are scored apart.", "never pooled"),
        ("The two tracks -- never pooled -- are scored apart.", "never pooled"),
        ("They are reported separately, never pooled.", "never pooled"),
        ("They have been reported separately, never pooled.", "never pooled"),
        ("The two tracks - never pooled - are scored apart.", "never pooled"),
        ("The draft was kept, never pooled - see the attached note.", "never pooled"),
        ("Backup alias, never published", "never published"),
        ("Each roll is brewed upright, never inverted, and fits the brewer.", "never inverted"),
    ],
)
def test_coda_fires(text: str, span: str) -> None:
    assert _spans(text) == [span]


@pytest.mark.parametrize(
    "text",
    [
        # Coordinated finite verb: the comma is not directly before "never".
        "It gave the same answer three times, and never explained its evidence.",
        # Relative clause: a subject and a verb, ordinary English.
        "The branch that was never pushed to GitHub was deleted.",
        "We report two tracks that are never pooled.",
        # A series of negations or an always/never maxim.
        "He never smiled, never laughed.",
        "The old man never smiled, rarely spoke, never laughed.",
        "Always measure twice, never cut corners.",
        # Fiction's finite-verb asyndeton, including dialogue, a colon, the perfect tense, an
        # abbreviation, and a long clause.
        "He worked hard, never complained.",
        "I nodded, never looked back.",
        "She waited by the door, never asked why.",
        '"I waited, never asked why," she said.',
        'She shrugged. "I waited, never asked why."',
        "It was simple: he worked hard, never complained.",
        "(He worked hard, never complained.)",
        "Dad was steady.\u2019\u201d He worked hard, never complained.",
        "He had lived there forty years, never complained.",
        "They have stayed loyal, never wavered.",
        "He worked at Acme Inc. for forty years, never complained.",
        "He worked for Dr. Jones for forty years, never complained.",
        "He worked the fields every summer from dawn until well past dusk, season after season, "
        "on the same stony hillside farm where his father lived, never complained.",
        # Intransitive pasts and adjectival forms, whatever the subject.
        "We worked hard, never complained.",
        "It worked well, never failed.",
        "My father worked hard, never complained.",
        "Mr. Smith left, never returned.",
        "She was single, never married.",
        "Born in 1850, never married, he lived alone.",
        "She was curious, never bored.",
        "Restless, never satisfied.",
        "The kids were happy, never tired.",
        # A subject, a comma-closed aside, and the main verb.
        "The plan, however, never worked.",
        "The letter, of course, never arrived.",
        "My brother, sadly, never recovered.",
        "The bridge, built in 1890, never collapsed.",
        "Smith, a quiet man, never married.",
        "He, however, never noticed.",
        "The suspect, police said, never appeared in court.",
        # A participle takes no object; a base form ending in -ed is not a participle.
        "He left town, never told anyone.",
        "The report, however, never mentioned the cost.",
        "Skim it first, never read it aloud.",
        "Rotate keys often, never embed them in code.",
        "Back up the key, never shred it.",
        # Not a participle.
        "It was a never-ending stream of requests.",
        "Walk, never run in the halls.",
        "Sales are up, never been better.",
        "It arrives, never when you expect it.",
        "Keep it simple, never need a manual.",
        # The clause runs on past three words.
        "The plan was discussed, never written down in any detail at all.",
    ],
)
def test_coda_stays_quiet(text: str) -> None:
    assert _spans(text) == []


@pytest.mark.parametrize(
    "flat",
    [
        "We kept the two survey waves with separate instruments, never pooled.",
        "The plan was discussed, never written down in any detail at all.",
        "He worked hard on the farm all year, never complained about it.",
        "They have been reported separately, never pooled.",
        "The draft was kept, never pooled - see the attached note here.",
        "The two tracks -- never pooled -- are scored apart.",
        "The suspect, police said, never appeared in court.",
    ],
)
@pytest.mark.parametrize("brk", ["\n", "\n  "])
def test_wrapping_does_not_change_the_result(flat: str, brk: str) -> None:
    words = flat.split(" ")
    expected = len(_spans(flat))
    for i in range(1, len(words)):
        wrapped = " ".join(words[:i]) + brk + " ".join(words[i:])
        assert len(_spans(wrapped)) == expected, wrapped


def test_list_item_end_is_a_clause_end() -> None:
    assert _spans("- Backup alias, never published\n- Second item") == ["never published"]
    assert _spans("Backup alias, never published\nanywhere a crawler could reach today.") == []
