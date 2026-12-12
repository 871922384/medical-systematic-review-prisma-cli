"""RIS parsing and writing (plain text, no dependencies)."""

from __future__ import annotations

import re
from typing import Iterator

from .model import Record

__all__ = ["parse_ris", "write_ris", "detect_ris"]

_LINE = re.compile(r"^([A-Z][A-Z0-9])  -(?: (.*))?$")

# RIS tag -> Record attribute. Tags are two characters followed by two spaces
# and a hyphen, as specified by the RIS format.
_TAGS = {
    "TI": "title",
    "T1": "title",
    "BT": "title",
    "DO": "doi",
    "DI": "doi",
    "AN": "pmid",
    "PM": "pmid",
    "PY": "year",
    "Y1": "year",
    "DA": "year",
    "AU": "authors",
    "A1": "authors",
    "JO": "journal",
    "JF": "journal",
    "T2": "journal",
    "JA": "journal",
    "AB": "abstract",
    "N2": "abstract",
    "TY": "pubtype",
}

_PUBTYPE = {
    "JOUR": "JOUR",
    "JFULL": "JOUR",
    "MGZN": "JOUR",
    "EJOUR": "JOUR",
    "BOOK": "BOOK",
    "CHAP": "CHAP",
    "CONF": "CONF",
    "THES": "THES",
    "RPRT": "RPRT",
}


def detect_ris(text: str) -> bool:
    """True when the text looks like RIS rather than BibTeX or CSV."""
    for line in text.splitlines():
        if line.startswith("TY  - "):
            return True
        if line.startswith("@"):
            return False
    return False


def _flush(fields: dict[str, list[str]], source: str) -> Record | None:
    title = " ".join(fields.get("title", [])).strip()
    if not title and not fields.get("doi") and not fields.get("pmid"):
        return None
    pubtype = (fields.get("pubtype") or ["JOUR"])[0].strip().upper()
    return Record(
        title=title,
        doi=(fields.get("doi") or [""])[0],
        pmid=(fields.get("pmid") or [""])[0],
        year=(fields.get("year") or [""])[0],
        authors=tuple(fields.get("authors", [])),
        journal=" ".join(fields.get("journal", [])),
        abstract=" ".join(fields.get("abstract", [])),
        pubtype=_PUBTYPE.get(pubtype, "JOUR"),
        source=source,
    ).cleaned()


def iter_ris(text: str, source: str = "") -> Iterator[Record]:
    fields: dict[str, list[str]] = {}
    last: str | None = None
    for raw in text.splitlines():
        line = raw.rstrip("\r")
        match = _LINE.match(line)
        if match:
            tag, value = match.group(1), (match.group(2) or "").strip()
            if tag == "ER":
                record = _flush(fields, source)
                if record is not None:
                    yield record
                fields, last = {}, None
                continue
            if tag in _TAGS:
                key = _TAGS[tag]
                fields.setdefault(key, []).append(value)
                last = key
            else:
                last = None
            continue
        stripped = line.strip()
        if stripped and last:
            fields[last][-1] = f"{fields[last][-1]} {stripped}".strip()
    record = _flush(fields, source)
    if record is not None:
        yield record


def parse_ris(text: str, source: str = "") -> list[Record]:
    return list(iter_ris(text, source))


def _ris_line(tag: str, value: str) -> str:
    return f"{tag}  - {value}" if value else f"{tag}  -"


def write_ris(records: list[Record]) -> str:
    """Serialise records as RIS with one blank line between entries."""
    chunks: list[str] = []
    for record in records:
        lines = [f"TY  - {record.pubtype or 'JOUR'}"]
        if record.title:
            lines.append(_ris_line("TI", record.title))
        for author in record.authors:
            lines.append(_ris_line("AU", author))
        if record.year:
            lines.append(_ris_line("PY", record.year))
        if record.journal:
            lines.append(_ris_line("JO", record.journal))
        if record.doi:
            lines.append(_ris_line("DO", record.doi))
        if record.pmid:
            lines.append(_ris_line("AN", record.pmid))
        if record.abstract:
            lines.append(_ris_line("AB", record.abstract))
        lines.append("ER  -")
        chunks.append("\n".join(lines))
    return "\n\n".join(chunks) + ("\n" if chunks else "")
