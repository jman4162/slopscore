"""slopscore command-line interface."""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

import typer
from rich.console import Console
from rich.markup import escape

from slopscore.config import Scorer, Strictness
from slopscore.core import SlopScorer
from slopscore.ingest import looks_like_url
from slopscore.ingest.batch import iter_paths
from slopscore.ingest.code import CODE_SUFFIXES as _CODE_SUFFIXES
from slopscore.ingest.latex import LATEX_SUFFIXES as _LATEX_SUFFIXES
from slopscore.ingest.website import WebExtraNotInstalled
from slopscore.models import Report
from slopscore.report import render_batch, render_console, to_json, to_markdown, to_sarif
from slopscore.report.batch import build_batch_report
from slopscore.report.gate import failure_reasons
from slopscore.scoring.model import ModelNotTrained
from slopscore.scoring.profiles import KNOWN_PROFILES

app = typer.Typer(
    help="Transparent AI-slop writing-pattern analysis. Detects slop patterns, not authorship.",
    no_args_is_help=True,
    add_completion=False,
)
console = Console()
err_console = Console(stderr=True)


class OutputFormat(StrEnum):
    console = "console"
    json = "json"
    markdown = "markdown"
    sarif = "sarif"
    html = "html"


class FailOn(StrEnum):
    none = "none"
    low = "low"
    medium = "medium"
    high = "high"


def _render_single(report: Report, fmt: OutputFormat) -> str | None:
    """Return serialized text for non-console formats, or None for console (rendered directly)."""
    import json as _json

    if fmt is OutputFormat.json:
        return to_json(report)
    if fmt is OutputFormat.markdown:
        return to_markdown(report)
    if fmt is OutputFormat.sarif:
        return _json.dumps(to_sarif(report), indent=2)
    if fmt is OutputFormat.html:
        from slopscore.report.html import ReportExtraNotInstalled, to_html

        try:
            return to_html(report)
        except ReportExtraNotInstalled as exc:
            err_console.print(f"[yellow]{escape(str(exc))}[/yellow]")
            raise typer.Exit(code=3) from exc
    return None


