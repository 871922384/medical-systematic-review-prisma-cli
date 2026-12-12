"""Three-level deterministic de-duplication across RIS, BibTeX and CSV sources."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Sequence

from .bibtex import detect_bibtex, parse_bibtex
from .csvio import detect_csv, parse_csv
from .model import Record
from .ris import detect_ris, parse_ris

__all__ = [
    "SourceRecords",
    "DedupResult",
    "DedupError",
    "load_sources",
    "parse_text",
    "deduplicate",
    "SUPPORTED_SUFFIXES",
]

SUPPORTED_SUFFIXES = {".ris", ".bib", ".bibtex", ".csv"}


class DedupError(ValueError):
    """Raised when a source cannot be parsed as RIS, BibTeX or CSV."""


@dataclass
class SourceRecords:
    label: str
    records: list[Record]
    format: str


@dataclass
class DedupResult:
    sources: list[SourceRecords]
    records: list[Record]
    duplicates_removed: int
    duplicates_by_level: dict[str, int]
    duplicate_details: list[dict[str, str]] = field(default_factory=list)

    @property
    def identified_total(self) -> int:
        return sum(len(source.records) for source in self.sources)

    @property
    def records_screened(self) -> int:
        return len(self.records)

    def counts(self) -> dict[str, object]:
        """PRISMA screening counts, stable order and stable key names."""
        return {
            "identified_per_source": {s.label: len(s.records) for s in self.sources},
            "identified_total": self.identified_total,
            "duplicates_removed": self.duplicates_removed,
            "records_screened": self.records_screened,
            "duplicates_by_level": {
                "doi": self.duplicates_by_level.get("doi", 0),
                "pmid": self.duplicates_by_level.get("pmid", 0),
                "title_year": self.duplicates_by_level.get("title_year", 0),
            },
            "records_with_doi": sum(1 for r in self.records if r.doi),
            "records_with_pmid": sum(1 for r in self.records if r.pmid),
        }


def _format_for(name: str, text: str) -> str:
    suffix = Path(name).suffix.lower()
    if suffix in {".ris"}:
        return "ris"
    if suffix in {".bib", ".bibtex"}:
        return "bibtex"
    if suffix == ".csv":
        return "csv"
    if detect_ris(text):
        return "ris"
    if detect_bibtex(text):
        return "bibtex"
    if detect_csv(text):
        return "csv"
    raise DedupError(
        f"{name}: cannot detect a supported format (RIS, BibTeX or CSV)"
    )


def parse_text(text: str, name: str = "") -> tuple[list[Record], str]:
    """Parse text into records, returning the detected format as well."""
    fmt = _format_for(name, text)
    if fmt == "ris":
        records = parse_ris(text, source=name)
    elif fmt == "bibtex":
        records = parse_bibtex(text, source=name)
    else:
        records = parse_csv(text, source=name)
    return records, fmt


def load_sources(paths: Sequence[str | Path]) -> list[SourceRecords]:
    """Read every path, labelling each record with its file name."""
    sources: list[SourceRecords] = []
    used: dict[str, int] = {}
    for path_value in paths:
        path = Path(path_value)
        if not path.is_file():
            raise FileNotFoundError(f"{path}: file not found")
        try:
            text = path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError as exc:  # pragma: no cover - defensive
            raise DedupError(f"{path.name}: not valid UTF-8 text ({exc})") from exc
        label = path.name
        if label in used:
            used[label] += 1
            label = f"{path.stem} ({used[label]}){path.suffix}"
        else:
            used[label] = 1
        records, fmt = parse_text(text, path.name)
        for record in records:
            record.source = label
        sources.append(SourceRecords(label=label, records=records, format=fmt))
    return sources


def deduplicate(sources: Iterable[SourceRecords]) -> DedupResult:
    """Merge sources with DOI, PMID and title+year keys, first record wins.

    Duplicate records never overwrite a kept record; they only fill fields the
    kept record is missing, so the exported file keeps first-seen metadata and
    input order.
    """
    kept: list[Record] = []
    index: dict[str, int] = {}
    by_level = {"doi": 0, "pmid": 0, "title_year": 0}
    details: list[dict[str, str]] = []
    duplicates = 0
    sources = list(sources)

    for source in sources:
        for record in source.records:
            keys = record.keys()
            hits = [index[key] for key in keys if key and key in index]
            if hits:
                target = min(hits)
                kept[target] = kept[target].fill_from(record)
                if keys[0] and keys[0] in index:
                    level = "doi"
                elif keys[1] and keys[1] in index:
                    level = "pmid"
                else:
                    level = "title_year"
                by_level[level] += 1
                duplicates += 1
                details.append(
                    {
                        "kept_title": kept[target].title,
                        "duplicate_title": record.title,
                        "level": level,
                        "source": record.source,
                    }
                )
                for key in keys:
                    if key:
                        index[key] = target
                continue
            position = len(kept)
            kept.append(record)
            for key in keys:
                if key:
                    index[key] = position

    return DedupResult(
        sources=sources,
        records=kept,
        duplicates_removed=duplicates,
        duplicates_by_level=by_level,
        duplicate_details=details,
    )
