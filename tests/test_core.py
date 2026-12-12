"""Core parsing, de-duplication and PRISMA arithmetic tests (stdlib only)."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from prisma_review_cli import (  # noqa: E402
    CountError,
    DedupError,
    PrismaCounts,
    Record,
    deduplicate,
    load_sources,
    normalize_doi,
    normalize_pmid,
    normalize_title,
    normalize_year,
    parse_bibtex,
    parse_csv,
    parse_reasons,
    parse_ris,
    write_bibtex,
    write_csv,
    write_ris,
)
from prisma_review_cli.bibtex import bibtex_key  # noqa: E402
from prisma_review_cli.csvio import detect_csv  # noqa: E402
from prisma_review_cli.dedup import SourceRecords, parse_text  # noqa: E402
from prisma_review_cli.flow import counts_from_mapping  # noqa: E402
from prisma_review_cli.ris import detect_ris  # noqa: E402


def _ris(*records: tuple[str, dict[str, str]]) -> str:
    chunks = []
    for tag, fields in records:
        lines = [f"TY  - {tag}"]
        for field, value in fields.items():
            lines.append(f"{field}  - {value}")
        lines.append("ER  -")
        chunks.append("\n".join(lines))
    return "\n\n".join(chunks) + "\n"


class TestNormalisation(unittest.TestCase):
    def test_doi_strips_resolver_and_lowercases(self):
        self.assertEqual(normalize_doi("https://doi.org/10.1000/ABC.123"), "10.1000/abc.123")
        self.assertEqual(normalize_doi("doi: 10.5555/XyZ"), "10.5555/xyz")
        self.assertEqual(normalize_doi("http://dx.doi.org/10.1/A."), "10.1/a")

    def test_doi_removes_inner_whitespace(self):
        self.assertEqual(normalize_doi("10.1000 / demo.001"), "10.1000/demo.001")
        self.assertEqual(normalize_doi(None), "")

    def test_pmid_accepts_labels(self):
        self.assertEqual(normalize_pmid("PMID: 12345678"), "12345678")
        self.assertEqual(normalize_pmid(" 87654321 "), "87654321")
        self.assertEqual(normalize_pmid("not a number"), "")

    def test_title_normalisation_folds_punctuation(self):
        self.assertEqual(
            normalize_title("Efficacy of Exercise—in Hypertension: a trial."),
            "efficacy of exercise in hypertension a trial",
        )
        self.assertEqual(
            normalize_title("COVID-19 and ICU"),
            "covid 19 and icu",
        )

    def test_title_normalisation_keeps_cjk(self):
        self.assertEqual(normalize_title("系统综述：ＰＲＩＳＭＡ"), "系统综述 prisma")

    def test_title_normalisation_collapses_whitespace(self):
        self.assertEqual(normalize_title("  a \t b\n c  "), "a b c")

    def test_year_extraction(self):
        self.assertEqual(normalize_year("2021"), "2021")
        self.assertEqual(normalize_year("Published 2019-06-01"), "2019")
        self.assertEqual(normalize_year("in press"), "")

    def test_record_cleaned(self):
        record = Record(title="  A  Trial ", doi="doi:10.1/AB", pmid="PMID 1234567", year="2020-01")
        cleaned = record.cleaned()
        self.assertEqual(cleaned.title, "A Trial")
        self.assertEqual(cleaned.doi, "10.1/ab")
        self.assertEqual(cleaned.pmid, "1234567")
        self.assertEqual(cleaned.year, "2020")

    def test_record_keys(self):
        record = Record(title="Trial of Things", year="2020", doi="10.1/a", pmid="1234567")
        doi, pmid, title = record.keys()
        self.assertEqual(doi, "doi:10.1/a")
        self.assertEqual(pmid, "pmid:1234567")
        self.assertEqual(title, "title:trial of things|2020")


class TestRis(unittest.TestCase):
    SAMPLE = _ris(
        ("JOUR", {"TI": "First trial", "DO": "10.1000/one", "AN": "11111111", "PY": "2019", "AU": "Doe J"}),
        ("JOUR", {"T1": "Second trial", "PY": "2020", "AU": "Roe R", "JO": "Some Journal"}),
    )

    def test_parses_two_records(self):
        records = parse_ris(self.SAMPLE)
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0].title, "First trial")
        self.assertEqual(records[1].title, "Second trial")

    def test_tag_aliases(self):
        records = parse_ris(self.SAMPLE)
        self.assertEqual(records[0].pmid, "11111111")
        self.assertEqual(records[0].year, "2019")
        self.assertEqual(records[1].journal, "Some Journal")

    def test_multiple_authors_and_continuation(self):
        text = _ris(("JOUR", {"TI": "A very long title that", "AU": "Doe J", "JO": "Journal"}))
        text = text.replace("TI  - A very long title that", "TI  - A very long title that\n      continues here")
        text = text.replace("AU  - Doe J", "AU  - Doe J\nAU  - Roe R")
        record = parse_ris(text)[0]
        self.assertEqual(record.title, "A very long title that continues here")
        self.assertEqual(record.authors, ("Doe J", "Roe R"))

    def test_record_without_end_tag_is_flushed(self):
        text = "TY  - JOUR\nTI  - Without end\nPY  - 2020\n"
        records = parse_ris(text)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].title, "Without end")

    def test_record_without_title_is_skipped(self):
        text = "TY  - JOUR\nPY  - 2020\nER  - \n"
        self.assertEqual(parse_ris(text), [])

    def test_doi_prefix_is_cleaned(self):
        record = parse_ris(_ris(("JOUR", {"TI": "T", "DO": "https://doi.org/10.1/ABC"})))[0]
        self.assertEqual(record.doi, "10.1/abc")

    def test_ris_roundtrip(self):
        records = parse_ris(self.SAMPLE)
        again = parse_ris(write_ris(records))
        self.assertEqual([r.title for r in again], [r.title for r in records])
        self.assertEqual([r.doi for r in again], [r.doi for r in records])

    def test_detect(self):
        self.assertTrue(detect_ris(self.SAMPLE))
        self.assertFalse(detect_ris("@article{a, title={T}}"))


class TestBibtex(unittest.TestCase):
    SAMPLE = """
    @article{smith2020trial,
      author = {Smith, J and Doe, A},
      title = {A {RCT} of Things},
      journal = {Journal of Tests},
      year = {2020},
      doi = {10.1000/ABC},
      pmid = {12345678}
    }
    @article{roe2019review,
      author = "Roe, R",
      title = "A review",
      year = "2019"
    }
    """

    def test_parses_entries(self):
        records = parse_bibtex(self.SAMPLE)
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0].journal, "Journal of Tests")

    def test_nested_braces_removed(self):
        self.assertEqual(parse_bibtex(self.SAMPLE)[0].title, "A RCT of Things")

    def test_quoted_values(self):
        records = parse_bibtex(self.SAMPLE)
        self.assertEqual(records[1].title, "A review")
        self.assertEqual(records[1].year, "2019")

    def test_authors_split_on_and(self):
        self.assertEqual(
            parse_bibtex(self.SAMPLE)[0].authors, ("Smith, J", "Doe, A")
        )

    def test_doi_and_pmid(self):
        record = parse_bibtex(self.SAMPLE)[0]
        self.assertEqual(record.doi, "10.1000/abc")
        self.assertEqual(record.pmid, "12345678")

    def test_record_without_identifiers_is_skipped(self):
        text = "@article{empty, year = {2020}}\n"
        self.assertEqual(parse_bibtex(text), [])

    def test_entry_type_maps_to_pubtype(self):
        text = "@inproceedings{k, title={Paper}, year={2020}}"
        self.assertEqual(parse_bibtex(text)[0].pubtype, "CONF")

    def test_unknown_fields_ignored(self):
        text = "@article{k, title={T}, month={jan}, volume={3}}"
        self.assertEqual(parse_bibtex(text)[0].title, "T")

    def test_key_uses_surname_when_initial_follows(self):
        record = Record(title="A trial", year="2019", authors=("Alvarez M",))
        self.assertEqual(bibtex_key(record), "alvarez2019trial")

    def test_key_variants_are_unique(self):
        record = Record(title="A trial", year="2019", authors=("Alvarez, M",))
        self.assertEqual(bibtex_key(record, {"alvarez2019trial"}), "alvarez2019triala")

    def test_bibtex_roundtrip(self):
        records = parse_bibtex(self.SAMPLE)
        again = parse_bibtex(write_bibtex(records))
        self.assertEqual([r.title for r in again], [r.title for r in records])


class TestCsv(unittest.TestCase):
    def test_pubmed_headers(self):
        text = (
            "PMID,Title,Authors,Journal/Publication Title,Publication Year,DOI\n"
            '12345678,"A trial","Doe J; Roe R",Journal of Tests,2020,10.1000/ONE\n'
        )
        record = parse_csv(text)[0]
        self.assertEqual(record.title, "A trial")
        self.assertEqual(record.pmid, "12345678")
        self.assertEqual(record.authors, ("Doe J", "Roe R"))
        self.assertEqual(record.journal, "Journal of Tests")
        self.assertEqual(record.doi, "10.1000/one")

    def test_header_case_and_spacing(self):
        text = "article title,Digital Object Identifier,Year\nT,10.1/x,2021\n"
        record = parse_csv(text)[0]
        self.assertEqual(record.doi, "10.1/x")
        self.assertEqual(record.year, "2021")

    def test_embedded_comma_in_quotes(self):
        text = 'title,doi\n"Trial, with comma",10.1/x\n'
        self.assertEqual(parse_csv(text)[0].title, "Trial, with comma")

    def test_embedded_newline(self):
        text = 'title,doi\n"Line one\nline two",10.1/x\n'
        self.assertEqual(parse_csv(text)[0].title, "Line one line two")

    def test_missing_title_column_raises(self):
        with self.assertRaises(ValueError):
            parse_csv("doi,year\n10.1/x,2020\n")

    def test_blank_title_skipped(self):
        text = "title,doi\n,10.1/x\nT,10.1/y\n"
        self.assertEqual(len(parse_csv(text)), 1)

    def test_csv_roundtrip(self):
        records = [Record(title="A, B", doi="10.1/x", authors=("Doe J",), year="2020")]
        again = parse_csv(write_csv(records))
        self.assertEqual(again[0].title, "A, B")
        self.assertEqual(again[0].authors, ("Doe J",))

    def test_detect_csv(self):
        self.assertTrue(detect_csv("title,doi\nT,10.1/x\n"))
        self.assertFalse(detect_csv("TY  - JOUR\n"))


class TestDedup(unittest.TestCase):
    def _sources(self) -> list[SourceRecords]:
        first = parse_ris(
            _ris(
                ("JOUR", {"TI": "Alpha trial", "DO": "10.1/a", "AN": "11111111", "PY": "2019"}),
                ("JOUR", {"TI": "Beta trial", "AN": "22222222", "PY": "2020"}),
                ("JOUR", {"TI": "Gamma trial", "PY": "2021"}),
            ),
            source="one.ris",
        )
        second = parse_ris(
            _ris(
                ("JOUR", {"TI": "ALPHA TRIAL", "DO": "10.1/A", "PY": "2019"}),
                ("JOUR", {"TI": "Beta trial (different title)", "AN": "22222222", "PY": "2020"}),
                ("JOUR", {"TI": "Gamma trial", "PY": "2021"}),
                ("JOUR", {"TI": "Delta trial", "DO": "10.1/d", "PY": "2022"}),
            ),
            source="two.ris",
        )
        return [
            SourceRecords("one.ris", first, "ris"),
            SourceRecords("two.ris", second, "ris"),
        ]

    def test_counts(self):
        result = deduplicate(self._sources())
        self.assertEqual(result.identified_total, 7)
        self.assertEqual(result.duplicates_removed, 3)
        self.assertEqual(result.records_screened, 4)

    def test_level_attribution(self):
        result = deduplicate(self._sources())
        self.assertEqual(result.duplicates_by_level["doi"], 1)
        self.assertEqual(result.duplicates_by_level["pmid"], 1)
        self.assertEqual(result.duplicates_by_level["title_year"], 1)

    def test_first_record_wins(self):
        result = deduplicate(self._sources())
        self.assertEqual(result.records[0].title, "Alpha trial")
        self.assertEqual(result.records[1].title, "Beta trial")

    def test_missing_fields_are_filled(self):
        first = [Record(title="Alpha", doi="", pmid="11111111")]
        second = [Record(title="Alpha", doi="10.1/a", pmid="11111111")]
        result = deduplicate(
            [SourceRecords("a.ris", first, "ris"), SourceRecords("b.ris", second, "ris")]
        )
        self.assertEqual(result.records[0].doi, "10.1/a")

    def test_order_preserved(self):
        result = deduplicate(self._sources())
        self.assertEqual(
            [r.title for r in result.records],
            ["Alpha trial", "Beta trial", "Gamma trial", "Delta trial"],
        )

    def test_counts_payload_keys(self):
        payload = deduplicate(self._sources()).counts()
        self.assertEqual(payload["identified_per_source"], {"one.ris": 3, "two.ris": 4})
        self.assertEqual(payload["duplicates_removed"], 3)
        self.assertEqual(payload["records_screened"], 4)
        self.assertEqual(payload["records_with_doi"], 2)

    def test_no_duplicates(self):
        sources = [SourceRecords("a.ris", [Record(title="A", doi="10.1/a")], "ris")]
        result = deduplicate(sources)
        self.assertEqual(result.duplicates_removed, 0)
        self.assertEqual(result.records_screened, 1)

    def test_duplicate_inside_one_file(self):
        records = parse_ris(
            _ris(
                ("JOUR", {"TI": "T", "DO": "10.1/a"}),
                ("JOUR", {"TI": "T again", "DO": "10.1/a"}),
            ),
            source="a.ris",
        )
        result = deduplicate([SourceRecords("a.ris", records, "ris")])
        self.assertEqual(result.duplicates_removed, 1)

    def test_unsupported_text_raises(self):
        with self.assertRaises(DedupError):
            parse_text("plain prose without structure", "file.txt")

    def test_loading_missing_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            load_sources([ROOT / "examples" / "does-not-exist.ris"])

    def test_loading_demo_files(self):
        sources = load_sources(
            [
                ROOT / "examples" / "pubmed_demo.ris",
                ROOT / "examples" / "embase_demo.bib",
                ROOT / "examples" / "scopus_demo.csv",
            ]
        )
        result = deduplicate(sources)
        self.assertEqual(result.identified_total, 13)
        self.assertEqual(result.duplicates_removed, 4)
        self.assertEqual(result.records_screened, 9)


class TestFlowCounts(unittest.TestCase):
    def _valid(self, **overrides) -> PrismaCounts:
        base = dict(
            identified=1240,
            duplicates=312,
            screened=928,
            excluded_ta=840,
            sought=88,
            not_retrieved=4,
            assessed=84,
            excluded_ft=(("Wrong population", 32), ("No control", 18), ("Protocol only", 10)),
            included=24,
        )
        base.update(overrides)
        return PrismaCounts(**base)

    def test_valid_counts_pass(self):
        self.assertEqual(self._valid().problems(), [])

    def test_identification_mismatch(self):
        problems = self._valid(identified=1239).problems()
        self.assertEqual(len(problems), 1)
        self.assertIn("identification", problems[0])
        self.assertIn("927", problems[0])

    def test_screening_mismatch(self):
        problems = self._valid(sought=87).problems()
        self.assertTrue(any("title-abstract" in p for p in problems))

    def test_retrieval_mismatch(self):
        problems = self._valid(assessed=83).problems()
        self.assertTrue(any("retrieval" in p for p in problems))

    def test_full_text_mismatch(self):
        problems = self._valid(included=25).problems()
        self.assertTrue(any("full-text" in p for p in problems))

    def test_negative_count(self):
        problems = self._valid(duplicates=-1).problems()
        self.assertTrue(any("zero or greater" in p for p in problems))

    def test_database_split_valid(self):
        self.assertEqual(self._valid(databases=900, registers=340).problems(), [])

    def test_database_split_mismatch(self):
        problems = self._valid(databases=900, registers=300).problems()
        self.assertTrue(any("databases + registers" in p for p in problems))

    def test_single_source_must_match(self):
        problems = self._valid(databases=1000).problems()
        self.assertTrue(any("databases (1000)" in p for p in problems))

    def test_validate_raises(self):
        with self.assertRaises(CountError):
            self._valid(screened=1).validate()

    def test_parse_reasons(self):
        reasons = parse_reasons("Wrong population:32, No control:18")
        self.assertEqual(reasons, (("Wrong population", 32), ("No control", 18)))

    def test_parse_reasons_mapping(self):
        self.assertEqual(parse_reasons({"A": 1}), (("A", 1),))

    def test_parse_reasons_invalid(self):
        with self.assertRaises(CountError):
            parse_reasons("Wrong population")
        with self.assertRaises(CountError):
            parse_reasons("Reason:abc")

    def test_counts_from_mapping(self):
        counts = counts_from_mapping(
            {
                "identified": 10,
                "duplicates": 2,
                "screened": 8,
                "excluded_ta": 5,
                "sought": 3,
                "not_retrieved": 1,
                "assessed": 2,
                "excluded_ft": {"Other": 1},
                "included": 1,
            }
        )
        self.assertEqual(counts.excluded_ft_total, 1)

    def test_counts_from_mapping_missing_key(self):
        with self.assertRaises(CountError):
            counts_from_mapping({"identified": 1})

    def test_as_dict_roundtrip(self):
        counts = self._valid()
        payload = counts.as_dict()
        self.assertEqual(payload["excluded_ft_total"], 60)
        again = counts_from_mapping(payload)
        self.assertEqual(again.included, 24)

    def test_problems_lists_each_identity(self):
        counts = PrismaCounts(1, 1, 1, 1, 1, 1, 1, (), 1)
        self.assertEqual(len(counts.problems()), 3)


if __name__ == "__main__":
    unittest.main()