@app.command()
def scan(
    targets: list[str] = typer.Argument(
        ..., help="One or more files, a directory, a URL, or '-' for stdin."
    ),
    profile: str | None = typer.Option(
        None, "--profile", "-p", help=f"One of: {', '.join(KNOWN_PROFILES)}."
    ),
    strictness: Strictness | None = typer.Option(None, "--strictness", "-s"),
    fmt: OutputFormat = typer.Option(OutputFormat.console, "--format", "-f"),
    json_path: str | None = typer.Option(
        None, "--json-path", help="JSONPath for JSON input, e.g. $.article.body"
    ),
    baseline: str | None = typer.Option(
        None, "--baseline", "-b", help="Compare against a personal baseline from `calibrate`."
    ),
    scorer: Scorer | None = typer.Option(
        None,
        "--scorer",
        help="Scoring engine: rules (default) or ml (research-only learned model: ignores "
        "--strictness and --profile, no breakdown, trained on a 128-row snapshot).",
    ),
    config: Path | None = typer.Option(
        None, "--config", help="Explicit config file (else auto-discovered)."
    ),
    detector: str | None = typer.Option(
        None, "--detector", help="Optional authorship adapter ('reference'); reported separately."
    ),
    recursive: bool = typer.Option(False, "--recursive", "-r", help="Recurse into a directory."),
    diff: str | None = typer.Option(
        None, "--diff", help="Scan only files changed vs a git ref (e.g. origin/main)."
    ),
    fail_on: FailOn | None = typer.Option(
        None,
        "--fail-on",
        help="Exit 1 if any finding reaches this severity (config `fail_on`; default none).",
    ),
    fail_on_score: float | None = typer.Option(
        None,
        "--fail-on-score",
        min=0.0,
        max=100.0,
        help="Exit 1 if any non-abstained document scores at or above this (config "
        "`score_threshold`).",
    ),
    include: list[str] | None = typer.Option(
        None, "--include", help="Only scan files matching this glob (repeatable)."
    ),
    exclude: list[str] | None = typer.Option(
        None,
        "--exclude",
        help="Skip files/directories matching this glob or name (repeatable; replaces the "
        "default excludes such as node_modules, .venv, build).",
    ),
    baseline_file: Path | None = typer.Option(
        None, "--baseline-file", help="A findings baseline from `slopscore-lint baseline`."
    ),
    fail_on_new: bool = typer.Option(
        False, "--fail-on-new", help="With --baseline-file: exit 1 only on findings not in it."
    ),
    suggest: bool = typer.Option(False, "--suggest", help="Include rewrite suggestions."),
    broad: bool = typer.Option(
        False,
        "--broad",
        help="Enable the broad rule tier on every pack that has one (higher FPR; off by default).",
    ),
    by_paragraph: bool = typer.Option(
        False, "--by-paragraph", help="Also score each paragraph (surfaces a sloppy section)."
    ),
    output: Path | None = typer.Option(None, "--output", "-o", help="Write report to a file."),
) -> None:
    """Scan a file, directory, URL, or stdin for AI-slop writing patterns."""
    from slopscore.config_file import discover_config, load_config, resolve_settings

    if fail_on_new and baseline_file is None:
        # Without a baseline there is nothing to compare against; silently exiting 0 (the old
        # behaviour) made a mistyped CI invocation a permanently green gate.
        raise typer.BadParameter(
            "--fail-on-new requires --baseline-file.", param_hint="--fail-on-new"
        )
    file_cfg = load_config(config) if config else discover_config()[0]
    try:
        settings = resolve_settings(
            file_cfg,
            profile=profile,
            strictness=strictness.value if strictness else None,
            scorer=scorer.value if scorer else None,
            suggest=suggest or None,
            broad=broad or None,
            fail_on=fail_on.value if fail_on else None,
            score_threshold=fail_on_score,
            include=include,
            exclude=exclude,
        )
    except ValueError as exc:
        err_console.print(f"[red]Invalid configuration:[/red] {exc}")
        raise typer.Exit(code=2) from exc
    det = None
    if detector is not None:
        if detector != "reference":
            err_console.print(
                f"[red]Unknown detector '{detector}'. slopscore bundles only 'reference' "
                "(a no-op); plug in your own via the Python API.[/red]"
            )
            raise typer.Exit(code=2)
        from slopscore.detectors.base import ReferenceDetector

        det = ReferenceDetector()
    try:
        engine = SlopScorer(baseline=baseline, settings=settings, detector=det)
    except FileNotFoundError as exc:
        err_console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=2) from exc

    paths = _resolve_batch_paths(
        targets,
        recursive=recursive,
        diff=diff,
        include=settings.include,
        exclude=settings.exclude,
    )
    try:
        if paths is not None:
            reports = []
            for p in paths:
                try:
                    reports.append(engine.scan_file(p))
                except UnicodeDecodeError:
                    err_console.print(f"[yellow]Skipping {p}: not valid UTF-8 text.[/yellow]")
            _emit_batch(reports, settings.profile, settings.strictness.value, fmt, output)
        else:
            report = _scan_single(engine, targets[0], json_path)
            _emit_single(report, fmt, output)
            if by_paragraph and fmt is OutputFormat.console:
                _emit_by_paragraph(engine, report)
            reports = [report]
    except WebExtraNotInstalled as exc:
        # escape() keeps the literal "[web]" in the hint from being parsed as Rich markup.
        err_console.print(f"[yellow]{escape(str(exc))}[/yellow]")
        raise typer.Exit(code=3) from exc
    except ModelNotTrained as exc:
        err_console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=3) from exc

    known: set[str] | None = None
    if baseline_file is not None and fail_on_new:
        from pydantic import ValidationError

        from slopscore.report.baseline import BaselineFile

        try:
            known = BaselineFile.model_validate_json(baseline_file.read_text("utf-8")).as_set()
        except (OSError, ValueError, ValidationError) as exc:
            err_console.print(f"[red]Could not read baseline file {baseline_file}:[/red] {exc}")
            raise typer.Exit(code=2) from exc
    reasons = failure_reasons(
        reports,
        fail_on=settings.fail_on,
        score_threshold=settings.score_threshold,
        baseline=known,
    )
    if reasons:
        for reason in reasons:
            err_console.print(f"[red]{escape(reason)}[/red]")
        raise typer.Exit(code=1)


_SCANNABLE_SUFFIXES = (
    {".txt", ".md", ".markdown", ".rst", ".json"} | _CODE_SUFFIXES | _LATEX_SUFFIXES
)


