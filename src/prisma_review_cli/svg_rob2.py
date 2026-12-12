"""Deterministic RoB 2 traffic-light and weighted summary SVG plots."""

from __future__ import annotations

from .rob2 import (
    DOMAIN_NAMES,
    DOMAINS,
    LEVEL_COLORS,
    LEVEL_SYMBOLS,
    LEVELS,
    Rob2Assessment,
)

__all__ = ["render_traffic_svg", "render_summary_svg", "fit_label", "segment_widths"]

FONT = "Inter, 'Helvetica Neue', Helvetica, Arial, sans-serif"
INK = "#1f2933"
MUTED = "#4b5563"
RULE = "#d7dce1"
BORDER = "#334155"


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


def fit_label(text: str, width: float, size: float) -> str:
    """Truncate to fit a width budget, adding an ellipsis when shortened."""
    if sum(_char_width(ch, size) for ch in text) <= width:
        return text
    ellipsis = "\u2026"
    budget = width - _char_width(ellipsis, size)
    out: list[str] = []
    used = 0.0
    for char in text:
        step = _char_width(char, size)
        if used + step > budget:
            break
        out.append(char)
        used += step
    return "".join(out).rstrip() + ellipsis


def _text(x, y, value, *, size=12, fill=INK, weight="normal", anchor="start") -> str:
    return (
        f'<text x="{x:.0f}" y="{y:.0f}" font-family="{FONT}" font-size="{size:g}" '
        f'fill="{fill}" font-weight="{weight}" text-anchor="{anchor}">'
        f"{_esc(value)}</text>"
    )


