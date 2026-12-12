"""Bibliographic record model and deterministic normalisation helpers.

Everything here is deliberately boring: normalisation is pure, stable across
platforms, and never depends on locale, network access or third-party code.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
import re
import unicodedata

__all__ = [
    "Record",
    "normalize_doi",
    "normalize_pmid",
    "normalize_title",
    "normalize_year",
    "title_year_key",
]

_DOI_PREFIX = re.compile(
    r"^(?:doi\s*:\s*|https?://(?:dx\.)?doi\.org/|https?://doi\.org/)", re.IGNORECASE
)
_YEAR = re.compile(r"(?:19|20)\d{2}")
_PMID = re.compile(r"(\d{5,9})")


def _text(value: object) -> str:
    return "" if value is None else str(value)


def normalize_doi(value: object) -> str:
    """Lowercase a DOI and drop resolver prefixes, whitespace and trailing dots."""
    text = _text(value).strip()
    if not text:
        return ""
    text = _DOI_PREFIX.sub("", text)
    text = text.strip().strip(".,;").lower()
    # A DOI may legitimately contain punctuation but never whitespace.
    text = re.sub(r"\s+", "", text)
    return text


def normalize_pmid(value: object) -> str:
    """Return the digits of a PubMed identifier, or an empty string."""
    text = _text(value).strip()
    if not text:
        return ""
    if text.lower().startswith("pmid"):
        digits = _PMID.search(text)
        return digits.group(1) if digits else ""
    if text.isdigit():
        return text
    digits = _PMID.search(text)
    return digits.group(1) if digits else ""


def normalize_title(value: object) -> str:
    """NFKC, casefold, and reduce every non-alphanumeric run to one space."""
    text = unicodedata.normalize("NFKC", _text(value)).casefold()
    out: list[str] = []
    for char in text:
        if char.isalnum():
            out.append(char)
        else:
            out.append(" ")
    return " ".join("".join(out).split())


def normalize_year(value: object) -> str:
    """Extract the first plausible four-digit publication year."""
    text = _text(value).strip()
    if not text:
        return ""
    match = _YEAR.search(text)
    return match.group(0) if match else ""


def title_year_key(title: object, year: object) -> str:
    """Key for the third de-duplication level: normalised title plus year."""
    norm = normalize_title(title)
    if not norm:
        return ""
    return f"{norm}|{normalize_year(year) or 'undated'}"


@dataclass
class Record:
    """One bibliographic record from any supported source format."""

    title: str = ""
    doi: str = ""
    pmid: str = ""
    year: str = ""
    authors: tuple[str, ...] = ()
    journal: str = ""
    abstract: str = ""
    pubtype: str = "JOUR"
    source: str = ""

    def cleaned(self) -> "Record":
        return replace(
            self,
            title=" ".join(self.title.split()),
            doi=normalize_doi(self.doi),
            pmid=normalize_pmid(self.pmid),
            year=normalize_year(self.year),
            authors=tuple(a for a in (x.strip() for x in self.authors) if a),
            journal=" ".join(self.journal.split()),
            abstract=" ".join(self.abstract.split()),
        )

    def fill_from(self, other: "Record") -> "Record":
        """Keep this record's values, taking any field this record is missing."""
        return Record(
            title=self.title or other.title,
            doi=self.doi or other.doi,
            pmid=self.pmid or other.pmid,
            year=self.year or other.year,
            authors=self.authors or other.authors,
            journal=self.journal or other.journal,
            abstract=self.abstract or other.abstract,
            pubtype=self.pubtype or other.pubtype,
            source=self.source or other.source,
        )

    def keys(self) -> tuple[str, str, str]:
        return (
            f"doi:{self.doi}" if self.doi else "",
            f"pmid:{self.pmid}" if self.pmid else "",
            f"title:{title_year_key(self.title, self.year)}"
            if normalize_title(self.title)
            else "",
        )

    @property
    def has_title(self) -> bool:
        return bool(normalize_title(self.title))