def _resolve_batch_paths(
    targets: list[str],
    *,
    recursive: bool,
    diff: str | None,
    include: tuple[str, ...] = (),
    exclude: tuple[str, ...] = (),
) -> list[Path] | None:
    """Return a file list for batch mode, or None for single-target (file/url/stdin)."""
    if diff is not None:
        import os
        import subprocess

        try:
            root = subprocess.run(
                ["git", "rev-parse", "--show-toplevel"],
                capture_output=True,
                text=True,
                check=True,
            ).stdout.strip()
            out = subprocess.run(
                ["git", "diff", "--name-only", diff],
                capture_output=True,
                text=True,
                check=True,
            ).stdout
        except (subprocess.CalledProcessError, FileNotFoundError) as exc:
            # Exit 2 (usage), not 1: exit 1 means "findings reached --fail-on", and CI must be
            # able to tell a bad ref from bad prose.
            detail = (getattr(exc, "stderr", "") or str(exc)).strip()
            err_console.print(f"[red]git diff against {diff!r} failed:[/red] {detail}")
            raise typer.Exit(code=2) from exc
        # git prints repo-root-relative paths; re-anchor them on the cwd so a scan from a
        # subdirectory finds them, but keep them relative so baseline fingerprints are stable.
        return [
            Path(os.path.relpath(Path(root, line)))
            for line in out.splitlines()
            if Path(line).suffix.lower() in _SCANNABLE_SUFFIXES
        ]
    if len(targets) > 1:
        # A directory among several targets is walked like a lone directory target; it used to be
        # opened as a file and crash with IsADirectoryError.
        paths: list[Path] = []
        for t in targets:
            p = Path(t)
            if p.is_dir():
                paths.extend(iter_paths(t, recursive=recursive, include=include, exclude=exclude))
            else:
                paths.append(p)
        return paths
    target = targets[0]
    if target != "-" and not looks_like_url(target) and Path(target).is_dir():
        return list(iter_paths(target, recursive=recursive, include=include, exclude=exclude))
    return None


def _scan_single(scorer: SlopScorer, target: str, json_path: str | None) -> Report:
    if target == "-":
        return scorer.scan_text(typer.get_text_stream("stdin").read(), source="<stdin>")
    if looks_like_url(target):
        return scorer.scan_url(target)
    path = Path(target)
    if not path.exists():
        err_console.print(f"[red]No such file:[/red] {target}")
        raise typer.Exit(code=2)
    return scorer.scan_file(path, json_path=json_path)


def _write_text(path: Path, text: str) -> None:
    """Write a report/output file, creating missing parent directories first."""
    if path.parent and not path.parent.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _emit_by_paragraph(engine: SlopScorer, report: Report) -> None:
    """Score each paragraph of the analyzed prose and print them worst-first.

    A long document can hide a sloppy section behind a clean average; this surfaces it. Paragraphs
    are scored independently (short ones abstain, as usual), so this is a triage view, not a label.
    """
    import re as _re

    paras = [p.strip() for p in _re.split(r"\n\s*\n", report.original_text) if p.strip()]
    if len(paras) < 2:
        return
    scored = sorted(
        ((engine.scan_text(p).score.slop_score, p) for p in paras),
        key=lambda t: t[0],
        reverse=True,
    )
    console.print("\n[bold]By paragraph[/bold] [dim](worst first; short paragraphs abstain)[/dim]")
    for score, para in scored:
        snippet = para[:90].replace("\n", " ") + ("…" if len(para) > 90 else "")
        console.print(f"  [{_sev_style_for_score(score)}]{score:5.1f}[/]  {snippet}")


def _sev_style_for_score(score: float) -> str:
    if score >= 75:
        return "red"
    if score >= 50:
        return "yellow"
    return "green"


def _emit_single(report: Report, fmt: OutputFormat, output: Path | None) -> None:
    rendered = _render_single(report, fmt)
    if rendered is None:  # console
        if output is not None:
            _write_text(output, f"SlopScore: {report.score.slop_score}\n")
        else:
            render_console(report, console)
        return
    if output is not None:
        _write_text(output, rendered)
        console.print(f"[dim]wrote {fmt.value} report to {output}[/dim]")
    elif fmt is OutputFormat.json or fmt is OutputFormat.sarif:
        console.print_json(rendered)
    else:
        console.print(rendered)