def _percent(count: int, total: int) -> float:
    if not total:
        return 0.0
    return ((count * 1000 + total // 2) // total) / 10.0


def render_traffic_svg(assessment: Rob2Assessment) -> str:
    margin = 28
    label_w = 250
    col_w = 64
    width = margin * 2 + label_w + len(DOMAINS) * col_w
    header_y = 104
    row_h = 30
    rows_top = header_y + 18
    table_bottom = rows_top + assessment.total * row_h
    legend_y = table_bottom + 34
    key_lines = _domain_key_rows(width - margin * 2)
    height = legend_y + 44 + len(key_lines) * 16 + 34

    parts: list[str] = []
    parts.append(
        _text(margin, 48, "Cochrane RoB 2 traffic-light plot", size=18, weight="700")
    )
    parts.append(
        _text(
            margin,
            70,
            f"{assessment.total} studies · domains D1-D5 and the overall judgement",
            size=11.5,
            fill=MUTED,
        )
    )

    col_x0 = margin + label_w
    parts.append(
        _text(margin, header_y, "Study", size=11.5, fill=MUTED, weight="600")
    )
    for index, domain in enumerate(DOMAINS):
        cx = col_x0 + index * col_w + col_w / 2
        parts.append(
            _text(cx, header_y, domain, size=11.5, fill=MUTED, weight="600", anchor="middle")
        )
    parts.append(
        f'<path d="M {margin} {header_y + 8} L {width - margin} {header_y + 8}" '
        f'stroke="{RULE}" stroke-width="1"/>'
    )
    for index in range(1, len(DOMAINS)):
        x = col_x0 + index * col_w
        parts.append(
            f'<path d="M {x} {header_y + 8} L {x} {table_bottom}" stroke="#eef1f4" stroke-width="1"/>'
        )

    for row_index, study in enumerate(assessment.studies):
        y = rows_top + row_index * row_h
        if row_index % 2:
            parts.append(
                f'<rect x="{margin}" y="{y}" width="{width - margin * 2}" height="{row_h}" fill="#fafbfc"/>'
            )
        parts.append(
            _text(margin, y + 20, fit_label(study.study, label_w - 16, 11.5), size=11.5)
        )
        for col_index, domain in enumerate(DOMAINS):
            level = study.level(domain)
            cx = col_x0 + col_index * col_w + col_w / 2
            cy = y + row_h / 2
            parts.append(
                f'<circle cx="{cx:.0f}" cy="{cy:.0f}" r="10" fill="{LEVEL_COLORS[level]}" stroke="#ffffff" stroke-width="1.2"/>'
            )
            parts.append(
                _text(
                    cx,
                    cy + 4,
                    LEVEL_SYMBOLS[level],
                    size=12.5,
                    fill="#ffffff",
                    weight="700",
                    anchor="middle",
                )
            )
        parts.append(
            f'<path d="M {margin} {y + row_h} L {width - margin} {y + row_h}" stroke="{RULE}" stroke-width="0.8"/>'
        )

    # legend
    legend_items = [
        ("Low", "low risk of bias"),
        ("Some concerns", "some concerns"),
        ("High", "high risk of bias"),
    ]
    x = margin
    for level, label in legend_items:
        parts.append(
            f'<circle cx="{x + 8}" cy="{legend_y}" r="7" fill="{LEVEL_COLORS[level]}"/>'
        )
        parts.append(_text(x + 20, legend_y + 4, label, size=11, fill=MUTED))
        x += 20 + int(sum(_char_width(ch, 11) for ch in label)) + 34

    key_y = legend_y + 30
    for index, line in enumerate(key_lines):
        parts.append(_text(margin, key_y + index * 16, line, size=10, fill="#6b7280"))

    parts.append(
        _text(
            margin,
            height - 14,
            "Judgements follow the Cochrane RoB 2 domains; this plot formats an assessment, it does not score one.",
            size=9.5,
            fill="#8a939b",
        )
    )

    head = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img">\n'
        "<title>Cochrane RoB 2 traffic-light plot</title>\n"
        "<desc>Study-by-domain risk-of-bias judgements for five RoB 2 domains and the overall rating.</desc>\n"
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="#ffffff"/>\n'
    )
    return head + "\n".join(parts) + "\n</svg>\n"


def _domain_key_rows(max_width: float) -> list[str]:
    chunks = [f"{domain} {DOMAIN_NAMES[domain]}" for domain in DOMAINS[:5]]
    rows: list[str] = []
    current = ""
    for chunk in chunks:
        candidate = f"{current}  ·  {chunk}" if current else chunk
        if sum(_char_width(ch, 10) for ch in candidate) > max_width and current:
            rows.append(current)
            current = chunk
        else:
            current = candidate
    if current:
        rows.append(current)
    return rows


def segment_widths(counts: list[int], width: int) -> list[int]:
    """Integer largest-remainder split so segments always sum to ``width``."""
    total = sum(counts)
    if total <= 0:
        return [0 for _ in counts]
    base = [count * width // total for count in counts]
    remainder = width - sum(base)
    order = sorted(
        range(len(counts)),
        key=lambda i: (-(counts[i] * width - base[i] * total), i),
    )
    for index in order[:remainder]:
        base[index] += 1
    return base


def render_summary_svg(assessment: Rob2Assessment) -> str:
    margin = 30
    label_w = 250
    bar_x = margin + label_w
    bar_w = 400
    width = bar_x + bar_w + 210
    axis_y = 108
    rows_top = 132
    row_h = 52
    bar_h = 22
    counts = assessment.counts()
    total = assessment.total
    heights = len(DOMAINS) * row_h
    legend_y = rows_top + heights + 26
    height = legend_y + 74

    parts: list[str] = []
    parts.append(
        _text(margin, 48, "Risk-of-bias summary (RoB 2)", size=18, weight="700")
    )
    parts.append(
        _text(
            margin,
            70,
            f"Share of studies by judgement within each domain · n = {total} studies",
            size=11.5,
            fill=MUTED,
        )
    )

    # axis
    for tick in (0, 25, 50, 75, 100):
        x = bar_x + bar_w * tick / 100
        parts.append(
            f'<path d="M {x:.1f} {axis_y - 6} L {x:.1f} {rows_top + heights}" stroke="#eef1f4" stroke-width="1"/>'
        )
        parts.append(
            _text(x, axis_y - 12, f"{tick}%", size=10, fill="#6b7280", anchor="middle")
        )
    parts.append(
        _text(bar_x + bar_w + 18, axis_y - 38, "Low / Some / High", size=10, fill="#6b7280")
    )

    for row_index, domain in enumerate(DOMAINS):
        y = rows_top + row_index * row_h
        if row_index == len(DOMAINS) - 1:
            parts.append(
                f'<path d="M {margin} {y - 6} L {width - margin} {y - 6}" stroke="{RULE}" stroke-width="1"/>'
            )
        parts.append(
            _text(bar_x - 16, y + 25, DOMAIN_NAMES[domain], size=11.5, anchor="end")
        )
        parts.append(_text(margin, y + 25, domain, size=11.5, fill=MUTED, weight="600"))

        values = [counts[domain][level] for level in LEVELS]
        widths = segment_widths(values, bar_w)
        cursor = bar_x
        for level, value, seg_w in zip(LEVELS, values, widths):
            if seg_w <= 0:
                continue
            parts.append(
                f'<rect x="{cursor}" y="{y + 6}" width="{seg_w}" height="{bar_h}" '
                f'fill="{LEVEL_COLORS[level]}"/>'
            )
            if seg_w >= 44 and value:
                parts.append(
                    _text(
                        cursor + seg_w / 2,
                        y + 21,
                        f"{_percent(value, total):.1f}%",
                        size=10.5,
                        fill="#ffffff",
                        weight="600",
                        anchor="middle",
                    )
                )
            cursor += seg_w
        gutter = " / ".join(str(value) for value in values)
        parts.append(
            _text(bar_x + bar_w + 18, y + 21, gutter, size=10.5, fill=MUTED)
        )

    # legend
    x = margin
    for level in LEVELS:
        parts.append(
            f'<rect x="{x}" y="{legend_y - 9}" width="14" height="14" rx="2" fill="{LEVEL_COLORS[level]}"/>'
        )
        parts.append(_text(x + 21, legend_y + 3, level, size=11, fill=MUTED))
        x += 21 + int(sum(_char_width(ch, 11) for ch in level)) + 30
    parts.append(
        _text(margin, legend_y + 26, "One study contributes one unit to every domain bar; percentages are shares of studies.", size=10, fill="#6b7280")
    )
    parts.append(
        _text(
            margin,
            height - 14,
            "Summary bars are descriptive counts of a completed RoB 2 assessment, not a bias score.",
            size=9.5,
            fill="#8a939b",
        )
    )

    head = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img">\n'
        "<title>Risk-of-bias summary bar plot (RoB 2)</title>\n"
        "<desc>Stacked bars of low, some-concerns and high risk-of-bias judgements per RoB 2 domain.</desc>\n"
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="#ffffff"/>\n'
    )
    return head + "\n".join(parts) + "\n</svg>\n"
