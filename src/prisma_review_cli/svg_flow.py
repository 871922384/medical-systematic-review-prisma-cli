"""Publication-grade PRISMA 2020 flow diagram as deterministic SVG.

Every coordinate is an integer, no timestamp or random value is written, and
the same counts always produce a byte-identical file.
"""

from __future__ import annotations

from .flow import PrismaCounts

__all__ = ["render_flow_svg", "flow_text", "wrap_label"]

WIDTH = 1160
MARGIN = 30
STAGE_X = 30
STAGE_W = 32
MAIN_X = 92
MAIN_W = 470
SIDE_X = 640
SIDE_W = 420
GAP = 54
LINE_H = 18
PAD = 14

INK = "#1f2933"
MUTED = "#4b5563"
BORDER = "#334155"
CARD = "#ffffff"

FONT = "Inter, 'Helvetica Neue', Helvetica, Arial, sans-serif"

STAGE_COLORS = {
    "identification": ("#e6edf7", "#1e3a5f"),
    "screening": ("#e9f1e5", "#2f4a22"),
    "included": ("#f8efe1", "#5a3d18"),
}

TEXT = {
    "en": {
        "title": "PRISMA 2020 flow diagram",
        "subtitle": "Identification, screening and inclusion counts with arithmetic validation",
        "stages": ("Identification", "Screening", "Included"),
        "identified_from": "Records identified from databases and registers",
        "identified_split": "Records identified from:",
        "databases": "Databases (n = {n})",
        "registers": "Registers (n = {n})",
        "total": "(n = {n})",
        "removed": "Records removed before screening:",
        "duplicates": "Duplicate records removed (n = {n})",
        "screened": "Records screened",
        "excluded": "Records excluded",
        "sought": "Reports sought for retrieval",
        "not_retrieved": "Reports not retrieved",
        "assessed": "Reports assessed for eligibility",
        "excluded_ft": "Reports excluded:",
        "reason": "{reason} (n = {n})",
        "included": "Studies included in review",
        "footer": "PRISMA 2020 statement structure · four conservation identities validated",
    },
    "zh": {
        "title": "PRISMA 2020 文献筛选流程图",
        "subtitle": "识别、筛选与纳入计数，附算术守恒校验",
        "stages": ("识别", "筛选", "纳入"),
        "identified_from": "数据库与注册库识别到的记录",
        "identified_split": "识别来源：",
        "databases": "数据库（n = {n}）",
        "registers": "注册库（n = {n}）",
        "total": "（n = {n}）",
        "removed": "筛选前剔除的记录：",
        "duplicates": "重复记录（n = {n}）",
        "screened": "已筛选记录",
        "excluded": "排除的记录",
        "sought": "检索获取的报告",
        "not_retrieved": "未获取的报告",
        "assessed": "评估合格性的报告",
        "excluded_ft": "排除的报告：",
        "reason": "{reason}（n = {n}）",
        "included": "纳入综述的研究",
        "footer": "PRISMA 2020 声明结构 · 四项守恒恒等式已校验",
    },
}


def flow_text(lang: str) -> dict[str, object]:
    return TEXT.get(lang, TEXT["en"])


def _esc(text: str) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )


def _char_width(char: str, size: float) -> float:
    return size * (1.0 if ord(char) > 0x2E80 else 0.55)


def wrap_label(text: str, max_width: float, size: float) -> list[str]:
    """Greedy wrap that also breaks long CJK runs character by character."""
    if not text:
        return [""]
    lines: list[str] = []
    current = ""
    for token in text.split(" "):
        candidate = token if not current else f"{current} {token}"
        if sum(_char_width(ch, size) for ch in candidate) <= max_width:
            current = candidate
            continue
        if current:
            lines.append(current)
            current = ""
        if sum(_char_width(ch, size) for ch in token) <= max_width:
            current = token
            continue
        for char in token:
            if sum(_char_width(c, size) for c in current + char) > max_width and current:
                lines.append(current)
                current = ""
            current += char
    if current:
        lines.append(current)
    return lines or [""]


def _num(value: int) -> str:
    return f"{value:,}"


def _text(
    x: float,
    y: float,
    value: str,
    *,
    size: float = 14,
    fill: str = INK,
    weight: str = "normal",
    anchor: str = "start",
    extra: str = "",
) -> str:
    return (
        f'<text x="{x:.0f}" y="{y:.0f}" font-family="{FONT}" font-size="{size:g}" '
        f'fill="{fill}" font-weight="{weight}" text-anchor="{anchor}"{extra}>'
        f"{_esc(value)}</text>"
    )


def _box(x: int, y: int, width: int, height: int) -> str:
    return (
        f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="4" ry="4" '
        f'fill="{CARD}" stroke="{BORDER}" stroke-width="1.4"/>'
    )