def _emit_batch(
    reports: list[Report], profile: str, strictness: str, fmt: OutputFormat, output: Path | None
) -> None:
    import json as _json

    if fmt is OutputFormat.sarif:
        text = _json.dumps(to_sarif(reports), indent=2)
    elif fmt is OutputFormat.json:
        text = build_batch_report(reports, profile, strictness).to_json()
    else:
        text = None  # console summary

    if text is None:
        render_batch(build_batch_report(reports, profile, strictness), console)
    elif output is not None:
        _write_text(output, text)
        console.print(f"[dim]wrote {fmt.value} report for {len(reports)} files to {output}[/dim]")
    else:
        console.print_json(text)


@app.command()
def calibrate(
    corpus: str = typer.Argument(..., help="Directory of your own writing to baseline against."),
    name: str = typer.Option(..., "--name", "-n", help="Name to save the baseline under."),
    profile: str = typer.Option("blog", "--profile", "-p"),
    recursive: bool = typer.Option(False, "--recursive", "-r"),
) -> None:
    """Build a personal baseline from your past writing, so scans flag deviations from *your*
    style rather than generic patterns. Use it later with `scan --baseline <name>`."""
    from slopscore.core import build_document
    from slopscore.ingest import from_path
    from slopscore.ingest.batch import iter_paths
    from slopscore.scoring.calibrate import build_profile, save_profile
    from slopscore.scoring.scorer import score_document

    root = Path(corpus)
    if not root.is_dir():
        err_console.print(f"[red]Not a directory:[/red] {corpus}")
        raise typer.Exit(code=2)

    settings = SlopScorer(profile=profile).settings
    per_doc = []
    total_words = 0
    for path in iter_paths(root, recursive=recursive):
        doc = build_document(from_path(path))
        if doc.word_count < 50:  # skip stubs; too short to characterize style
            continue
        report = score_document(doc, settings)
        per_doc.append(report.dimensions)
        total_words += doc.word_count

    if not per_doc:
        err_console.print("[red]No scannable documents (>=50 words) found.[/red]")
        raise typer.Exit(code=2)

    prof = build_profile(name, per_doc, total_words)
    saved = save_profile(prof)
    note = " (small corpus: robust median/MAD stats)" if prof.robust else ""
    if prof.n_docs < 10 or total_words < 5000:
        err_console.print(
            f"[yellow]Small corpus ({prof.n_docs} docs, {total_words} words): "
            "baseline will be noisy.[/yellow]"
        )
    console.print(
        f"Saved baseline [cyan]{name}[/cyan]: {prof.n_docs} docs, {total_words} words{note}\n"
        f"  -> {saved}\n  Use it with: slopscore-lint scan FILE --baseline {name}"
    )


@app.command(name="baseline")
def baseline_cmd(
    targets: list[str] = typer.Argument(..., help="Files or directories to baseline."),
    profile: str | None = typer.Option(None, "--profile", "-p"),
    recursive: bool = typer.Option(False, "--recursive", "-r"),
    output: Path = typer.Option(
        Path(".slopscore-baseline.json"), "--output", "-o", help="Where to write the baseline."
    ),
) -> None:
    """Record current findings as a baseline so future scans fail only on NEW findings."""
    from slopscore.config_file import discover_config, resolve_settings
    from slopscore.report.baseline import build_baseline

    try:
        settings = resolve_settings(discover_config()[0], profile=profile)
    except ValueError as exc:
        err_console.print(f"[red]Invalid configuration:[/red] {exc}")
        raise typer.Exit(code=2) from exc
    engine = SlopScorer(settings=settings)
    paths = _resolve_batch_paths(targets, recursive=recursive, diff=None)
    files = paths if paths is not None else [Path(targets[0])]
    reports = []
    for p in files:
        try:
            reports.append(engine.scan_file(p))
        except UnicodeDecodeError:
            err_console.print(f"[yellow]Skipping {p}: not valid UTF-8 text.[/yellow]")
    baseline = build_baseline(reports)
    _write_text(output, baseline.to_json())
    console.print(
        f"Wrote baseline ({len(baseline.fingerprints)} findings across {len(files)} files) "
        f"-> {output}\n  Use it with: "
        f"slopscore-lint scan ... --baseline-file {output} --fail-on-new"
    )


@app.command(name="config")
def config_cmd() -> None:
    """Show the effective configuration (merged from slopscore.toml / pyproject.toml + defaults)."""
    from slopscore.config_file import discover_config, resolve_settings

    file_cfg, source = discover_config()
    settings = resolve_settings(file_cfg)
    console.print(f"[bold]Config source:[/bold] {source or '(none — built-in defaults)'}")
    console.print_json(settings.model_dump_json(indent=2))


