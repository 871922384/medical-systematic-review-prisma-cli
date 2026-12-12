"""PRISMA 2020 27-item checklist in English and Chinese."""

from __future__ import annotations

import json

__all__ = [
    "SECTIONS",
    "ITEMS",
    "LINKS",
    "RELATED",
    "checklist_items",
    "checklist_markdown",
    "checklist_json",
]

SECTIONS = {
    "TITLE": ("Title", "标题"),
    "ABSTRACT": ("Abstract", "摘要"),
    "INTRODUCTION": ("Introduction", "引言"),
    "METHODS": ("Methods", "方法"),
    "RESULTS": ("Results", "结果"),
    "DISCUSSION": ("Discussion", "讨论"),
    "OTHER": ("Other information", "其他信息"),
}

# (number, section, subsection_en, subsection_zh, item_en, item_zh)
ITEMS = (
    (
        1,
        "TITLE",
        "Title",
        "标题",
        "Identify the report as a systematic review.",
        "在标题中明确报告为系统综述。",
    ),
    (
        2,
        "ABSTRACT",
        "Abstract",
        "摘要",
        "Present a structured abstract that follows the PRISMA 2020 for Abstracts checklist.",
        "按 PRISMA 2020 摘要清单提交结构式摘要。",
    ),
    (
        3,
        "INTRODUCTION",
        "Rationale",
        "背景",
        "Describe the rationale for the review in the context of existing knowledge.",
        "结合现有知识说明开展本综述的理由。",
    ),
    (
        4,
        "INTRODUCTION",
        "Objectives",
        "目的",
        "Provide an explicit statement of the objective(s) or question(s) the review addresses.",
        "明确陈述本综述要回答的目标或问题。",
    ),
    (
        5,
        "METHODS",
        "Eligibility criteria",
        "纳入标准",
        "Specify the inclusion and exclusion criteria for the review and how studies were grouped for the syntheses.",
        "说明纳入与排除标准，以及合并分析时研究的分组方式。",
    ),
    (
        6,
        "METHODS",
        "Information sources",
        "信息来源",
        "Specify all databases, registers, websites, organisations, reference lists and other sources searched or consulted, and the date each was last searched or consulted.",
        "列出检索或咨询的全部数据库、注册库、网站、机构、参考文献列表等来源，并注明各来源最后检索或咨询的日期。",
    ),
    (
        7,
        "METHODS",
        "Search strategy",
        "检索策略",
        "Present the full search strategies for all databases, registers and websites, including any filters and limits used.",
        "给出全部数据库、注册库与网站的完整检索式，包括所用过滤器与限制条件。",
    ),
    (
        8,
        "METHODS",
        "Selection process",
        "筛选流程",
        "Specify the methods used to decide whether a study met the inclusion criteria, including how many reviewers screened each record and each report retrieved, whether they worked independently, and any automation tools used.",
        "说明判定研究是否符合纳入标准的方法：每条记录与每份全文由几位评价者筛选、是否独立完成，以及是否使用自动化工具。",
    ),
    (
        9,
        "METHODS",
        "Data collection process",
        "资料提取流程",
        "Specify the methods used to collect data from reports, including how many reviewers collected data, whether they worked independently, any processes for obtaining or confirming data from study investigators, and any automation tools used.",
        "说明从报告中提取资料的方法：提取人数、是否独立、向原作者索取或核对资料的流程，以及是否使用自动化工具。",
    ),
    (
        10,
        "METHODS",
        "Data items",
        "资料条目",
        "List and define all outcomes for which data were sought, and all other variables for which data were sought, and any assumptions made about missing or unclear information.",
        "列出并定义拟收集的全部结局指标与其他变量，以及处理缺失或不明确信息时所作假设。",
    ),
    (
        11,
        "METHODS",
        "Study risk of bias assessment",
        "偏倚风险评估",
        "Specify the methods used to assess risk of bias in the included studies, including the tool(s) used, how many reviewers assessed each study and whether they worked independently, and any automation tools used.",
        "说明纳入研究的偏倚风险评估方法：所用工具、每项研究的评价人数与独立性，以及是否使用自动化工具。",
    ),
    (
        12,
        "METHODS",
        "Effect measures",
        "效应指标",
        "Specify for each outcome the effect measure(s) used in the synthesis or presentation of results.",
        "说明每个结局在合并或呈现结果时采用的效应指标。",
    ),
    (
        13,
        "METHODS",
        "Synthesis methods",
        "合并方法",
        "Describe the processes used to decide which studies were eligible for each synthesis; any methods required to prepare the data; any methods used to tabulate or visually display results; any methods used to synthesise results with a rationale for the choice; and any methods used to explore possible causes of heterogeneity.",
        "说明各次合并纳入哪些研究的判定过程、数据准备方法、制表或可视化方法、合并方法及选择理由，以及探讨异质性来源的方法。",
    ),
    (
        14,
        "METHODS",
        "Reporting bias assessment",
        "报告偏倚评估",
        "Describe any methods used to assess risk of bias due to missing results in a synthesis, arising from reporting biases.",
        "说明评估因报告偏倚导致缺失结果风险的方法。",
    ),
    (
        15,
        "METHODS",
        "Certainty assessment",
        "证据确定性评估",
        "Describe any methods used to assess certainty in the body of evidence for an outcome.",
        "说明评估某结局证据体确定性的方法。",
    ),
    (
        16,
        "RESULTS",
        "Study selection",
        "研究筛选",
        "Describe the results of the search and selection process, from the number of records identified to the number of studies included, ideally with a flow diagram.",
        "描述检索与筛选结果，从识别记录数到最终纳入研究数，建议附流程图。",
    ),
    (
        17,
        "RESULTS",
        "Study characteristics",
        "研究特征",
        "Cite the included studies and present their characteristics.",
        "引用纳入研究并呈现其基本特征。",
    ),
    (
        18,
        "RESULTS",
        "Risk of bias in studies",
        "研究偏倚风险",
        "Present assessments of risk of bias for each included study.",
        "呈现每项纳入研究的偏倚风险评估结果。",
    ),
    (
        19,
        "RESULTS",
        "Results of individual studies",
        "单项研究结果",
        "For all outcomes, present, for each study, summary statistics and effect estimates, and an appropriate measure of precision.",
        "对每个结局，呈现各研究的汇总统计量、效应估计及合适的精确度指标。",
    ),
    (
        20,
        "RESULTS",
        "Results of syntheses",
        "合并结果",
        "For each synthesis, briefly summarise the characteristics and risk of bias among contributing studies; present the results of all statistical syntheses; present the results of all investigations of possible causes of heterogeneity; and present the results of all sensitivity analyses.",
        "对每次合并，概述纳入研究的特征与偏倚风险，报告全部统计合并结果、异质性来源分析结果与敏感性分析结果。",
    ),
    (
        21,
        "RESULTS",
        "Reporting biases",
        "报告偏倚",
        "Present assessments of risk of bias due to missing results for each synthesis assessed.",
        "呈现每次合并中因结果缺失导致偏倚风险的评估结果。",
    ),
    (
        22,
        "RESULTS",
        "Certainty of evidence",
        "证据确定性",
        "Present assessments of certainty in the body of evidence for each outcome assessed.",
        "呈现每个结局证据体确定性的评估结果。",
    ),
    (
        23,
        "DISCUSSION",
        "Discussion",
        "讨论",
        "Provide a general interpretation of the results in the context of other evidence; discuss any limitations of the evidence included; discuss any limitations of the review processes; and discuss implications for practice, policy and future research.",
        "结合其他证据对结果作总体解释，讨论纳入证据的局限、综述过程的局限，以及对实践、政策与未来研究的启示。",
    ),
    (
        24,
        "OTHER",
        "Registration and protocol",
        "注册与方案",
        "Provide registration information, including the registration number, or state that the review was not registered; describe any amendments to the protocol; and describe and explain any amendments to information provided at registration.",
        "提供注册信息与注册号，或说明未注册；描述对方案的修改，并说明对注册信息所作修改及原因。",
    ),
    (
        25,
        "OTHER",
        "Support",
        "资助",
        "Describe sources of financial or non-financial support, and the role of the funders or sponsors in the review.",
        "说明财务或非财务支持来源，以及资助方或发起方在本综述中的作用。",
    ),
    (
        26,
        "OTHER",
        "Competing interests",
        "利益冲突",
        "Declare any competing interests of review authors.",
        "声明综述作者的任何利益冲突。",
    ),
    (
        27,
        "OTHER",
        "Availability of data, code and other materials",
        "数据与代码可得性",
        "Report which of the following are publicly available and where: template data collection forms; data extracted from included studies; data used for all analyses; analytic code; and any other materials used in the review.",
        "报告下列材料的公开可得情况与获取位置：资料提取表模板、从纳入研究提取的数据、分析所用数据、分析代码，以及综述使用的其他材料。",
    ),
)