def _arrow(x1: int, y1: int, x2: int, y2: int) -> str:
    return (
        f'<path d="M {x1} {y1} L {x2} {y2}" fill="none" stroke="{BORDER}" '
        f'stroke-width="1.4" marker-end="url(#arrowhead)"/>'
    )


def _stage_band(y: int, height: int, label: str, kind: str) -> str:
    fill, colour = STAGE_COLORS[kind]
    cx = STAGE_X + STAGE_W / 2
    cy = y + height / 2
    return (
        f'<rect x="{STAGE_X}" y="{y}" width="{STAGE_W}" height="{height}" rx="3" '
        f'fill="{fill}" stroke="none"/>'
        f'<text transform="translate({cx:.0f} {cy:.0f}) rotate(-90)" '
        f'text-anchor="middle" font-family="{FONT}" font-size="13" '
        f'font-weight="600" fill="{colour}" letter-spacing="0.6">{_esc(label)}</text>'
    )


def _lines_height(count: int) -> int:
    return PAD * 2 + count * LINE_H


def render_flow_svg(counts: PrismaCounts, lang: str = "en") -> str:
    counts.validate()
    t = flow_text(lang)
    stages = t["stages"]  # type: ignore[assignment]
    anchor = "middle"

    lines: list[str] = []
    # --- identification box content -------------------------------------
    head_size = 14.5
    if counts.databases is not None and counts.registers is not None:
        head = wrap_label(str(t["identified_split"]), MAIN_W - PAD * 2, head_size)
        body = [
            str(t["databases"]).format(n=_num(counts.databases)),
            str(t["registers"]).format(n=_num(counts.registers)),
        ]
    else:
        head = wrap_label(str(t["identified_from"]), MAIN_W - PAD * 2, head_size)
        body = [str(t["total"]).format(n=_num(counts.identified))]
    id_lines = head + body
    id_h = _lines_height(len(id_lines))

    y_id = 108
    y_removed = y_id + 16
    removed_h = 62

    # --- screening rows --------------------------------------------------
    box_h = 62
    y_s1 = y_id + id_h + GAP
    y_s2 = y_s1 + box_h + 44
    y_s3 = y_s2 + box_h + 44
    reasons = counts.excluded_ft
    ft_h = 30 + max(1, len(reasons)) * 20 + 12
    y_included = y_s3 + box_h + GAP
    included_h = 64

    band_screen_bottom = max(y_s3 + box_h, y_s3 + ft_h) + 12
    height = y_included + included_h + 62

    # --- header ----------------------------------------------------------
    title_y = 48
    subtitle_y = 72
    lines.append(
        f'<text x="{WIDTH / 2:.0f}" y="{title_y}" text-anchor="{anchor}" '
        f'font-family="{FONT}" font-size="22" font-weight="700" fill="{INK}">'
        f"{_esc(str(t['title']))}</text>"
    )
    lines.append(
        _text(WIDTH / 2, subtitle_y, str(t["subtitle"]), size=12.5, fill=MUTED, anchor=anchor)
    )
    if counts.title:
        lines.append(
            _text(
                WIDTH / 2,
                subtitle_y + 22,
                counts.title,
                size=13,
                fill=INK,
                weight="600",
                anchor=anchor,
            )
        )
        y_id += 26
        y_removed += 26
        y_s1 += 26
        y_s2 += 26
        y_s3 += 26
        y_included += 26
        height += 26
        band_screen_bottom += 26

    # --- stage bands -----------------------------------------------------
    lines.append(_stage_band(y_id - 10, id_h + 20, str(stages[0]), "identification"))
    lines.append(_stage_band(y_s1 - 12, band_screen_bottom - y_s1 + 12, str(stages[1]), "screening"))
    lines.append(_stage_band(y_included - 10, included_h + 20, str(stages[2]), "included"))

    # --- identification --------------------------------------------------
    lines.append(_box(MAIN_X, y_id, MAIN_W, id_h))
    for index, value in enumerate(id_lines):
        lines.append(
            _text(
                MAIN_X + PAD,
                y_id + PAD + LINE_H * index + 4,
                value,
                size=head_size if index == 0 else 13,
                weight="600" if index == 0 else "normal",
                fill=INK if index == 0 else MUTED,
            )
        )
    lines.append(_box(SIDE_X, y_removed, SIDE_W, removed_h))
    lines.append(
        _text(SIDE_X + 14, y_removed + 24, str(t["removed"]), size=13.5, weight="600")
    )
    lines.append(
        _text(
            SIDE_X + 14,
            y_removed + 46,
            str(t["duplicates"]).format(n=_num(counts.duplicates)),
            size=13,
            fill=MUTED,
        )
    )
    lines.append(
        _arrow(
            MAIN_X + MAIN_W,
            y_id + id_h // 2,
            SIDE_X - 4,
            y_removed + removed_h // 2,
        )
    )

    # --- screening -------------------------------------------------------
    rows = [
        (y_s1, str(t["screened"]), counts.screened, str(t["excluded"]), counts.excluded_ta),
        (y_s2, str(t["sought"]), counts.sought, str(t["not_retrieved"]), counts.not_retrieved),
    ]
    for row_y, main_label, main_count, side_label, side_count in rows:
        lines.append(_box(MAIN_X, row_y, MAIN_W, box_h))
        lines.append(_text(MAIN_X + PAD, row_y + 26, main_label, size=14, weight="600"))
        lines.append(
            _text(MAIN_X + PAD, row_y + 48, f"(n = {_num(main_count)})", size=13, fill=MUTED)
        )
        lines.append(_box(SIDE_X, row_y, SIDE_W, box_h))
        lines.append(_text(SIDE_X + 14, row_y + 26, side_label, size=13.5, weight="600"))
        lines.append(
            _text(SIDE_X + 14, row_y + 48, f"(n = {_num(side_count)})", size=13, fill=MUTED)
        )
        lines.append(_arrow(MAIN_X + MAIN_W, row_y + box_h // 2, SIDE_X - 4, row_y + box_h // 2))

    # S1 -> S2, S2 -> S3 vertical flow
    lines.append(_arrow(MAIN_X + MAIN_W // 2, y_s1 + box_h, MAIN_X + MAIN_W // 2, y_s2 - 4))
    lines.append(_arrow(MAIN_X + MAIN_W // 2, y_s2 + box_h, MAIN_X + MAIN_W // 2, y_s3 - 4))

    lines.append(_box(MAIN_X, y_s3, MAIN_W, box_h))
    lines.append(_text(MAIN_X + PAD, y_s3 + 26, str(t["assessed"]), size=14, weight="600"))
    lines.append(
        _text(MAIN_X + PAD, y_s3 + 48, f"(n = {_num(counts.assessed)})", size=13, fill=MUTED)
    )

    # full-text exclusions
    lines.append(_box(SIDE_X, y_s3 - 4, SIDE_W, ft_h))
    lines.append(_text(SIDE_X + 14, y_s3 + 20, str(t["excluded_ft"]), size=13.5, weight="600"))
    if reasons:
        for index, (reason, count) in enumerate(reasons):
            lines.append(
                _text(
                    SIDE_X + 18,
                    y_s3 + 42 + index * 20,
                    str(t["reason"]).format(reason=reason, n=_num(count)),
                    size=12.5,
                    fill=MUTED,
                )
            )
    else:
        lines.append(
            _text(
                SIDE_X + 18,
                y_s3 + 42,
                f"(n = {_num(counts.excluded_ft_total)})",
                size=12.5,
                fill=MUTED,
            )
        )
    lines.append(_arrow(MAIN_X + MAIN_W, y_s3 + box_h // 2, SIDE_X - 4, y_s3 + 26))

    # --- included --------------------------------------------------------
    lines.append(_arrow(MAIN_X + MAIN_W // 2, y_s3 + box_h, MAIN_X + MAIN_W // 2, y_included - 4))
    lines.append(_box(MAIN_X, y_included, MAIN_W, included_h))
    lines.append(
        _text(MAIN_X + PAD, y_included + 28, str(t["included"]), size=14.5, weight="600")
    )
    lines.append(
        _text(
            MAIN_X + PAD,
            y_included + 50,
            f"(n = {_num(counts.included)})",
            size=13.5,
            weight="600",
            fill=INK,
        )
    )

    # --- footer ----------------------------------------------------------
    lines.append(
        _text(
            MARGIN,
            height - 26,
            str(t["footer"]),
            size=11,
            fill="#6b7280",
        )
    )

    head = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" '
        f'viewBox="0 0 {WIDTH} {height}" role="img">\n'
        f"<title>{_esc(str(t['title']))}</title>\n"
        f"<desc>{_esc(str(t['footer']))}</desc>\n"
        "<defs>\n"
        '<marker id="arrowhead" viewBox="0 0 10 10" refX="9" refY="5" '
        'markerWidth="7" markerHeight="7" orient="auto-start-reverse">\n'
        f'<path d="M 0 0 L 10 5 L 0 10 z" fill="{BORDER}"/>\n'
        "</marker>\n"
        "</defs>\n"
        f'<rect x="0" y="0" width="{WIDTH}" height="{height}" fill="#ffffff"/>\n'
        f'<g stroke-linecap="round" stroke-linejoin="round">\n'
    )
    return head + "\n".join(lines) + "\n</g>\n</svg>\n"