@app.command(name="eval")
def eval_cmd(
    dataset: Path | None = typer.Option(
        None, "--dataset", help="Labeled JSONL (text,label). Defaults to the committed seed set."
    ),
    profile: str = typer.Option("blog", "--profile", "-p"),
    output: Path | None = typer.Option(None, "--output", "-o", help="Write JSON metrics here."),
) -> None:
    """Evaluate both scorers (rules and ml) on a labeled set: TPR@FPR, PR-AUC, calibration, and
    per-subgroup false-positive rates. Reports honest numbers and the replace-if-wins decision."""
    import json as _json

    from slopscore.eval.datasets import load_jsonl, load_seed
    from slopscore.scoring.model import model_available

    try:
        from slopscore.eval.harness import evaluate, should_promote
    except ImportError as exc:  # scikit-learn lives in the [eval] extra
        err_console.print(
            "[yellow]The eval command needs the [eval] extra: "
            'pip install "slopscore-lint[eval]"[/yellow]'
        )
        raise typer.Exit(code=3) from exc

    rows = load_jsonl(dataset) if dataset else load_seed()
    results = {"rules": evaluate(rows, profile=profile, scorer="rules")}
    if model_available():
        results["ml"] = evaluate(rows, profile=profile, scorer="ml")

    for kind, res in results.items():
        m = res["metrics"]
        console.print(
            f"[bold]{kind}[/bold]  TPR@1%FPR {m['tpr_at_1fpr']:.3f}  "
            f"TPR@5%FPR {m['tpr_at_5fpr']:.3f}  PR-AUC {m['pr_auc']:.3f}  "
            f"ECE {m['ece']:.3f}  Brier {m['brier']:.3f}"
        )
        for grp, fr in res["fairness"].items():
            console.print(
                f"    [dim]{grp}: FPR {fr['fpr']:.2f}  abstain {fr['abstention_rate']:.2f} "
                f"(n={fr['n']})[/dim]"
            )

    if "ml" in results:
        if dataset is None:
            console.print(
                "[yellow]Note: ml metrics on the seed set are in-sample (the model trained on "
                "it); see training out-of-fold numbers in MODEL_CARD.md.[/yellow]"
            )
        promote = should_promote(results["rules"], results["ml"])
        console.print(
            f"\nReplace-if-wins (TPR@1%FPR + no subgroup-FPR regression): ml "
            f"{'WOULD' if promote else 'does NOT'} qualify -> default stays "
            f"[bold]{'ml' if promote else 'rules'}[/bold]."
        )

    if output is not None:
        output.write_text(_json.dumps(results, indent=2, default=str), encoding="utf-8")
        console.print(f"[dim]wrote metrics to {output}[/dim]")


_DIMENSION_GUIDE: dict[str, str] = {
    "lexical_markers": "AI-era vocabulary (delve, leverage, robust, tapestry). Weak alone.",
    "formulaic_structure": "Templated scaffolds ('in today's fast-paced world', rhetorical Q&A).",
    "genericity": "Vague, low-specificity prose: few names, dates, numbers, or concrete nouns.",
    "redundancy": "Sentences that repeat the same idea with little new information.",
    "cadence_sameness": "Monotonous, machine-even sentence lengths. Weak alone.",
    "unsupported_claims": "Sweeping or universal claims with no citation or evidence.",
    "prompt_residue": "Leftover assistant boilerplate ('as an AI', 'here is a ...').",
    "significance_inflation": "Overclaimed impact (pivotal, transformative, groundbreaking).",
    "insight_signaling": (
        "Pseudo-profundity: phrases that announce insight rather than contain it "
        "('load-bearing', 'doing the real work', 'the crux of the issue'). --broad adds "
        "rationalist/essayist jargon (steelman, first principles) at higher FPR."
    ),
    "performative_candor": (
        "Manufactured sincerity: a point framed as a difficult confession ('to be honest', "
        "'truth be told', 'honest limits'). --broad adds bare sincerity adverbs (genuinely, "
        "honestly) at higher FPR."
    ),
    "metadiscourse": (
        "Writing about the writing: frame markers ('in this section we will'), endophoric "
        "markers ('as noted above'), code glosses ('put simply:'), and prose-grading ('the "
        "defensible version is'). Scores the worst run of consecutive evidence-free meta "
        "sentences as well as their density. --broad adds bare code glosses at higher FPR."
    ),
    "exposition_tropes": (
        "Tropes of AI-revised technical prose: economic metaphors ('what the penalty buys'), "
        "counted packages ('four facts stand out'), a misconception set up to be corrected, "
        "and tutorial headings ('What the bound says'). Boosted for academic and technical."
    ),
    "object_negation": (
        "An action verb negated through its object ('adds no latency', 'changes nothing', "
        "'needs no restart') where plain English says 'does not add'. --broad adds reporting "
        "and stative verbs ('found no', 'says nothing', 'requires no')."
    ),
    "superficial_analysis": "Trailing '-ing' clauses that gesture at analysis without substance.",
    "weasel_attribution": "Vague sourcing ('experts say', 'studies show') with no specifics.",
    "parallelism": "Rule-of-three and negative-parallelism padding. Weak alone.",
    "copula_avoidance": "Decline of plain 'is/are' in favor of fancier verbs. Weak alone.",
    "formatting_tells": "Em dash and curly-quote tics. Weak alone.",
    "structure_tells": (
        "Chatbot Markdown shape: emoji headings, '**Label:** text' bullet runs, heading-level "
        "jumps, rules between every section, heavy bold. Weak alone; softened for technical."
    ),
    "human_writing_signals": "Specific, plain, concrete writing. NEGATIVE: this LOWERS the score.",
}


