"""BibTeX parsing and writing with a small balanced-brace tokeniser."""

from __future__ import annotations

import re
from typing import Iterator

from .model import Record

__all__ = ["parse_bibtex", "write_bibtex", "detect_bibtex", "bibtex_key"]

_FIELD_ALIASES = {
    "title": ("title",),
    "doi": ("doi",),
    "pmid": ("pmid", "pubmed", "medline"),
    "year": ("year", "date"),
    "authors": ("author",),
    "journal": ("journal", "journaltitle", "booktitle"),
    "abstract": ("abstract",),
}
_ENTRY_TYPES = {
    "article": "JOUR",
    "inproceedings": "CONF",
    "conference": "CONF",
    "book": "BOOK",
    "incollection": "CHAP",
    "phdthesis": "THES",
    "mastersthesis": "THES",
    "techreport": "RPRT",
}
_STOPWORDS = {"a", "an", "the", "of", "on", "in", "for", "and", "with", "to"}


def detect_bibtex(text: str) -> bool:
    return bool(re.search(r"^\s*@[A-Za-z]+\s*[{(]", text, re.MULTILINE))


def _split_top(text: str, separator: str = ",") -> list[str]:
    parts: list[str] = []
    buffer: list[str] = []
    depth = 0
    quoted = False
    for char in text:
        if char == '"' and depth == 0:
            quoted = not quoted
        elif not quoted:
            if char == "{":
                depth += 1
            elif char == "}":
                depth = max(0, depth - 1)
            elif char == separator and depth == 0:
                parts.append("".join(buffer))
                buffer = []
                continue
        buffer.append(char)
    parts.append("".join(buffer))
    return parts


def _unwrap(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == "{" and value[-1] == "}":
        return value[1:-1]
    if len(value) >= 2 and value[0] == '"' and value[-1] == '"':
        return value[1:-1]
    return value


def _plain(value: str) -> str:
    return " ".join(_unwrap(value).replace("{", "").replace("}", "").split())


def _iter_entries(text: str) -> Iterator[tuple[str, str]]:
    position = 0
    length = len(text)
    while position < length:
        at = text.find("@", position)
        if at < 0:
            return
        cursor = at + 1
        while cursor < length and (text[cursor].isalnum() or text[cursor] in "_-"):
            cursor += 1
        entry_type = text[at + 1 : cursor].lower()
        while cursor < length and text[cursor].isspace():
            cursor += 1
        if cursor >= length or text[cursor] not in "{(":
            position = at + 1
            continue
        opener = text[cursor]
        closer = "}" if opener == "{" else ")"
        depth = 1
        scan = cursor + 1
        while scan < length and depth:
            char = text[scan]
            if char == opener:
                depth += 1
            elif char == closer:
                depth -= 1
            scan += 1
        body = text[cursor + 1 : scan - 1]
        if entry_type in {"comment", "preamble", "string"}:
            position = scan
            continue
        yield entry_type, body
        position = scan


def _entry_record(entry_type: str, body: str, source: str) -> Record | None:
    segments = _split_top(body)
    if not segments:
        return None
    # The citation key is the first segment; it carries no bibliographic value.
    fields: dict[str, str] = {}
    for segment in segments[1:]:
        if "=" not in segment:
            continue
        name, _, raw = segment.partition("=")
        key = name.strip().lower()
        for target, aliases in _FIELD_ALIASES.items():
            if key in aliases and target not in fields:
                fields[target] = _unwrap(raw)
                break
    title = _plain(fields.get("title", ""))
    doi = _plain(fields.get("doi", ""))
    pmid = _plain(fields.get("pmid", ""))
    if not title and not doi and not pmid:
        return None
    authors_raw = _plain(fields.get("authors", ""))
    authors = tuple(
        part.strip() for part in re.split(r"\s+and\s+", authors_raw) if part.strip()
    )
    return Record(
        title=title,
        doi=doi,
        pmid=pmid,
        year=_plain(fields.get("year", ""))[:4],
        authors=authors,
        journal=_plain(fields.get("journal", "")),
        abstract=_plain(fields.get("abstract", "")),
        pubtype=_ENTRY_TYPES.get(entry_type, "JOUR"),
        source=source,
    ).cleaned()


def parse_bibtex(text: str, source: str = "") -> list[Record]:
    records: list[Record] = []
    for entry_type, body in _iter_entries(text):
        record = _entry_record(entry_type, body, source)
        if record is not None:
            records.append(record)
    return records


def _escape(value: str) -> str:
    return value.replace("{", "").replace("}", "").replace("\n", " ").strip()


def _surname(author: str) -> str:
    if "," in author:
        surname = author.split(",", 1)[0]
    else:
        tokens = author.split()
        if not tokens:
            surname = author
        elif len(tokens) > 1 and len(tokens[-1]) <= 3 and tokens[-1][:1].isupper():
            # PubMed style "Alvarez M": the trailing token is an initial set.
            surname = tokens[0]
        else:
            surname = tokens[-1]
    cleaned = re.sub(r"[^A-Za-z0-9]", "", surname).lower()
    return cleaned or "anon"


def _title_word(title: str) -> str:
    for word in re.sub(r"[^A-Za-z0-9 ]", " ", title).lower().split():
        if word not in _STOPWORDS:
            return word
    return "record"


def bibtex_key(record: Record, existing: set[str] | None = None) -> str:
    """Deterministic key: first-author surname + year + first title word."""
    base = f"{_surname(record.authors[0]) if record.authors else 'anon'}{record.year or 'nd'}{_title_word(record.title)}"
    if not existing or base not in existing:
        return base
    suffix = 1
    while f"{base}{chr(ord('a') + suffix - 1)}" in existing:
        suffix += 1
    return f"{base}{chr(ord('a') + suffix - 1)}"


def write_bibtex(records: list[Record]) -> str:
    """Serialise records as @article entries in a fixed field order."""
    used: set[str] = set()
    chunks: list[str] = []
    for record in records:
        key = bibtex_key(record, used)
        used.add(key)
        lines = [f"@article{{{key},"]
        fields: list[tuple[str, str]] = []
        if record.authors:
            fields.append(("author", " and ".join(_escape(a) for a in record.authors)))
        if record.title:
            fields.append(("title", _escape(record.title)))
        if record.journal:
            fields.append(("journal", _escape(record.journal)))
        if record.year:
            fields.append(("year", _escape(record.year)))
        if record.doi:
            fields.append(("doi", _escape(record.doi)))
        if record.pmid:
            fields.append(("pmid", _escape(record.pmid)))
        for index, (name, value) in enumerate(fields):
            suffix = "," if index < len(fields) - 1 else ""
            lines.append(f"  {name} = {{{value}}}{suffix}")
        lines.append("}")
        chunks.append("\n".join(lines))
    return "\n\n".join(chunks) + ("\n" if chunks else "")
