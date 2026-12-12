# medical-systematic-review-prisma-cli

**Zero-dependency Python CLI for PRISMA 2020 deliverables: a publication-grade SVG flow diagram with arithmetic validation, deterministic RIS / BibTeX / CSV de-duplication, and Cochrane RoB 2 traffic-light plus weighted summary plots.**

面向系统综述方法学教学的零依赖 Python 命令行工具：PRISMA 2020 出版级 SVG 流程图（内置算术守恒校验）、RIS / BibTeX / CSV 三格式确定性去重、以及 Cochrane RoB 2 交通灯图与汇总条形图。

`pip install medical-systematic-review-prisma-cli` · Python ≥ 3.10 · standard library only · MIT.

---

## Why this exists / 为什么做这个

Every systematic review repeats the same three chores: proving the screening counts add up, turning four database exports into one de-duplicated set, and drawing figures that a journal will accept. Each chore is small, each is easy to get subtly wrong, and existing tools usually pull in a browser automation stack or a spreadsheet.

本工具把这三件事做成一个不联网、不依赖第三方包、输出可复现的命令行程序。每个数字都会被校验，每个图都是纯文本 SVG，可以用 `git diff` 审阅。

## Install / 安装

```bash
pip install medical-systematic-review-prisma-cli
prisma-review --version
```

From a checkout:

```bash
git clone https://github.com/871922384/medical-systematic-review-prisma-cli.git
cd medical-systematic-review-prisma-cli
python3 -m pip install -e .
python3 -m unittest discover -s tests -v
```

No account, no API key, no network call at run time.

---

## 1. `prisma-review dedup` — three-level de-duplication

```bash
prisma-review dedup pubmed.ris embase.bib scopus.csv \
  --out-ris merged.ris --out-bib merged.bib --out-csv merged.csv \
  --counts-out counts.json
```

The command prints the PRISMA screening counts to stdout and, when asked, writes the merged record set in any of the three formats.

```json
{
  "identified_per_source": {"pubmed.ris": 5, "embase.bib": 4, "scopus.csv": 4},
  "identified_total": 13,
  "duplicates_removed": 4,
  "records_screened": 9,
  "duplicates_by_level": {"doi": 1, "pmid": 1, "title_year": 2},
  "records_with_doi": 8,
  "records_with_pmid": 4
}
```

**Match order** — a record is removed when any key matches a record already kept:

| Level | Key | Normalisation |
| --- | --- | --- |
| 1 | DOI | resolver prefixes dropped, lowercased, whitespace removed |
| 2 | PMID | digits extracted from `AN`, `PM` or `PMID: …` |
| 3 | Title + year | NFKC, casefold, punctuation folded, whitespace collapsed |

Kept records never lose information: a duplicate only fills fields the kept record is missing. Input order and the first-seen metadata are preserved, so the merged file is byte-stable across runs.

### Supported inputs

| Format | Detection | Fields read |
| --- | --- | --- |
| RIS | `TY  - `, `.ris` | `TI`/`T1`, `DO`, `AN`/`PM`, `PY`, `AU`/`A1`, `JO`/`T2`, `AB` |
| BibTeX | `@article{`, `.bib` / `.bibtex` | `title`, `doi`, `pmid`, `year`, `author`, `journal`, `abstract` |
| CSV | header row, `.csv` | PubMed export headers and tidy sheets (`Title`, `DOI`, `PMID`, `Publication Year`, `Authors`, `Journal/Publication Title`, `Abstract`) |

CSV ingestion accepts UTF-8 with or without a BOM, RFC 4180 quoting, embedded commas and newlines, and case-insensitive header aliases.

---

## 2. `prisma-review flow` — PRISMA 2020 SVG diagram

```bash
prisma-review flow \
  --identified 1240 --duplicates 312 --screened 928 \
  --excluded-ta 840 --sought 88 --not-retrieved 4 --assessed 84 \
  --excluded-ft "Wrong population:32,No control:18,Protocol only:10" \
  --included 24 \
  --title "Exercise for hypertension in adults" \
  --out prisma2020.svg
```

The diagram follows the published PRISMA 2020 three-stage structure — **Identification → Screening → Included** — with the main flow on the left and exclusion boxes on the right, stage bands, routed arrows, integer-only geometry and embedded fonts fallback. English and Chinese layouts are both supported:

```bash
prisma-review flow --lang zh ... --out prisma2020-zh.svg
prisma-review flow --from-json counts.json --out prisma2020.svg
```

### Four conservation identities

The command refuses to draw a diagram that does not add up. Each identity is checked before rendering; any violation prints every failed identity to stderr and exits with code **2**:

| Identity | Check |
| --- | --- |
| Identification | `identified - duplicates = screened` |
| Title/abstract screening | `screened - excluded_ta = sought` |
| Retrieval | `sought - not_retrieved = assessed` |
| Full-text assessment | `assessed - sum(excluded_ft) = included` |

