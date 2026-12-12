"""Rendering, CLI, packaging and compliance tests (stdlib only)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))

from prisma_review_cli import (  # noqa: E402
    DOMAINS,
    ITEMS,
    LEVELS,
    LINKS,
    Rob2Error,
    assess,
    checklist_items,
    checklist_json,
    checklist_markdown,
    parse_rob2_csv,
    parse_ris,
    render_flow_svg,
    render_summary_svg,
    render_traffic_svg,
)
from prisma_review_cli.flow import PrismaCounts  # noqa: E402
from prisma_review_cli.svg_rob2 import fit_label, segment_widths  # noqa: E402

FLOW_ARGS = [
    "--identified", "1240",
    "--duplicates", "312",
    "--screened", "928",
    "--excluded-ta", "840",
    "--sought", "88",
    "--not-retrieved", "4",
    "--assessed", "84",
    "--excluded-ft", "Wrong population:32,No control:18,Protocol only:10",
    "--included", "24",
]


def _counts(**overrides) -> PrismaCounts:
    base = dict(
        identified=1240,
        duplicates=312,
        screened=928,
        excluded_ta=840,
        sought=88,
        not_retrieved=4,
        assessed=84,
        excluded_ft=(("Wrong population", 32), ("No control", 18)),
        included=34,
    )
    base.update(overrides)
    return PrismaCounts(**base)


def _sample_assessment():
    return parse_rob2_csv((ROOT / "examples" / "rob2_sample.csv").read_text(encoding="utf-8"))


def _run(*args: str) -> subprocess.CompletedProcess:
    env = dict(os.environ, PYTHONPATH=str(SRC))
    return subprocess.run(
        [sys.executable, "-m", "prisma_review_cli", *args],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
    )


class TestFlowSvg(unittest.TestCase):
    def test_is_wellformed_xml(self):
        root = ET.fromstring(render_flow_svg(_counts()).encode())
        self.assertTrue(root.tag.endswith("svg"))

    def test_contains_all_counts(self):
        svg = render_flow_svg(_counts())
        for value in ("1,240", "928", "840", "88", "4", "84", "34"):
            self.assertIn(value, svg)

    def test_stage_labels(self):
        svg = render_flow_svg(_counts())
        self.assertIn("Identification", svg)
        self.assertIn("Screening", svg)
        self.assertIn("Included", svg)

    def test_chinese_labels(self):
        svg = render_flow_svg(_counts(), lang="zh")
        self.assertIn("PRISMA 2020 文献筛选流程图", svg)
        self.assertIn("已筛选记录", svg)

    def test_deterministic(self):
        self.assertEqual(render_flow_svg(_counts()), render_flow_svg(_counts()))

    def test_no_timestamp(self):
        svg = render_flow_svg(_counts())
        self.assertIsNone(re.search(r"\b20\d\d-\d\d-\d\d\b", svg))
        self.assertNotIn("generatedAt", svg)

    def test_reasons_rendered(self):
        svg = render_flow_svg(_counts())
        self.assertIn("Wrong population (n = 32)", svg)
        self.assertIn("No control (n = 18)", svg)

    def test_title_is_escaped(self):
        svg = render_flow_svg(_counts(title="A & B <trial>"))
        self.assertIn("A &amp; B &lt;trial&gt;", svg)
        ET.fromstring(svg.encode())

    def test_database_split(self):
        svg = render_flow_svg(_counts(databases=900, registers=340))
        self.assertIn("Databases (n = 900)", svg)
        self.assertIn("Registers (n = 340)", svg)

    def test_invalid_counts_raise(self):
        with self.assertRaises(ValueError):
            render_flow_svg(_counts(screened=1))

    def test_empty_reasons(self):
        svg = render_flow_svg(_counts(excluded_ft=(), included=84))
        ET.fromstring(svg.encode())

    def test_wide_numbers_do_not_break(self):
        counts = PrismaCounts(900000, 100000, 800000, 700000, 100000, 0, 100000, (), 100000)
        ET.fromstring(render_flow_svg(counts).encode())


class TestRob2Parsing(unittest.TestCase):
    def test_sample_has_18_studies(self):
        self.assertEqual(_sample_assessment().total, 18)

    def test_counts_sum_to_total(self):
        counts = _sample_assessment().counts()
        for domain in DOMAINS:
            self.assertEqual(sum(counts[domain].values()), 18)

    def test_shares_are_complete(self):
        for domain, row in _sample_assessment().shares().items():
            self.assertAlmostEqual(sum(row.values()), 1.0, places=12)

    def test_invalid_level_rejected(self):
        text = "study,D1,D2,D3,D4,D5,Overall\nA,Low,Low,Low,Low,Low,Maybe\n"
        with self.assertRaises(Rob2Error):
            parse_rob2_csv(text)

    def test_missing_domain_column_rejected(self):
        with self.assertRaises(Rob2Error):
            parse_rob2_csv("study,D1,D2,D3,D4,D5\nA,Low,Low,Low,Low,Low\n")

    def test_missing_study_column_rejected(self):
        with self.assertRaises(Rob2Error):
            parse_rob2_csv("D1,D2,D3,D4,D5,Overall\nLow,Low,Low,Low,Low,Low\n")

    def test_empty_table_rejected(self):
        with self.assertRaises(Rob2Error):
            parse_rob2_csv("study,D1,D2,D3,D4,D5,Overall\n")

    def test_alias_values(self):
        text = "Study,D1,D2,D3,D4,D5,Overall\nA,low,some_concerns,HIGH,some concerns,Low,Low\n"
        study = parse_rob2_csv(text).studies[0]
        self.assertEqual(study.judgements[:3], ("Low", "Some concerns", "High"))

    def test_assess_requires_studies(self):
        with self.assertRaises(Rob2Error):
            assess([])

    def test_blank_rows_skipped(self):
        text = "study,D1,D2,D3,D4,D5,Overall\n,Low,Low,Low,Low,Low,Low\nA,Low,Low,Low,Low,Low,Low\n"
        self.assertEqual(parse_rob2_csv(text).total, 1)

    def test_as_dict_percentages(self):
        payload = _sample_assessment().as_dict()
        self.assertEqual(payload["total_studies"], 18)
        self.assertEqual(payload["domains"]["D1"]["counts"]["High"], 5)


class TestRob2Svg(unittest.TestCase):
    def test_traffic_is_xml(self):
        root = ET.fromstring(render_traffic_svg(_sample_assessment()).encode())
        self.assertTrue(root.tag.endswith("svg"))

    def test_summary_is_xml(self):
        root = ET.fromstring(render_summary_svg(_sample_assessment()).encode())
        self.assertTrue(root.tag.endswith("svg"))

    def test_every_judgement_drawn(self):
        svg = render_traffic_svg(_sample_assessment())
        self.assertEqual(svg.count("<circle"), 18 * len(DOMAINS) + 3)

    def test_level_colours_present(self):
        svg = render_summary_svg(_sample_assessment())
        for colour in ("#2f7d4f", "#d9a300", "#b23a48"):
            self.assertIn(colour, svg)

    def test_deterministic_output(self):
        assessment = _sample_assessment()
        self.assertEqual(render_traffic_svg(assessment), render_traffic_svg(assessment))
        self.assertEqual(render_summary_svg(assessment), render_summary_svg(assessment))

    def test_study_names_present(self):
        svg = render_traffic_svg(_sample_assessment())
        self.assertIn("Synthetic study 01", svg)

    def test_domain_names_present(self):
        svg = render_summary_svg(_sample_assessment())
        self.assertIn("Randomisation process", svg)
        self.assertIn("Overall risk of bias", svg)

    def test_long_study_label_truncated(self):
        label = fit_label("x" * 200, 200, 11.5)
        self.assertLess(len(label), 60)
        self.assertTrue(label.endswith("\u2026"))

    def test_fit_label_keeps_short_text(self):
        self.assertEqual(fit_label("S01", 200, 11.5), "S01")

    def test_segment_widths_sum_to_bar(self):
        self.assertEqual(sum(segment_widths([8, 5, 5], 400)), 400)
        self.assertEqual(sum(segment_widths([18, 0, 0], 400)), 400)

    def test_segment_widths_largest_remainder(self):
        widths = segment_widths([1, 1, 1], 100)
        self.assertEqual(widths, [34, 33, 33])

    def test_zero_total(self):
        self.assertEqual(segment_widths([0, 0, 0], 400), [0, 0, 0])

    def test_escaping_in_study_names(self):
        assessment = assess(
            [type(_sample_assessment().studies[0])("A & B <x>", ("Low",) * 5 + ("Low",))]
        )
        svg = render_traffic_svg(assessment)
        self.assertIn("A &amp; B &lt;x&gt;", svg)
        ET.fromstring(svg.encode())


class TestChecklist(unittest.TestCase):
    def test_twenty_seven_items(self):
        self.assertEqual(len(ITEMS), 27)

    def test_numbering_is_sequential(self):
        self.assertEqual([item[0] for item in ITEMS], list(range(1, 28)))

    def test_english_markdown_checkboxes(self):
        text = checklist_markdown("en")
        self.assertEqual(text.count("- [ ]"), 27)
        self.assertIn("PRISMA 2020 checklist (27 items)", text)

    def test_chinese_markdown(self):
        text = checklist_markdown("zh")
        self.assertEqual(text.count("- [ ]"), 27)
        self.assertIn("PRISMA 2020 核对清单（27 项）", text)

    def test_items_language_switch(self):
        english = checklist_items("en")
        chinese = checklist_items("zh")
        self.assertEqual(english[0]["title"], "Identify the report as a systematic review.")
        self.assertIn("系统综述", chinese[0]["title"])

    def test_json_is_valid(self):
        payload = json.loads(checklist_json("en"))
        self.assertEqual(payload["items_total"], 27)
        self.assertEqual(len(payload["items"]), 27)

    def test_canonical_links(self):
        payload = json.loads(checklist_json("zh"))
        self.assertEqual(payload["links"], LINKS)
        self.assertEqual(LINKS["checklist_en"], "https://global.jikeyan.cn/en/checklists/prisma/")
        self.assertEqual(LINKS["checklist_zh"], "https://jikeyan.cn/checklists/prisma/")
        self.assertEqual(LINKS["mesh_matrix"], "https://global.jikeyan.cn/en/mesh/")

    def test_related_tools(self):
        names = [tool["name"] for tool in json.loads(checklist_json("en"))["related_tools"]]
        self.assertIn("jikeyan-research-mcp", names)
        self.assertIn("pubmed-mesh-clinical-queries-cli", names)

    def test_mesh_scale_stated(self):
        self.assertIn("30,956", checklist_markdown("zh"))


class TestCli(unittest.TestCase):
    def test_version(self):
        result = _run("--version")
        self.assertEqual(result.returncode, 0)
        self.assertIn("prisma-review 1.0.0", result.stdout)

    def test_flow_to_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "flow.svg"
            result = _run("flow", *FLOW_ARGS, "--out", str(target))
            self.assertEqual(result.returncode, 0, result.stderr)
            ET.fromstring(target.read_text(encoding="utf-8").encode())

    def test_flow_to_stdout(self):
        result = _run("flow", *FLOW_ARGS)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("<svg", result.stdout)

    def test_flow_arithmetic_error_exit_2(self):
        args = list(FLOW_ARGS)
        args[args.index("--screened") + 1] = "900"
        result = _run("flow", *args)
        self.assertEqual(result.returncode, 2)
        self.assertIn("arithmetic error", result.stderr)
        self.assertIn("identification", result.stderr)

    def test_flow_missing_count_exit_2(self):
        result = _run("flow", "--identified", "10")
        self.assertEqual(result.returncode, 2)
        self.assertIn("missing required count", result.stderr)

    def test_flow_json_flag(self):
        result = _run("flow", *FLOW_ARGS, "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["screened"], 928)
        self.assertEqual(payload["excluded_ft_total"], 60)

    def test_flow_from_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "counts.json"
            source.write_text(
                json.dumps(
                    {
                        "identified": 100,
                        "duplicates": 10,
                        "screened": 90,
                        "excluded_ta": 60,
                        "sought": 30,
                        "not_retrieved": 5,
                        "assessed": 25,
                        "excluded_ft": {"Other": 15},
                        "included": 10,
                        "lang": "zh",
                    }
                ),
                encoding="utf-8",
            )
            target = Path(tmp) / "flow.svg"
            result = _run("flow", "--from-json", str(source), "--out", str(target))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("已筛选记录", target.read_text(encoding="utf-8"))

    def test_flow_from_json_invalid(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "bad.json"
            source.write_text('{"identified": 5}', encoding="utf-8")
            result = _run("flow", "--from-json", str(source))
            self.assertEqual(result.returncode, 2)

    def test_dedup_writes_three_formats(self):
        with tempfile.TemporaryDirectory() as tmp:
            ris = Path(tmp) / "out.ris"
            bib = Path(tmp) / "out.bib"
            csv = Path(tmp) / "out.csv"
            counts = Path(tmp) / "counts.json"
            result = _run(
                "dedup",
                str(ROOT / "examples" / "pubmed_demo.ris"),
                str(ROOT / "examples" / "embase_demo.bib"),
                str(ROOT / "examples" / "scopus_demo.csv"),
                "--out-ris", str(ris),
                "--out-bib", str(bib),
                "--out-csv", str(csv),
                "--counts-out", str(counts),
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(len(parse_ris(ris.read_text(encoding="utf-8"))), 9)
            self.assertTrue(bib.read_text(encoding="utf-8").startswith("@article{"))
            payload = json.loads(counts.read_text(encoding="utf-8"))
            self.assertEqual(payload["records_screened"], 9)

    def test_dedup_missing_file_exit_1(self):
        result = _run("dedup", str(ROOT / "examples" / "nope.ris"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("file not found", result.stderr)

    def test_dedup_unsupported_exit_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "notes.txt"
            bad.write_text("just prose", encoding="utf-8")
            result = _run("dedup", str(bad))
            self.assertEqual(result.returncode, 2)
            self.assertIn("cannot detect", result.stderr)

    def test_rob2_writes_both_plots(self):
        with tempfile.TemporaryDirectory() as tmp:
            traffic = Path(tmp) / "traffic.svg"
            summary = Path(tmp) / "summary.svg"
            result = _run(
                "rob2",
                "--input", str(ROOT / "examples" / "rob2_sample.csv"),
                "--out-traffic", str(traffic),
                "--out-summary", str(summary),
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            ET.fromstring(traffic.read_text(encoding="utf-8").encode())
            ET.fromstring(summary.read_text(encoding="utf-8").encode())

    def test_rob2_invalid_exit_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.csv"
            bad.write_text(
                "study,D1,D2,D3,D4,D5,Overall\nA,Low,Low,Low,Low,Low,Unsure\n",
                encoding="utf-8",
            )
            result = _run("rob2", "--input", str(bad))
            self.assertEqual(result.returncode, 2)
            self.assertIn("expected", result.stderr)

    def test_rob2_missing_file_exit_1(self):
        result = _run("rob2", "--input", str(ROOT / "examples" / "none.csv"))
        self.assertEqual(result.returncode, 1)

    def test_rob2_json(self):
        result = _run("rob2", "--input", str(ROOT / "examples" / "rob2_sample.csv"), "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["total_studies"], 18)

    def test_checklist_stdout(self):
        result = _run("checklist", "--lang", "en", "--format", "md")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count("- [ ]"), 27)

    def test_checklist_json_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "checklist.json"
            result = _run("checklist", "--lang", "zh", "--format", "json", "--out", str(target))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(target.read_text(encoding="utf-8"))["language"], "zh")


class TestGalleryDeterminism(unittest.TestCase):
    def test_flow_gallery_matches(self):
        svg = render_flow_svg(
            PrismaCounts(
                1240, 312, 928, 840, 88, 4, 84,
                (("Wrong population", 32), ("No control", 18), ("Protocol only", 10)),
                24,
                title="Synthetic demonstration review of exercise in hypertension",
            )
        )
        self.assertEqual(svg, (ROOT / "gallery" / "prisma2020_flow.svg").read_text(encoding="utf-8"))

    def test_flow_zh_gallery_matches(self):
        svg = render_flow_svg(
            PrismaCounts(
                1240, 312, 928, 840, 88, 4, 84,
                (("Wrong population", 32), ("No control", 18), ("Protocol only", 10)),
                24,
                lang="zh",
            ),
            lang="zh",
        )
        self.assertEqual(svg, (ROOT / "gallery" / "prisma2020_flow_zh.svg").read_text(encoding="utf-8"))

    def test_rob2_gallery_matches(self):
        assessment = _sample_assessment()
        self.assertEqual(
            render_traffic_svg(assessment),
            (ROOT / "gallery" / "rob2_sample_traffic.svg").read_text(encoding="utf-8"),
        )
        self.assertEqual(
            render_summary_svg(assessment),
            (ROOT / "gallery" / "rob2_sample_summary.svg").read_text(encoding="utf-8"),
        )

    def test_checklist_gallery_matches(self):
        self.assertEqual(
            checklist_markdown("en"),
            (ROOT / "gallery" / "prisma2020_checklist.md").read_text(encoding="utf-8"),
        )


class TestPackaging(unittest.TestCase):
    def test_pyproject_metadata(self):
        text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('name = "medical-systematic-review-prisma-cli"', text)
        self.assertIn('version = "1.0.0"', text)
        self.assertIn('requires-python = ">=3.10"', text)
        self.assertIn('prisma-review = "prisma_review_cli.cli:main"', text)
        self.assertIn("dependencies = []", text)

    def test_license_is_mit(self):
        text = (ROOT / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("MIT License", text)
        self.assertIn("Permission is hereby granted", text)

    def test_typed_marker(self):
        self.assertTrue((SRC / "prisma_review_cli" / "py.typed").is_file())

    def test_readme_documents_all_commands(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        for command in ("prisma-review dedup", "prisma-review flow", "prisma-review rob2", "prisma-review checklist"):
            self.assertIn(command, text)

    def test_no_tomllib_dependency_in_tests(self):
        import ast

        for path in list((ROOT / "tests").glob("*.py")) + list(SRC.rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom):
                    names = [node.module or ""]
                self.assertNotIn("tomllib", names, path.name)

    def test_demo_files_exist(self):
        for name in ("pubmed_demo.ris", "embase_demo.bib", "scopus_demo.csv", "rob2_sample.csv"):
            self.assertTrue((ROOT / "examples" / name).is_file(), name)


BANNED = (
    "impact factor",
    "journal impact",
    "jcr",
    "citescore",
    "中科院分区",
    "sci 分区",
    "sci分区",
    "sci-hub",
    "libgen",
    "paywall bypass",
    "paywall circumvention",
    "protected health information",
    "patient-level record",
    "medical advice",
    "clinical advice",
    "prescription",
    "dosage recommendation",
)


class TestCompliance(unittest.TestCase):
    def _files(self):
        files = [ROOT / "README.md", ROOT / "LICENSE"]
        files.extend(sorted(SRC.rglob("*.py")))
        files.extend(sorted((ROOT / "examples").glob("*")))
        files.extend(sorted((ROOT / "gallery").glob("*.md")))
        files.extend(sorted((ROOT / "gallery").glob("*.json")))
        return files

    def test_zero_red_line_hits(self):
        hits = []
        for path in self._files():
            text = path.read_text(encoding="utf-8").lower()
            for token in BANNED:
                if token in text:
                    hits.append(f"{path.relative_to(ROOT)}: {token}")
        self.assertEqual(hits, [], "compliance red-line hits: " + "; ".join(hits))

    def test_demo_data_is_marked_synthetic(self):
        text = (ROOT / "examples" / "rob2_sample.csv").read_text(encoding="utf-8")
        self.assertIn("Synthetic study", text)
        readme = (ROOT / "README.md").read_text(encoding="utf-8").lower()
        self.assertIn("synthetic", readme)

    def test_no_real_patient_fields_in_examples(self):
        for path in (ROOT / "examples").glob("*"):
            header = path.read_text(encoding="utf-8").splitlines()[0].lower()
            for token in ("mrn", "hospital number", "date of birth", "patient name"):
                self.assertNotIn(token, header)

    def test_readme_scope_statement(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8").lower()
        self.assertIn("does not provide diagnostic", readme)
        self.assertIn("synthetic", readme)

    def test_every_domain_level_has_a_colour(self):
        from prisma_review_cli.rob2 import LEVEL_COLORS

        self.assertEqual(sorted(LEVEL_COLORS), sorted(LEVELS))


if __name__ == "__main__":
    unittest.main()
