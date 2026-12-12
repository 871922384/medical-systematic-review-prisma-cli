"""CSV ingestion for PubMed exports and tidy screening sheets."""

from __future__ import annotations

import csv
import io
import re
from typing import Iterable

from .model import Record

__all__ = ["parse_csv", "write_csv", "detect_csv"]

_HEADER_ALIASES = {
    "title": ("title", "articletitle", "ti", "recordtitle"),
    "doi": ("doi", "digitalobjectidentifier", "do"),
    "pmid": ("pmid", "pubmedid", "pubmed", "medline"),
    "year": ("publicationyear", "year", "py", "date"),
    "authors": ("authors", "author", "au", "authorfullnames"),
    "journal": ("journalpublicationtitle", "journal", "journaltitle", "source", "jo"),
    "abstract": ("abstract", "ab"),
    "pubtype": ("publicationtype", "type", "pubtype"),
}

_PUBTYPE = {
    "JOURNAL ARTICLE": "JOUR",
    "REVIEW": "JOUR",
    "SYSTEMATIC REVIEW": "JOUR",
    "BOOK": "BOOK",
    "BOOK CHAPTER": "CHAP",
    "CONFERENCE PAPER": "CONF",
}


def detect_csv(text: str) -> bool:
    first = text.splitlines()[0] if text.splitlines() else ""
    return "," in first and "@" not in first


def _normalise_header(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.lower())


def _column_map(fieldnames: Iterable[str]) -> dict[str, str]:
    normalised = {_normalise_header(name or ""): name for name in fieldnames}
    mapping: dict[str, str] = {}
    for target, aliases in _HEADER_ALIASES.items():
        for alias in aliases:
            if alias in normalised:
                mapping[target] = normalised[alias]
                break
    return mapping


def _split_authors(value: str) -> tuple[str, ...]:
    text = value.strip()
    if not text:
        return ()
    if ";" in text:
        return tuple(part.strip() for part in text.split(";") if part.strip())
    if re.search(r"\s+and\s+", text):
        return tuple(part.strip() for part in re.split(r"\s+and\s+", text) if part.strip())
    return (text,)


def parse_csv(text: str, source: str = "") -> list[Record]:
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("CSV file has no header row")
    mapping = _column_map(reader.fieldnames)
    if "title" not in mapping:
        raise ValueError(
            "CSV file needs a title column (title, Article Title, TI or Record Title)"
        )
    records: list[Record] = []
    for row in reader:
        title = (row.get(mapping["title"]) or "").strip()
        if not title:
            continue
        pubtype_raw = (row.get(mapping.get("pubtype", "")) or "").strip().upper()
        records.append(
            Record(
                title=title,
                doi=(row.get(mapping.get("doi", "")) or "").strip(),
                pmid=(row.get(mapping.get("pmid", "")) or "").strip(),
                year=(row.get(mapping.get("year", "")) or "").strip(),
                authors=_split_authors(row.get(mapping.get("authors", "")) or ""),
                journal=(row.get(mapping.get("journal", "")) or "").strip(),
                abstract=(row.get(mapping.get("abstract", "")) or "").strip(),
                pubtype=_PUBTYPE.get(pubtype_raw, "JOUR"),
                source=source,
            ).cleaned()
        )
    return records


def write_csv(records: list[Record]) -> str:
    """Serialise records as UTF-8 RFC 4180 CSV with a fixed header and order."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(
        ["title", "doi", "pmid", "year", "authors", "journal", "abstract"]
    )
    for record in records:
        writer.writerow(
            [
                record.title,
                record.doi,
                record.pmid,
                record.year,
                "; ".join(record.authors),
                record.journal,
                record.abstract,
            ]
        )
    return buffer.getvalue()