@app.command(name="explain")
def explain_cmd() -> None:
    """List the scored dimensions and what each one detects."""
    console.print("[bold]slopscore dimensions[/bold] (each is a [0,1] signal; see MODEL_CARD.md)\n")
    for dim, desc in _DIMENSION_GUIDE.items():
        console.print(f"  [cyan]{dim}[/cyan]\n      {desc}")
    console.print(
        "\n[dim]Weak-alone dimensions are damped unless another dimension corroborates them. "
        "Scores abstain on very short or non-English text.[/dim]"
    )


@app.command(name="fairness")
def fairness_cmd(
    dataset: Path | None = typer.Option(
        None, "--dataset", help="Labeled JSONL. Defaults to the committed benchmark."
    ),
    threshold: float = typer.Option(
        0.2, "--threshold", help="Flag rules whose false-positive rate on a slice exceeds this."
    ),
    broad: bool = typer.Option(
        False, "--broad", help="Audit the opt-in broad tier too (it is what --broad scans with)."
    ),
) -> None:
    """Audit per-rule false positives on plain and non-native English.

    For each fairness slice, scan the CLEAN (label 0) rows and report how often each rule fires.
    A rule that fires on competent plain or non-native writing is a fairness liability. No other
    slop linter publishes this; it is the discipline that keeps the tool from accusing writers.
    """
    from collections import Counter

    from slopscore.eval.datasets import benchmark_path, load_jsonl

    path = dataset or benchmark_path()
    if not Path(str(path)).is_file():
        err_console.print(
            f"[red]No benchmark dataset at {path}.[/red] Pass --dataset a labeled JSONL "
            "(text,label,subgroup), or run from a source checkout."
        )
        raise typer.Exit(code=2)
    from slopscore.config import Settings

    rows = load_jsonl(path)
    engine = SlopScorer(settings=Settings(profile="blog", broad_rules=broad))
    slices = ["simple_english", "non_native"]

    for slice_name in slices:
        clean = [r for r in rows if r.subgroup == slice_name and r.label == 0]
        if not clean:
            continue
        fires: Counter[str] = Counter()
        flagged_docs = 0
        for r in clean:
            report = engine.scan_text(r.text)
            fired = {e.rule_id for e in report.findings}  # rule hits only, no summaries
            fires.update(fired)
            if report.score.slop_score >= 50:
                flagged_docs += 1
        n = len(clean)
        console.print(
            f"\n[bold]{slice_name}[/bold] (n={n} clean): document FPR {flagged_docs / n:.2f}"
        )
        if not fires:
            console.print("  [green]no rules fired on this slice[/green]")
            continue
        for rule_id, count in fires.most_common():
            rate = count / n
            style = "red" if rate > threshold else "dim"
            flag = "  <- over threshold" if rate > threshold else ""
            console.print(f"  [{style}]{rule_id}: {rate:.2f} ({count}/{n}){flag}[/{style}]")


if __name__ == "__main__":
    app()