```text
prisma-review: arithmetic error: identification: identified - duplicates = screened does not hold (928 != 900)
```

Optional `--databases` and `--registers` split the identification box and must sum to `--identified`. `--json` prints the validated counts; `--from-json` reads the same keys back, which makes the diagram reproducible from a registry of numbers. `--excluded-ft` accepts `Reason:count` pairs separated by commas; reasons cannot contain a comma or a colon (use `--from-json` for those).

---

## 3. `prisma-review rob2` — traffic-light and summary plots

```bash
prisma-review rob2 --input studies.csv \
  --out-traffic rob2-traffic.svg \
  --out-summary rob2-summary.svg
```

Input is a CSV with one row per study and the five RoB 2 domains plus the overall judgement:

```csv
study,D1,D2,D3,D4,D5,Overall
Synthetic study 01,Low,Low,Low,Low,Low,Low
Synthetic study 02,Some concerns,Low,Low,Low,Some concerns,Some concerns
Synthetic study 03,High,Some concerns,Low,Low,Some concerns,Some concerns
```

| Domain | Meaning |
| --- | --- |
| D1 | Randomisation process |
| D2 | Deviations from intended interventions |
| D3 | Missing outcome data |
| D4 | Measurement of the outcome |
| D5 | Selection of the reported result |
| Overall | Overall risk of bias |

Values are `Low`, `Some concerns` or `High` (case-insensitive; `some_concerns` is accepted). Any other value, a missing domain column or an empty table exits with code **2** and names the offending row.

* **Traffic-light plot** — one row per study, one column per domain, coloured circles with `+`, `!` and `x` glyphs, plus a domain key and legend.
* **Summary bar plot** — 100 % stacked bars per domain with largest-remainder widths so every bar is exactly 400 px, integer percentages, `Low / Some / High` counts in the gutter and a weighted note that one study contributes one unit.

`--json` prints the domain counts and one-decimal percentages instead of drawing.

---

## 4. `prisma-review checklist` — 27 items, two languages

```bash
prisma-review checklist --lang en --format md
prisma-review checklist --lang zh --format json --out prisma2020-checklist.json
```

Seven sections (Title, Abstract, Introduction, Methods, Results, Discussion, Other information) and the 27 PRISMA 2020 items, each with an English and a Chinese statement and a Markdown `- [ ]` checkbox. The Markdown and JSON outputs carry the canonical entry points:

- English checklist — <https://global.jikeyan.cn/en/checklists/prisma/>
- 中文核对单 — <https://jikeyan.cn/checklists/prisma/>
- MeSH × Design matrix (30,956 descriptors × 10 designs) — <https://global.jikeyan.cn/en/mesh/>

Related open tools in the same ecosystem:

- [`jikeyan-research-mcp`](https://github.com/871922384/jikeyan-research-mcp) — no-auth MCP tools including the PRISMA reporting-checklist tool.
- [`pubmed-mesh-clinical-queries-cli`](https://github.com/871922384/pubmed-mesh-clinical-queries-cli) — balanced PubMed / Europe PMC / OpenAlex query builder with a PRISMA-S record.

---

## Exit codes / 退出码

| Code | Meaning |
| --- | --- |
| `0` | Success |
| `1` | Missing or unreadable file |
| `2` | Invalid input: arithmetic violation, bad RoB 2 value, undetectable format |

## Determinism / 可复现性

- Every SVG coordinate is an integer; no float, timestamp, random id or environment value is written.
- CSV output uses `\n` line endings and a fixed column order; BibTeX uses a fixed field order and deterministic keys.
- The repository commits the gallery artefacts and the test suite regenerates them, so `git diff` fails loudly if output drifts.

## Repository layout / 目录

| Path | Role |
| --- | --- |
| `src/prisma_review_cli/` | parsers, de-duplication, PRISMA counts, SVG renderers, checklist, CLI |
| `tests/` | `unittest` suite (parsers, arithmetic, SVG validity, RoB 2, CLI, compliance) |
| `examples/` | synthetic RIS / BibTeX / CSV exports and a RoB 2 sheet |
| `gallery/` | committed outputs used by the determinism tests |
| `.github/workflows/ci.yml` | Python 3.10–3.13 tests, wheel build, CLI smoke, gallery parity |

## Scope and compliance / 范围与合规

This is a methods-teaching and manuscript-preparation aid. It formats counts and assessments that the review team has already made; it does not search databases, appraise studies, or decide inclusion.

- It does not provide diagnostic or treatment guidance for any person.
- It stores no patient-level data and is not designed to receive any; bundled examples are 100 % synthetic and labelled as such.
- It does not access publisher content and contains no mechanism to circumvent access controls.
- It publishes no citation-metric scores, journal ranking or partition data and makes no claim of institutional endorsement.
- RoB 2 judgements are transcribed from the review team's assessment; the plots visualise them and do not score bias.

## License / 许可

MIT. See [LICENSE](LICENSE).
