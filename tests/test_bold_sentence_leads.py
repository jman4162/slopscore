"""Paragraphs that open on a bold sentence (v0.18): STRUCTURE_BOLD_SENTENCE_LEADS."""

from __future__ import annotations

from pathlib import Path

from slopscore import scan_path
from slopscore.models import Report, Severity

RULE = "STRUCTURE_BOLD_SENTENCE_LEADS"

_LEADS = [
    ("Every dock needs a named owner.", "Today nobody owns a broken dock, so it sits empty."),
    ("Repairs wait on paperwork.", "A mechanic files three forms before a spare part leaves."),
    ("The van runs half empty.", "Routes were drawn in 2019 and stayed the same since then."),
    ("Riders notice empty docks first.", "Empty docks draw four times the complaints of flats."),
    ("Spare parts live in two places.", "The north and south depots keep separate stock counts."),
    ("We fix the count before the route.", "A single stock list goes live in March this year."),
    ("Training takes one afternoon.", "Each mechanic spends three hours with the stock screen."),
    ("The budget stays flat this year.", "The stock list uses the licence we already pay for."),
    ("Success means fewer empty docks.", "We will count empty-dock hours each week from April."),
    ("The old forms go away in June.", "Mechanics will request parts from the stock screen."),
]
_PLAIN = [
    "The depot manager answers questions about this plan by email during the week.",
    "Mechanics who work weekend shifts will get the same training on a Saturday.",
    "The city transport office receives a copy of the monthly empty-dock report.",
    "Vendors keep the existing delivery days, and the loading bay stays where it is.",
    "Volunteers who count docks on Sundays will use the same form as the mechanics.",
    "The south depot closes for two days in May while the shelving is replaced.",
    "Each depot posts the new opening hours on its door one week before the change.",
]


def _doc(leads: int, plain: int, *, bullet: bool = False) -> str:
    lines = ["# Bike-share depot plan", ""]
    for lead, body in _LEADS[:leads]:
        lines += [f"{'- ' if bullet else ''}**{lead}** {body}", ""]
    lines += [p + "\n" for p in _PLAIN[:plain]]
    return "\n".join(lines)


def _scan(tmp_path: Path, text: str) -> Report:
    path = tmp_path / "plan.md"
    path.write_text(text, encoding="utf-8")
    return scan_path(path)


def _leads(report: Report) -> list[tuple[str, Severity]]:
    found = [e for e in report.evidence if e.rule_id == RULE]
    for e in found:
        assert report.original_text[e.start_char : e.end_char] == e.span
    return [(e.span, e.severity) for e in found]


def test_fires_medium_when_most_paragraphs_open_bold(tmp_path: Path) -> None:
    found = _leads(_scan(tmp_path, _doc(10, 2)))
    assert [span for span, _ in found] == [lead for lead, _ in _LEADS]
    assert {sev for _, sev in found} == {Severity.medium}


def test_fires_low_between_the_thresholds(tmp_path: Path) -> None:
    found = _leads(_scan(tmp_path, _doc(5, 7)))  # 5 of 12 paragraphs
    assert len(found) == 5
    assert {sev for _, sev in found} == {Severity.low}


def test_quiet_under_the_ratio(tmp_path: Path) -> None:
    assert _leads(_scan(tmp_path, _doc(3, 7))) == []  # 3 of 10


def test_quiet_on_short_documents(tmp_path: Path) -> None:
    assert _leads(_scan(tmp_path, _doc(8, 0))) == []  # fewer than 10 paragraphs


def test_list_items_do_not_count(tmp_path: Path) -> None:
    assert _leads(_scan(tmp_path, _doc(10, 2, bullet=True))) == []


def test_labelled_reference_page_stays_quiet(tmp_path: Path) -> None:
    # The shape of docs/unscored-patterns.md: every paragraph opens on a bold label.
    entries = []
    for i in range(4):
        entries += [
            f"## Pattern {i}",
            "",
            f"**Example.** A paragraph that shows the pattern in use, number {i}.",
            "",
            "**Why it is not scored.** The same shape is common in careful human writing.",
            "",
            "**How to check.** Read each paragraph and ask what fact it adds to the page.",
            "",
        ]
    assert _leads(_scan(tmp_path, "\n".join(entries))) == []


def test_offsets_survive_a_control_comment(tmp_path: Path) -> None:
    text = _doc(10, 2).replace(
        "**Repairs wait", "<!-- slopscore-disable-next-line PARALLEL_X_NOT_Y -->\n**Repairs wait"
    )
    found = _leads(_scan(tmp_path, text))
    assert "Repairs wait on paperwork." in [span for span, _ in found]


def test_suppressing_most_leads_removes_the_rest(tmp_path: Path) -> None:
    text = _doc(10, 2)
    text = text.replace("**Every dock", f"<!-- slopscore-disable {RULE} -->\n**Every dock")
    text = text.replace("**Training takes", f"<!-- slopscore-enable {RULE} -->\n**Training takes")
    # Six leads are suppressed; the four left are 4 of 12, under the 0.35 gate.
    assert _leads(_scan(tmp_path, text)) == []
