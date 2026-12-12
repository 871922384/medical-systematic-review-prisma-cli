"""Cochrane RoB 2 assessment model, CSV ingestion and aggregation."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass

__all__ = [
    "DOMAINS",
    "LEVELS",
    "DOMAIN_NAMES",
    "LEVEL_COLORS",
    "Rob2Error",
    "Rob2Study",
    "Rob2Assessment",
    "parse_rob2_csv",
    "assess",
]

DOMAINS = ("D1", "D2", "D3", "D4", "D5", "Overall")
LEVELS = ("Low", "Some concerns", "High")

DOMAIN_NAMES = {
    "D1": "Randomisation process",
    "D2": "Deviations from intended interventions",
    "D3": "Missing outcome data",
    "D4": "Measurement of the outcome",
    "D5": "Selection of the reported result",
    "Overall": "Overall risk of bias",
}

LEVEL_COLORS = {
    "Low": "#2f7d4f",
    "Some concerns": "#d9a300",
    "High": "#b23a48",
}

LEVEL_SYMBOLS = {"Low": "+", "Some concerns": "!", "High": "x"}

_ALIASES = {
    "d1": "D1",
    "d2": "D2",
    "d3": "D3",
    "d4": "D4",
    "d5": "D5",
    "overall": "Overall",
    "overallrisk": "Overall",
    "overallriskofbias": "Overall",
}

_LEVEL_ALIASES = {
    "low": "Low",
    "someconcerns": "Some concerns",
    "someconcern": "Some concerns",
    "concerns": "Some concerns",
    "high": "High",
}


class Rob2Error(ValueError):
    """Raised for an unusable RoB 2 table. Named to read well in tracebacks."""


def _key(value: str) -> str:
    return "".join(ch for ch in value.lower() if ch.isalnum())


@dataclass(frozen=True)
class Rob2Study:
    study: str
    judgements: tuple[str, ...]

    def level(self, domain: str) -> str:
        return self.judgements[DOMAINS.index(domain)]


@dataclass
class Rob2Assessment:
    studies: tuple[Rob2Study, ...]

    @property
    def total(self) -> int:
        return len(self.studies)

    def counts(self) -> dict[str, dict[str, int]]:
        table = {domain: {level: 0 for level in LEVELS} for domain in DOMAINS}
        for study in self.studies:
            for domain, level in zip(DOMAINS, study.judgements):
                table[domain][level] += 1
        return table

    def shares(self) -> dict[str, dict[str, float]]:
        total = self.total
        return {
            domain: {
                level: (count / total) if total else 0.0
                for level, count in row.items()
            }
            for domain, row in self.counts().items()
        }

    def as_dict(self) -> dict[str, object]:
        counts = self.counts()
        return {
            "total_studies": self.total,
            "domains": {
                domain: {
                    "name": DOMAIN_NAMES[domain],
                    "counts": counts[domain],
                    "percent": {
                        level: round(100.0 * count / self.total, 1) if self.total else 0.0
                        for level, count in counts[domain].items()
                    },
                }
                for domain in DOMAINS
            },
        }


def parse_rob2_csv(text: str) -> Rob2Assessment:
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise Rob2Error("RoB 2 CSV needs a header row")
    columns: dict[str, str] = {}
    for name in reader.fieldnames:
        key = _key(name or "")
        if key in {"study", "studies", "studyid", "record"}:
            columns["study"] = name
        elif key in _ALIASES:
            columns[_ALIASES[key]] = name
    missing = [domain for domain in DOMAINS if domain not in columns]
    if "study" not in columns:
        raise Rob2Error("RoB 2 CSV needs a study (or study id) column")
    if missing:
        raise Rob2Error(
            "RoB 2 CSV is missing domain column(s): " + ", ".join(missing)
        )
    studies: list[Rob2Study] = []
    for row_index, row in enumerate(reader, start=2):
        study = (row.get(columns["study"]) or "").strip()
        if not study:
            continue
        judgements: list[str] = []
        for domain in DOMAINS:
            raw = (row.get(columns[domain]) or "").strip()
            level = _LEVEL_ALIASES.get(_key(raw))
            if level is None:
                raise Rob2Error(
                    f"row {row_index} ({study}) column {domain}: expected "
                    "'Low', 'Some concerns' or 'High', got "
                    f"{raw!r}"
                )
            judgements.append(level)
        studies.append(Rob2Study(study=study, judgements=tuple(judgements)))
    if not studies:
        raise Rob2Error("RoB 2 CSV contains no studies with a judgement in every domain")
    return Rob2Assessment(studies=tuple(studies))


def assess(studies: list[Rob2Study]) -> Rob2Assessment:
    if not studies:
        raise Rob2Error("at least one study is required")
    return Rob2Assessment(studies=tuple(studies))
