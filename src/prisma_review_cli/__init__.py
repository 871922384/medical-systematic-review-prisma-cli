"""Zero-dependency PRISMA 2020 deliverables for systematic reviews."""

from __future__ import annotations

from .bibtex import parse_bibtex, write_bibtex
from .checklist import (
    ITEMS,
    LINKS,
    SECTIONS,
    checklist_items,
    checklist_json,
    checklist_markdown,
)
from .csvio import parse_csv, write_csv
from .dedup import DedupError, DedupResult, SourceRecords, deduplicate, load_sources
from .flow import CountError, PrismaCounts, counts_from_mapping, parse_reasons
from .model import Record, normalize_doi, normalize_pmid, normalize_title, normalize_year
from .ris import parse_ris, write_ris
from .rob2 import (
    DOMAIN_NAMES,
    DOMAINS,
    LEVELS,
    Rob2Assessment,
    Rob2Error,
    Rob2Study,
    assess,
    parse_rob2_csv,
)
from .svg_flow import render_flow_svg
from .svg_rob2 import render_summary_svg, render_traffic_svg

__version__ = "1.0.0"

__all__ = [
    "Record",
    "normalize_doi",
    "normalize_pmid",
    "normalize_title",
    "normalize_year",
    "parse_ris",
    "write_ris",
    "parse_bibtex",
    "write_bibtex",
    "parse_csv",
    "write_csv",
    "SourceRecords",
    "DedupResult",
    "DedupError",
    "load_sources",
    "deduplicate",
    "PrismaCounts",
    "CountError",
    "counts_from_mapping",
    "parse_reasons",
    "render_flow_svg",
    "DOMAINS",
    "LEVELS",
    "DOMAIN_NAMES",
    "Rob2Study",
    "Rob2Assessment",
    "Rob2Error",
    "parse_rob2_csv",
    "assess",
    "render_traffic_svg",
    "render_summary_svg",
    "ITEMS",
    "SECTIONS",
    "LINKS",
    "checklist_items",
    "checklist_markdown",
    "checklist_json",
    "__version__",
]
