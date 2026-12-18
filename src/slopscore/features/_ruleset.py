"""Shared loader for YAML regex rulesets (formulaic patterns, prompt residue)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import regex as re
import yaml

from slopscore.config import data_path
from slopscore.document import Document
from slopscore.features.base import SEVERITY_WEIGHT
from slopscore.models import Evidence, Severity

__all__ = [
    "CLAUSE_START",
    "CLAUSE_START_TOKEN",
    "DEFAULT_FLAGS",
    "SEVERITY_WEIGHT",
    "Rule",
    "apply_density_gates",
    "compile_rule_pattern",
    "expand_pattern",
    "find_matches",
    "load_rules",
    "load_rules_from_directory",
]

# The start of a clause, for metadiscourse rules and markers that must only match a sentence
# opener ("To be clear,", "As noted above,"). Written ONCE here and spliced into YAML wherever a
# pattern says ``{CLAUSE_START}``, because every hand-copied version was wrong in its own way:
#
# * ``^`` is a LINE anchor under the ``re.MULTILINE`` these rules compile with, so it matched
#   mid-sentence on hard-wrapped prose (code comments, commit messages, plain-text files).
# * ``(?<=[.!?]\s)`` allowed exactly one whitespace character, so a boundary written ``. \n``
#   never anchored, and neither did a sentence after a closing quote (``"no." To be clear,``).
# * ``(?<=\n\n)`` disagreed with the segmenter's ``\n[ \t]*\n`` about what a paragraph is.
#
# It accepts the start of the text, a blank line, terminal punctuation followed by any closers
# and whitespace, and the end of one or more HTML comments that themselves follow one of those
# boundaries. The last is what ``ingest/markdown.py`` leaves in front of a paragraph carrying
# suppression comments, which it joins with single newlines; a comment may also span lines. A
# comment that interrupts a wrapped sentence does not start a clause.
#
# It refuses a line break after a bare word, which is what a hard wrap looks like. That has a
# cost, accepted on purpose: a clause after an unpunctuated heading line ("Conclusion\nTo be
# clear,") or after a colon or semicolon is not anchored. Every one of those misses is a false
# negative, and this tool prefers false negatives to accusations.
#
# NOT used by the clause-initial rules that shipped before v0.14 (FORMULAIC_IN_CONCLUSION,
# FORMULAIC_THAT_SAID, FORMULAIC_SIMPLY_PUT, WEASEL_CERTAINTY_OPENER, CANDOR_ADVERB_PARENTHETICAL,
# PARALLEL_X_NOT_Y). Moving them onto it changed their findings on flat prose, so they keep their
# 0.13.0 anchors, including the ``^`` that can fire mid-sentence on hard-wrapped text. Changing
# that is a calibration decision for a later release, not a fix to ship with this one.
#
# Variable-width lookbehind is a ``regex`` module feature; ``re`` would refuse this pattern.
CLAUSE_START = (
    r"""(?:(?<=\A\s*)|(?<=\n\s*\n\s*)|(?<=[.!?]["')\]]*\s+)"""
    r"""|(?<=(?:\A|\n\s*\n|[.!?]["')\]]*)\s*(?:<!--(?:(?!-->)[\s\S])*-->\s*)+))"""
)
CLAUSE_START_TOKEN = "{CLAUSE_START}"
DEFAULT_FLAGS = re.IGNORECASE | re.MULTILINE


def expand_pattern(pattern: str) -> str:
    """Splice the shared anchor into a YAML pattern before compiling it."""
    return pattern.replace(CLAUSE_START_TOKEN, CLAUSE_START)


def compile_rule_pattern(pattern: str, flags: int = DEFAULT_FLAGS) -> re.Pattern[str]:
    """Compile a pattern read from YAML. Every YAML loader goes through this.

    The ``regex`` module compiles an unexpanded ``{CLAUSE_START}`` without complaint, as a
    literal that never matches prose, so a loader that compiled patterns itself would silently
    disable any rule using the token.
    """
    return re.compile(expand_pattern(pattern), flags)


@dataclass(frozen=True)
class Rule:
    rule_id: str
    severity: Severity
    pattern: re.Pattern[str]
    explanation: str
    source: str = ""  # optional citation (e.g. "Kobak 2025"), for the model card
    # Density gate (v0.18). A gated rule's hits count only when the document holds at least
    # ``min_count`` of them AND at least ``min_per_1000`` per 1,000 words; below that, every hit
    # is dropped. For constructions that are ordinary English once and a tell when dense.
    min_count: int = 0
    min_per_1000: float = 0.0
    # Rules that already charge this construction. A hit inside one of their spans is not
    # emitted again, but still counts toward the gate: the gate measures the document.
    defer_to: frozenset[str] = frozenset()
    # Skip matches inside double quotes for this rule alone, as ``find_matches(skip_quoted=True)``
    # does for a whole pack: a quoted example is under discussion, not in use.
    skip_quoted: bool = False

    @property
    def gated(self) -> bool:
        return self.min_count > 0 or self.min_per_1000 > 0


def _rules_from_yaml(raw: dict[str, Any]) -> list[Rule]:
    rules = []
    for entry in raw.get("rules", []) or []:
        rules.append(
            Rule(
                rule_id=entry["rule_id"],
                severity=Severity(entry.get("severity", "low")),
                pattern=compile_rule_pattern(entry["pattern"]),
                explanation=entry["explanation"],
                source=entry.get("source", ""),
                min_count=int(entry.get("min_count", 0)),
                min_per_1000=float(entry.get("min_per_1000", 0.0)),
                defer_to=frozenset(entry.get("defer_to", []) or []),
                skip_quoted=bool(entry.get("skip_quoted", False)),
            )
        )
    return rules


def load_rules(*parts: str) -> list[Rule]:
    with data_path(*parts).open(encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)
    return _rules_from_yaml(raw)


def load_rules_from_directory(*parts: str) -> list[Rule]:
    """Merge every ``*.yaml`` rule file under a packaged ``data/`` subdirectory.

    Lets a growing rule pack be split into small, themed files (the way Vale/proselint
    organize styles) without changing the loading feature.
    """
    directory = data_path(*parts)
    rules: list[Rule] = []
    for entry in sorted(directory.iterdir(), key=lambda p: p.name):
        if entry.name.endswith(".yaml"):
            with entry.open(encoding="utf-8") as fh:
                rules.extend(_rules_from_yaml(yaml.safe_load(fh)))
    return rules


def find_matches(doc: Document, rules: list[Rule], *, skip_quoted: bool = False) -> list[Evidence]:
    """Run every rule over the cleaned text. With ``skip_quoted``, matches that fall wholly inside
    a quotation are dropped: they are someone else's words, not the author's.

    Gated rules (``Rule.gated``) are then held to their density gate, so a feature that returns
    these spans already obeys it. A feature that loads a gated rule must also re-apply the gate
    to the spans that survive filtering (``apply_density_gates`` from ``prune_spans`` and
    ``score_spans``); ``tests/test_density_gate.py`` checks that every such feature does.
    """
    from slopscore.normalize.quotes import inside_quotes

    spans: list[Evidence] = []
    for rule in rules:
        for m in rule.pattern.finditer(doc.cleaned_text):
            if (skip_quoted or rule.skip_quoted) and inside_quotes(doc.quoted, m.start(), m.end()):
                continue
            spans.append(
                doc.evidence(
                    rule_id=rule.rule_id,
                    severity=rule.severity,
                    clean_start=m.start(),
                    clean_end=m.end(),
                    explanation=rule.explanation,
                )
            )
    for rule in rules:
        if not rule.defer_to:
            continue
        owners = [s for s in spans if s.rule_id in rule.defer_to]
        spans = [
            s
            for s in spans
            if s.rule_id != rule.rule_id
            or not any(o.start_char <= s.start_char and s.end_char <= o.end_char for o in owners)
        ]
    return apply_density_gates(doc, rules, spans)


def apply_density_gates(doc: Document, rules: list[Rule], spans: list[Evidence]) -> list[Evidence]:
    """Drop every hit of a gated rule whose document-wide count is under its gate.

    The count is the rule's own surviving hits plus its pattern's matches inside the surviving
    spans of the rules it defers to. A construction therefore counts only while some finding for
    it survives, so disabling or suppressing hits takes the rest below the gate with them and
    the evidence and the points leave together. Idempotent; spans of ungated rules pass through.
    """
    drop: set[str] = set()
    words = max(doc.word_count, 1)
    for rule in rules:
        if not rule.gated:
            continue
        count = sum(1 for s in spans if s.rule_id == rule.rule_id)
        if count == 0:
            continue
        count += sum(len(rule.pattern.findall(s.span)) for s in spans if s.rule_id in rule.defer_to)
        if count < rule.min_count or 1000.0 * count / words < rule.min_per_1000:
            drop.add(rule.rule_id)
    if not drop:
        return spans
    return [s for s in spans if s.rule_id not in drop]
