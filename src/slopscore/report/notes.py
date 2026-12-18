"""How much of a document the score rests on (v0.18).

A score of 8 reads as "checked and clean", but with no findings it only means the rules matched
nothing, and a Markdown document can hold most of its prose in tables the scorer never reads.
Every report format prints the findings count and the coverage next to the score, and these two
notes when the numbers are thin. They never change the score.
"""

from __future__ import annotations

from slopscore.models import Label, Report

LOW_COVERAGE = 0.70
FEW_FINDINGS_PER_1000 = 0.5
# Below 300 words abstention already qualifies the score.
FEW_FINDINGS_MIN_WORDS = 300


def summary_line(report: Report) -> str:
    """'3 findings · coverage 77%', for the header of every format."""
    n = len(report.findings)
    return f"{n} finding{'' if n == 1 else 's'} · coverage {report.input.coverage:.0%}"


def coverage_notes(report: Report) -> list[str]:
    notes: list[str] = []
    meta = report.input
    if meta.coverage < LOW_COVERAGE:
        notes.append(
            f"Low coverage: {meta.coverage:.0%} of the prose words were scored. Table cells and "
            "blockquotes are not read, so the score describes only the rest."
        )
    n = len(report.findings)
    if (
        report.score.label is Label.low
        and meta.word_count >= FEW_FINDINGS_MIN_WORDS
        and 1000 * n / meta.word_count < FEW_FINDINGS_PER_1000
    ):
        notes.append(
            f"Few rules matched: {n} finding{'' if n == 1 else 's'} in {meta.word_count} words. "
            "A low score here means the rules found little to flag. It does not mean the "
            "document is ready."
        )
    return notes