LINKS = {
    "checklist_en": "https://global.jikeyan.cn/en/checklists/prisma/",
    "checklist_zh": "https://jikeyan.cn/checklists/prisma/",
    "mesh_matrix": "https://global.jikeyan.cn/en/mesh/",
}

RELATED = (
    {
        "name": "jikeyan-research-mcp",
        "url": "https://github.com/871922384/jikeyan-research-mcp",
        "what": "No-auth MCP tools including the PRISMA reporting checklist tool.",
    },
    {
        "name": "pubmed-mesh-clinical-queries-cli",
        "url": "https://github.com/871922384/pubmed-mesh-clinical-queries-cli",
        "what": "Balanced PubMed, Europe PMC and OpenAlex query builder with a PRISMA-S record.",
    },
)


def checklist_items(lang: str = "en") -> list[dict[str, object]]:
    zh = lang == "zh"
    result: list[dict[str, object]] = []
    for number, section, sub_en, sub_zh, item_en, item_zh in ITEMS:
        result.append(
            {
                "number": number,
                "section": section,
                "section_title": SECTIONS[section][1 if zh else 0],
                "subsection": sub_zh if zh else sub_en,
                "title": item_zh if zh else item_en,
            }
        )
    return result


def checklist_markdown(lang: str = "en") -> str:
    zh = lang == "zh"
    items = checklist_items(lang)
    heading = "PRISMA 2020 核对清单（27 项）" if zh else "PRISMA 2020 checklist (27 items)"
    intro = (
        "逐项勾选，勾选状态不改变条目文本；条目为方法学教学与科研排版辅助用途。"
        if zh
        else "Tick each item as the manuscript meets it; ticking does not alter the item text. "
        "This checklist supports methods teaching and manuscript preparation."
    )
    links = (
        "## 相关资源\n\n"
        f"- PRISMA 2020 中文核对单：{LINKS['checklist_zh']}\n"
        f"- PRISMA 2020 English checklist：{LINKS['checklist_en']}\n"
        f"- MeSH × Design 矩阵（30,956 条主题词 × 10 种设计）：{LINKS['mesh_matrix']}\n"
        f"- `jikeyan-research-mcp`：{RELATED[0]['url']}\n"
        f"- `pubmed-mesh-clinical-queries-cli`：{RELATED[1]['url']}\n"
        if zh
        else "## Related resources\n\n"
        f"- PRISMA 2020 checklist (English): {LINKS['checklist_en']}\n"
        f"- PRISMA 2020 checklist (Chinese): {LINKS['checklist_zh']}\n"
        f"- MeSH × Design matrix (30,956 descriptors × 10 designs): {LINKS['mesh_matrix']}\n"
        f"- `jikeyan-research-mcp`: {RELATED[0]['url']}\n"
        f"- `pubmed-mesh-clinical-queries-cli`: {RELATED[1]['url']}\n"
    )
    lines = [f"# {heading}", "", intro, ""]
    current = None
    for item in items:
        section = str(item["section"])
        if section != current:
            current = section
            lines.append(f"## {SECTIONS[section][1 if zh else 0]}")
            lines.append("")
        lines.append(
            f"- [ ] **{item['number']} · {item['subsection']}** — {item['title']}"
        )
    lines.append("")
    lines.append(links)
    return "\n".join(lines).rstrip() + "\n"


def checklist_json(lang: str = "en") -> str:
    payload = {
        "standard": "PRISMA 2020",
        "version": "2020",
        "language": "zh" if lang == "zh" else "en",
        "items_total": len(ITEMS),
        "sections": [
            {"key": key, "title": titles[1 if lang == "zh" else 0]}
            for key, titles in SECTIONS.items()
        ],
        "items": checklist_items(lang),
        "links": LINKS,
        "related_tools": list(RELATED),
        "note": (
            "条目为 PRISMA 2020 声明的方法学教学与排版辅助摘要，权威文本以声明原文为准。"
            if lang == "zh"
            else "Item wording paraphrases the PRISMA 2020 statement for methods teaching and "
            "manuscript preparation; the published statement remains authoritative."
        ),
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
