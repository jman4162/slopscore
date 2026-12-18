"""Coverage and the "few rules matched" note (v0.18): facts beside the score, never in it."""

from __future__ import annotations

from pathlib import Path

from slopscore import scan_path, scan_text
from slopscore.report.markdown import to_markdown
from slopscore.report.notes import coverage_notes, summary_line

_ROW = "| Row | The depot keeps spare chains and tyres on the north shelf for the van |"
_PARA = "The mechanics check every bike at the dock on Tuesday morning before the first van."
# Distinct paragraphs, so the redundancy rules stay quiet on a long clean document.
_CLEAN = [
    "The north depot opens at six, and Ana Ruiz opens the parts room at half past.",
    "Our van left at 7:10 on Monday with 14 chains, 9 tyres and a box of brake pads.",
    "Dock 31 on Pike Street was empty for 26 hours last week because its sensor failed.",
    "Tomas replaced that sensor on Thursday; the dock has reported correctly since then.",
    "In March riders took 41,800 trips, about 6% more than in February.",
    "Two mechanics retire in June, and the city has approved one new hire for July.",
    "The south depot still counts stock on paper, which takes Lena two hours a week.",
    "We bought the shelving from a local firm for $3,200 and installed it ourselves.",
    "Most flat tyres come from the three docks near the stadium after evening games.",
    "Volunteers from the cycling club counted docks on two Sundays in April.",
    "The vendor shipped the wrong brake cables in May and sent the right ones a week later.",
    "Kim wrote the training notes, and Raj checked them against the new stock screen.",
    "The van's odometer read 88,412 miles at the last service in October.",
    "Weekend shifts start at eight, an hour later than weekdays, at both depots.",
    "Rain kept ridership low for most of November, so we moved repairs indoors.",
    "Each dock has a number painted on its base, and riders quote it when they call.",
    "We keep the old forms in a drawer at the north depot until the audit in January.",
    "The bike with frame number 5521 has been in for repair four times this year.",
    "Pike Street and Fifth Avenue share one charging cabinet, which trips in heat waves.",
    "A new lock design arrives in spring, and the vendor will train two of us on it.",
    "Our phone line takes about 30 calls a day, half of them about stuck locks.",
    "The audit in January will compare the paper counts with the stock screen totals.",
]


def _md(tmp_path: Path, rows: int, paras: int, quote: str = "") -> Path:
    lines = ["# Plan", ""]
    if rows:
        lines += ["| Item | Detail |", "| --- | --- |"] + [_ROW] * rows + [""]
    lines += [quote, ""] if quote else []
    for i in range(paras):
        lines += [_CLEAN[i % len(_CLEAN)], ""]
    path = tmp_path / "plan.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def test_table_and_quote_words_are_counted_as_skipped(tmp_path: Path) -> None:
    report = scan_path(_md(tmp_path, 2, 3, quote="> A quoted line of five."))
    # 2 header words, 2 rows of 15 cell words, 5 quoted words.
    assert report.input.skipped_words == 2 + 2 * 15 + 5
    scored = report.input.word_count
    assert report.input.coverage == round(scored / (scored + 37), 4)


def test_code_blocks_are_not_prose(tmp_path: Path) -> None:
    path = tmp_path / "code.md"
    path.write_text("# Title\n\n" + _PARA + "\n\n```\nx = 1\ny = 2\n```\n", encoding="utf-8")
    report = scan_path(path)
    assert report.input.skipped_words == 0
    assert report.input.coverage == 1.0


def test_plain_text_has_full_coverage() -> None:
    report = scan_text(_PARA)
    assert report.input.skipped_words == 0
    assert report.input.coverage == 1.0


def test_low_coverage_note(tmp_path: Path) -> None:
    report = scan_path(_md(tmp_path, 40, 5))
    assert report.input.coverage < 0.70
    notes = coverage_notes(report)
    assert any(n.startswith("Low coverage:") for n in notes)
    assert "Low coverage:" in to_markdown(report)


def test_few_rules_note_on_a_clean_long_document(tmp_path: Path) -> None:
    report = scan_path(_md(tmp_path, 0, 22))
    assert report.input.word_count >= 300
    assert len(report.findings) == 0
    assert any(n.startswith("Few rules matched:") for n in coverage_notes(report))
    assert summary_line(report) == "0 findings · coverage 100%"


def test_no_few_rules_note_on_short_text() -> None:
    assert coverage_notes(scan_text(_PARA)) == []


def test_notes_do_not_change_the_score(tmp_path: Path) -> None:
    with_table = scan_path(_md(tmp_path, 40, 22))
    without = scan_path(_md(tmp_path, 0, 22))
    assert with_table.score.slop_score == without.score.slop_score
