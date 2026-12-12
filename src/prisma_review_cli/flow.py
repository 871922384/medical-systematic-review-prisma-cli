"""PRISMA 2020 flow counts, JSON input and the four conservation identities."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

__all__ = ["PrismaCounts", "CountError", "counts_from_mapping", "parse_reasons"]


class CountError(ValueError):
    """Raised when the supplied counts are not arithmetically consistent."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("; ".join(problems))


@dataclass
class PrismaCounts:
    identified: int
    duplicates: int
    screened: int
    excluded_ta: int
    sought: int
    not_retrieved: int
    assessed: int
    excluded_ft: tuple[tuple[str, int], ...] = ()
    included: int = 0
    databases: int | None = None
    registers: int | None = None
    title: str = ""
    lang: str = "en"

    @property
    def excluded_ft_total(self) -> int:
        return sum(count for _, count in self.excluded_ft)

    def identities(self) -> list[tuple[str, int, int]]:
        """(label, left-hand side, right-hand side) for the four identities."""
        return [
            ("identification", self.identified - self.duplicates, self.screened),
            ("title-abstract screening", self.screened - self.excluded_ta, self.sought),
            ("retrieval", self.sought - self.not_retrieved, self.assessed),
            ("full-text assessment", self.assessed - self.excluded_ft_total, self.included),
        ]

    def problems(self) -> list[str]:
        problems: list[str] = []
        values = {
            "identified": self.identified,
            "duplicates": self.duplicates,
            "screened": self.screened,
            "excluded_ta": self.excluded_ta,
            "sought": self.sought,
            "not_retrieved": self.not_retrieved,
            "assessed": self.assessed,
            "included": self.included,
        }
        for name, value in values.items():
            if value < 0:
                problems.append(f"{name} must be zero or greater, got {value}")
        for _, count in self.excluded_ft:
            if count < 0:
                problems.append(f"full-text exclusion count must be zero or greater, got {count}")
        labels = {
            "identification": "identified - duplicates = screened",
            "title-abstract screening": "screened - excluded_ta = sought",
            "retrieval": "sought - not_retrieved = assessed",
            "full-text assessment": "assessed - sum(excluded_ft) = included",
        }
        for label, left, right in self.identities():
            if left != right:
                problems.append(
                    f"{label}: {labels[label]} does not hold "
                    f"({left} != {right})"
                )
        if self.databases is not None and self.registers is not None:
            if self.databases < 0 or self.registers < 0:
                problems.append("databases and registers must be zero or greater")
            elif self.databases + self.registers != self.identified:
                problems.append(
                    "identification sources: databases + registers does not equal "
                    f"identified ({self.databases} + {self.registers} != {self.identified})"
                )
        elif self.databases is not None and self.databases != self.identified:
            problems.append(
                f"databases ({self.databases}) must equal identified ({self.identified}) "
                "when registers are not given"
            )
        elif self.registers is not None and self.registers != self.identified:
            problems.append(
                f"registers ({self.registers}) must equal identified ({self.identified}) "
                "when databases are not given"
            )
        return problems

    def validate(self) -> None:
        problems = self.problems()
        if problems:
            raise CountError(problems)

    def as_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "identified": self.identified,
            "duplicates": self.duplicates,
            "screened": self.screened,
            "excluded_ta": self.excluded_ta,
            "sought": self.sought,
            "not_retrieved": self.not_retrieved,
            "assessed": self.assessed,
            "excluded_ft": {reason: count for reason, count in self.excluded_ft},
            "excluded_ft_total": self.excluded_ft_total,
            "included": self.included,
        }
        if self.databases is not None or self.registers is not None:
            data["databases"] = self.databases
            data["registers"] = self.registers
        return data


def parse_reasons(value: str | Mapping[str, Any] | list[Any] | None) -> tuple[tuple[str, int], ...]:
    """Parse ``"Wrong population:32,No control:18"`` or a mapping/list."""
    if value is None:
        return ()
    if isinstance(value, Mapping):
        return tuple((str(reason).strip(), int(count)) for reason, count in value.items())
    if isinstance(value, (list, tuple)):
        pairs: list[tuple[str, int]] = []
        for item in value:
            if isinstance(item, (list, tuple)) and len(item) == 2:
                pairs.append((str(item[0]).strip(), int(item[1])))
            else:
                raise CountError([f"excluded_ft list entries must be [reason, count], got {item!r}"])
        return tuple(pairs)
    pairs = []
    for chunk in str(value).split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        if ":" not in chunk:
            raise CountError(
                [f'excluded_ft entry "{chunk}" must look like "Reason:count"']
            )
        reason, _, count = chunk.rpartition(":")
        reason = reason.strip()
        if not reason:
            raise CountError([f'excluded_ft entry "{chunk}" has an empty reason'])
        try:
            number = int(count.strip())
        except ValueError as exc:
            raise CountError(
                [f'excluded_ft entry "{chunk}" has a non-integer count']
            ) from exc
        pairs.append((reason, number))
    return tuple(pairs)


def _int(data: Mapping[str, Any], key: str) -> int:
    if key not in data:
        raise CountError([f"missing required count: {key}"])
    try:
        return int(data[key])
    except (TypeError, ValueError) as exc:
        raise CountError([f"{key} must be an integer, got {data[key]!r}"]) from exc


def counts_from_mapping(data: Mapping[str, Any]) -> PrismaCounts:
    """Build counts from a JSON object with the CLI flag names as keys."""
    if not isinstance(data, Mapping):
        raise CountError(["top-level JSON value must be an object"])
    counts = PrismaCounts(
        identified=_int(data, "identified"),
        duplicates=_int(data, "duplicates"),
        screened=_int(data, "screened"),
        excluded_ta=_int(data, "excluded_ta"),
        sought=_int(data, "sought"),
        not_retrieved=_int(data, "not_retrieved"),
        assessed=_int(data, "assessed"),
        excluded_ft=parse_reasons(data.get("excluded_ft")),
        included=_int(data, "included"),
        databases=int(data["databases"]) if data.get("databases") is not None else None,
        registers=int(data["registers"]) if data.get("registers") is not None else None,
        title=str(data.get("title", "")),
        lang=str(data.get("lang", "en")),
    )
    counts.validate()
    return counts
