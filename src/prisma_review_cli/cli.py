"""Command-line interface for PRISMA 2020 review deliverables."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .bibtex import write_bibtex
from .checklist import checklist_json, checklist_markdown
from .csvio import write_csv
from .dedup import DedupError, deduplicate, load_sources
from .flow import CountError, PrismaCounts, counts_from_mapping, parse_reasons
from .ris import write_ris
from .rob2 import Rob2Error, parse_rob2_csv
from .svg_flow import render_flow_svg
from .svg_rob2 import render_summary_svg, render_traffic_svg

__all__ = ["main", "build_parser"]

EXIT_OK = 0
EXIT_IO = 1
EXIT_INVALID = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="prisma-review",
        description=(
            "PRISMA 2020 deliverables for systematic reviews: de-duplication counts, "
            "a publication-grade SVG flow diagram with arithmetic validation, and "
            "Cochrane RoB 2 traffic-light plus summary plots. Zero third-party "
            "dependencies; all bundled data are synthetic."
        ),
    )
    parser.add_argument("--version", action="version", version=f"prisma-review {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    dedup = sub.add_parser(
        "dedup",
        help="merge RIS/BibTeX/CSV exports and report PRISMA screening counts",
    )
    dedup.add_argument("files", nargs="+", help="one or more .ris, .bib/.bibtex or .csv files")
    dedup.add_argument("--out-ris", help="write the de-duplicated set as RIS")
    dedup.add_argument("--out-bib", help="write the de-duplicated set as BibTeX")
    dedup.add_argument("--out-csv", help="write the de-duplicated set as CSV")
    dedup.add_argument("--counts-out", help="also write the counts JSON to this file")

    flow = sub.add_parser("flow", help="render the PRISMA 2020 flow diagram as SVG")
    flow.add_argument("--identified", type=int, help="records identified across all sources")
    flow.add_argument("--duplicates", type=int, help="duplicate records removed before screening")
    flow.add_argument("--screened", type=int, help="records screened")
    flow.add_argument("--excluded-ta", type=int, help="records excluded at title/abstract")
    flow.add_argument("--sought", type=int, help="reports sought for retrieval")
    flow.add_argument("--not-retrieved", type=int, help="reports not retrieved")
    flow.add_argument("--assessed", type=int, help="reports assessed for eligibility")
    flow.add_argument(
        "--excluded-ft",
        help='full-text exclusions as "Reason:count,Reason:count"',
    )
    flow.add_argument("--included", type=int, help="studies included in the review")
    flow.add_argument("--databases", type=int, help="records identified from databases")
    flow.add_argument("--registers", type=int, help="records identified from registers")
    flow.add_argument("--title", help="review title printed under the diagram heading")
    flow.add_argument("--from-json", help="read all counts from this JSON file")
    flow.add_argument("--lang", choices=("en", "zh"), help="diagram language (default: en)")
    flow.add_argument("--out", "-o", help="SVG output path (default: stdout)")
    flow.add_argument("--json", action="store_true", help="print the validated counts as JSON")

    rob2 = sub.add_parser("rob2", help="render Cochrane RoB 2 traffic-light and summary SVGs")
    rob2.add_argument("--input", "-i", required=True, help="CSV with study, D1-D5 and Overall")
    rob2.add_argument("--out-traffic", help="traffic-light SVG output path")
    rob2.add_argument("--out-summary", help="summary bar SVG output path")
    rob2.add_argument("--json", action="store_true", help="print domain counts as JSON")

    checklist = sub.add_parser("checklist", help="print the PRISMA 2020 27-item checklist")
    checklist.add_argument("--lang", default="en", choices=("en", "zh"))
    checklist.add_argument("--format", default="md", choices=("md", "json"))
    checklist.add_argument("--out", "-o", help="write to this file instead of stdout")

    return parser


def _write(path: str, content: str) -> None:
    Path(path).write_text(content, encoding="utf-8")


def _read_json(path: str) -> object:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise CountError([f"{path}: invalid JSON ({exc.msg} at line {exc.lineno})"]) from exc


def _run_dedup(args: argparse.Namespace) -> int:
    try:
        sources = load_sources(args.files)
    except FileNotFoundError as exc:
        print(f"prisma-review: error: {exc}", file=sys.stderr)
        return EXIT_IO
    except DedupError as exc:
        print(f"prisma-review: error: {exc}", file=sys.stderr)
        return EXIT_INVALID
    result = deduplicate(sources)
    payload = json.dumps(result.counts(), ensure_ascii=False, indent=2) + "\n"
    if args.out_ris:
        _write(args.out_ris, write_ris(result.records))
    if args.out_bib:
        _write(args.out_bib, write_bibtex(result.records))
    if args.out_csv:
        _write(args.out_csv, write_csv(result.records))
    if args.counts_out:
        _write(args.counts_out, payload)
    sys.stdout.write(payload)
    return EXIT_OK


def _counts_from_args(args: argparse.Namespace) -> PrismaCounts:
    if args.from_json:
        data = _read_json(args.from_json)
        counts = counts_from_mapping(data)  # type: ignore[arg-type]
        if args.lang:
            counts.lang = args.lang
        if args.title:
            counts.title = args.title
        return counts
    required = {
        "--identified": args.identified,
        "--duplicates": args.duplicates,
        "--screened": args.screened,
        "--excluded-ta": args.excluded_ta,
        "--sought": args.sought,
        "--not-retrieved": args.not_retrieved,
        "--assessed": args.assessed,
        "--included": args.included,
    }
    missing = [flag for flag, value in required.items() if value is None]
    if missing:
        raise CountError(
            [
                "missing required count(s): "
                + ", ".join(missing)
                + " (or pass --from-json)"
            ]
        )
    counts = PrismaCounts(
        identified=args.identified,
        duplicates=args.duplicates,
        screened=args.screened,
        excluded_ta=args.excluded_ta,
        sought=args.sought,
        not_retrieved=args.not_retrieved,
        assessed=args.assessed,
        excluded_ft=parse_reasons(args.excluded_ft),
        included=args.included,
        databases=args.databases,
        registers=args.registers,
        title=args.title or "",
        lang=args.lang or "en",
    )
    counts.validate()
    return counts


def _run_flow(args: argparse.Namespace) -> int:
    try:
        counts = _counts_from_args(args)
    except CountError as exc:
        for problem in exc.problems:
            print(f"prisma-review: arithmetic error: {problem}", file=sys.stderr)
        return EXIT_INVALID
    svg = render_flow_svg(counts, lang=counts.lang)
    if args.out:
        _write(args.out, svg)
        if args.json:
            sys.stdout.write(json.dumps(counts.as_dict(), ensure_ascii=False, indent=2) + "\n")
    elif args.json:
        sys.stdout.write(json.dumps(counts.as_dict(), ensure_ascii=False, indent=2) + "\n")
    else:
        sys.stdout.write(svg)
    return EXIT_OK


def _run_rob2(args: argparse.Namespace) -> int:
    path = Path(args.input)
    if not path.is_file():
        print(f"prisma-review: error: {path}: file not found", file=sys.stderr)
        return EXIT_IO
    try:
        assessment = parse_rob2_csv(path.read_text(encoding="utf-8-sig"))
    except Rob2Error as exc:
        print(f"prisma-review: error: {exc}", file=sys.stderr)
        return EXIT_INVALID
    traffic = render_traffic_svg(assessment)
    summary = render_summary_svg(assessment)
    if args.out_traffic:
        _write(args.out_traffic, traffic)
    if args.out_summary:
        _write(args.out_summary, summary)
    if not args.out_traffic and not args.out_summary and not args.json:
        sys.stdout.write(traffic)
        sys.stdout.write(summary)
    if args.json:
        sys.stdout.write(
            json.dumps(assessment.as_dict(), ensure_ascii=False, indent=2) + "\n"
        )
    return EXIT_OK


def _run_checklist(args: argparse.Namespace) -> int:
    content = (
        checklist_json(args.lang) if args.format == "json" else checklist_markdown(args.lang)
    )
    if args.out:
        _write(args.out, content)
    else:
        sys.stdout.write(content)
    return EXIT_OK


HANDLERS = {
    "dedup": _run_dedup,
    "flow": _run_flow,
    "rob2": _run_rob2,
    "checklist": _run_checklist,
}


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    handler = HANDLERS[args.command]
    try:
        return handler(args)
    except (OSError, UnicodeError) as exc:
        print(f"prisma-review: error: {exc}", file=sys.stderr)
        return EXIT_IO


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
