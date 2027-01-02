"""Render self-hosted Atlas / Project Map SVGs in light and dark themes.

All SVGs are self-contained (inline CSS, embedded avatar data URI, zero external
fonts or scripts) so they render identically on GitHub. Entrance animations use
`animation-fill-mode: backwards` and honour `prefers-reduced-motion`, ensuring
static renderers and reduced-motion viewers always see the complete artwork.
"""

from __future__ import annotations

import datetime as dt
import math
from collections import Counter
from html import escape

SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Helvetica Neue', Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, 'Liberation Mono', monospace"

THEMES = {
    "light": {
        "bg": "#f7f2e7",
        "bg_alt": "#efe8d8",
        "grid": "#e6ddc9",
        "border": "#1f2a44",
        "border_opacity": "0.22",
        "outer_stroke": "#dcd1bb",
        "ink": "#1c263b",
        "ink_soft": "#3b475e",
        "muted": "#647084",
        "accent": "#c0392b",
        "accent_soft": "#d96b5c",
        "map_accent": "#247a48",
        "spoke": "#cdd5df",
        "ring": "#d8dee6",
        "topic_edge": "#6e7f99",
        "card_surface": "#fbf8f1",
        "card_border": "#ddd2bc",
        "chip_bg": "#ede5d3",
        "chip_stroke": "#d8ccb4",
        "chip_text": "#364257",
        "canvas_ring": "#ffffff",
        "legend_bg": "#f7f2e7",
        "legend_stroke": "#dfd5c0",
        "heat": ["#e8e0cd", "#b8dabf", "#6fb482", "#348a52", "#185930"],
    },
    "dark": {
        "bg": "#111622",
        "bg_alt": "#182032",
        "grid": "#1c2638",
        "border": "#94a9cc",
        "border_opacity": "0.22",
        "outer_stroke": "#26334a",
        "ink": "#edf2fb",
        "ink_soft": "#b6c3d7",
        "muted": "#8292aa",
        "accent": "#e25d4b",
        "accent_soft": "#f08575",
        "map_accent": "#3fb968",
        "spoke": "#283347",
        "ring": "#212b3d",
        "topic_edge": "#7b93b8",
        "card_surface": "#111622",
        "card_border": "#26334a",
        "chip_bg": "#1a2336",
        "chip_stroke": "#2a3854",
        "chip_text": "#bac7db",
        "canvas_ring": "#0d1117",
        "legend_bg": "#111622",
        "legend_stroke": "#26334a",
        "heat": ["#1a2232", "#164430", "#1f6e47", "#2ea05f", "#56d384"],
    },
}

LANGUAGE_COLORS = {
    "Rust": "#dea584",
    "Swift": "#F05138",
    "Python": "#3572A5",
    "Go": "#00ADD8",
    "Ruby": "#CC342D",
    "TeX": "#3D6117",
    "Solidity": "#AA6746",
    "TypeScript": "#3178C6",
    "JavaScript": "#F1E05A",
    "C": "#555555",
    "C++": "#F34B7D",
    "Shell": "#89E051",
    "Zig": "#EC915C",
}

LANGUAGE_ABBR = {
    "Rust": "RS",
    "Swift": "SW",
    "Python": "PY",
    "Go": "GO",
    "Ruby": "RB",
    "TeX": "TEX",
    "Solidity": "SOL",
    "TypeScript": "TS",
    "JavaScript": "JS",
    "C": "C",
    "C++": "C++",
    "Shell": "SH",
    "Zig": "ZIG",
}

GENERIC_TOPICS = {
    "open-source",
    "opensource",
    "rust",
    "swift",
    "python",
    "go",
    "golang",
    "ruby",
    "solidity",
    "typescript",
    "javascript",
    "tex",
    "latex",
}

HEAT_LEVELS = {
    "NONE": 0,
    "FIRST_QUARTILE": 1,
    "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3,
    "FOURTH_QUARTILE": 4,
}


def _lang_color(name: str | None, api_color: str | None = None) -> str:
    if name and name in LANGUAGE_COLORS:
        return LANGUAGE_COLORS[name]
    if api_color:
        return api_color
    return "#7b8ca3"


def _lang_abbr(name: str | None) -> str:
    if not name:
        return "·"
    return LANGUAGE_ABBR.get(name, name[:3].upper())


def _contrast_ink(hex_color: str) -> str:
    c = hex_color.lstrip("#")
    if len(c) != 6:
        return "#ffffff"
    r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255
    return "#1c263b" if luminance > 0.62 else "#ffffff"


def _wrap_text(text: str, max_chars: int, max_lines: int) -> list[str]:
    words = text.split()
    if not words:
        return []
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        if len(current) + 1 + len(word) <= max_chars:
            current += " " + word
        else:
            lines.append(current)
            current = word
            if len(lines) == max_lines - 1:
                break
    consumed = sum(len(line.split()) for line in lines)
    rest = " ".join(words[consumed:])
    if rest:
        if len(rest) > max_chars:
            cut = rest[: max_chars - 1]
            if " " in cut:
                cut = cut.rsplit(" ", 1)[0]
            rest = cut.rstrip(" ,;:-") + "…"
        lines.append(rest)
    return lines[:max_lines]


def _shorten(text: str, width: int) -> str:
    return text if len(text) <= width else text[: width - 1] + "…"


def _compass_rose(cx: float, cy: float, theme: dict[str, str]) -> str:
    r = 18.0
    needle_y = 14.0
    needle_x = 4.2
    return (
        f'<g transform="translate({cx:.1f} {cy:.1f})">'
        f'<circle r="{r:.1f}" fill="none" stroke="{theme["border"]}" stroke-opacity="0.38" stroke-width="1"/>'
        f'<circle r="{r - 4:.1f}" fill="none" stroke="{theme["border"]}" stroke-opacity="0.18" stroke-width="0.8"/>'
        f'<line x1="-{r + 3:.1f}" y1="0" x2="-{r - 3:.1f}" y2="0" stroke="{theme["border"]}" stroke-opacity="0.45" stroke-width="1"/>'
        f'<line x1="{r - 3:.1f}" y1="0" x2="{r + 3:.1f}" y2="0" stroke="{theme["border"]}" stroke-opacity="0.45" stroke-width="1"/>'
        f'<line x1="0" y1="{r - 3:.1f}" x2="0" y2="{r + 3:.1f}" stroke="{theme["border"]}" stroke-opacity="0.45" stroke-width="1"/>'
        f'<path d="M0 -{needle_y:.1f} L{needle_x:.1f} 0 L0 0 Z" fill="{theme["accent"]}"/>'
        f'<path d="M0 -{needle_y:.1f} L-{needle_x:.1f} 0 L0 0 Z" fill="{theme["accent_soft"]}"/>'
        f'<path d="M0 {needle_y:.1f} L{needle_x:.1f} 0 L0 0 Z" fill="{theme["border"]}" fill-opacity="0.45"/>'
        f'<path d="M0 {needle_y:.1f} L-{needle_x:.1f} 0 L0 0 Z" fill="{theme["border"]}" fill-opacity="0.22"/>'
        f'<circle r="1.8" fill="{theme["bg"]}"/>'
        f'<text y="-{r + 5:.1f}" text-anchor="middle" font-family="{MONO}" '
        f'font-size="9.5" font-weight="700" fill="{theme["ink"]}">N</text>'
        f"</g>"
    )


def _cartographic_frame(
    width: int,
    height: int,
    theme: dict[str, str],
    clip_id: str,
    grid_step: int = 40,
    surface: str | None = None,
    outer_stroke: str | None = None,
    inset: int = 7,
) -> str:
    fill = surface or theme["bg"]
    stroke = outer_stroke or theme["outer_stroke"]
    lines = []
    for x in range(grid_step, width, grid_step):
        lines.append(f'<line x1="{x}" y1="0" x2="{x}" y2="{height}" stroke="{theme["grid"]}" stroke-width="1"/>')
    for y in range(grid_step, height, grid_step):
        lines.append(f'<line x1="0" y1="{y}" x2="{width}" y2="{y}" stroke="{theme["grid"]}" stroke-width="1"/>')
    return (
        f'<defs><clipPath id="{clip_id}"><rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="12"/></clipPath></defs>'
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="12" fill="{fill}" stroke="{stroke}" stroke-width="1"/>'
        f'<g clip-path="url(#{clip_id})">{"".join(lines)}</g>'
        f'<rect x="{inset}" y="{inset}" width="{width - 2 * inset}" height="{height - 2 * inset}" rx="8" '
        f'fill="none" stroke="{theme["border"]}" stroke-opacity="{theme["border_opacity"]}" stroke-dasharray="4 4"/>'
    )


def _layout_nodes(repos: list[dict], cx: float, cy: float, width: int, height: int) -> list[dict]:
    """Place repositories around an elliptical constellation without overlapping labels."""
    if not repos:
        return []

    # Order repos by language cluster (largest/most-starred cluster first) so
    # same-language arcs stay compact and avoid crossing the central avatar.
    lang_scores: Counter[str] = Counter()
    for repo in repos:
        lang = repo.get("language") or "Other"
        lang_scores[lang] += 10 + repo.get("stars", 0) * 5

    ordered = sorted(
        repos,
        key=lambda r: (
            -lang_scores[r.get("language") or "Other"],
            r.get("language") or "Other",
            -r.get("stars", 0),
            r["name"],
        ),
    )

    n = len(ordered)
    nodes = []
    # Start near upper-left (-145 deg) so the flagship Rust cluster anchors nicely.
    start_angle = -math.radians(148)
    for i, repo in enumerate(ordered):
        stars = repo.get("stars", 0)
        radius = 12.0 + min(22.0, round(6.2 * math.sqrt(stars), 1))
        angle = start_angle + (2 * math.pi * i) / n
        # Gently alternate ring depth for an organic constellation silhouette.
        ring_scale = 0.86 if stars >= 3 else (1.06 if i % 2 == 1 else 0.90)
        rx = 260.0 * ring_scale
        ry = 142.0 * ring_scale
        x = cx + rx * math.cos(angle)
        y = cy + ry * math.sin(angle)
        nodes.append(
            {
                **repo,
                "r": radius,
                "x": x,
                "y": y,
                "label_w": max(92.0, len(_shorten(repo["name"], 25)) * 7.4 + 24.0),
            }
        )

    # Deterministic relaxation: keep nodes separated (respecting label boxes)
    # and clear of the central avatar + canvas edges.
    min_x, max_x = 88.0, width - 88.0
    min_y, max_y = 144.0, height - 58.0
    avatar_clearance = 104.0

    for _ in range(70):
        for i, a in enumerate(nodes):
            fx, fy = 0.0, 0.0
            # Repel from central avatar.
            dx_c = a["x"] - cx
            dy_c = a["y"] - cy
            dist_c = math.hypot(dx_c, dy_c) or 0.01
            min_c = avatar_clearance + a["r"]
            if dist_c < min_c:
                push = (min_c - dist_c) * 0.45
                fx += (dx_c / dist_c) * push
                fy += (dy_c / dist_c) * push

            # Repel from every other node using elliptical label-aware padding.
            for j, b in enumerate(nodes):
                if i == j:
                    continue
                dx = a["x"] - b["x"]
                dy = a["y"] - b["y"]
                req_x = (a["label_w"] + b["label_w"]) * 0.54 + 12.0
                req_y = (a["r"] + b["r"]) + 52.0
                nx = dx / req_x
                ny = dy / req_y
                norm = math.hypot(nx, ny) or 0.01
                if norm < 1.0:
                    push = (1.0 - norm) * 14.0
                    fx += (nx / norm) * push * 1.35
                    fy += (ny / norm) * push

            a["x"] = max(min_x, min(max_x, a["x"] + fx))
            a["y"] = max(min_y, min(max_y, a["y"] + fy))

    return nodes


def _build_edges(nodes: list[dict]) -> list[tuple[int, int, str, str]]:
    """Build (index_a, index_b, kind, color) edges for shared language or topics."""
    edges: list[tuple[int, int, str, str]] = []
    seen: set[tuple[int, int]] = set()

    # 1. Shared primary language clusters (connect sequentially + close small triangles).
    by_lang: dict[str, list[int]] = {}
    for idx, node in enumerate(nodes):
        lang = node.get("language")
        if lang:
            by_lang.setdefault(lang, []).append(idx)

    for lang, members in by_lang.items():
        if len(members) < 2:
            continue
        color = _lang_color(lang, nodes[members[0]].get("language_color"))
        pairs = list(zip(members, members[1:]))
        if len(members) == 3:
            pairs.append((members[0], members[2]))
        for a, b in pairs:
            key = (min(a, b), max(a, b))
            if key not in seen:
                seen.add(key)
                edges.append((a, b, "language", color))

    # 2. Shared non-generic topics (cross-language bridges!).
    for i in range(len(nodes)):
        topics_i = set(nodes[i].get("topics", [])) - GENERIC_TOPICS
        if not topics_i:
            continue
        for j in range(i + 1, len(nodes)):
            key = (i, j)
            if key in seen:
                continue
            topics_j = set(nodes[j].get("topics", [])) - GENERIC_TOPICS
            if topics_i & topics_j:
                seen.add(key)
                edges.append((i, j, "topic", ""))

    return edges


def render_map_graph(data: dict, mode: str) -> str:
    theme = THEMES[mode]
    width, height = 880, 520
    cx, cy = 440.0, 304.0
    repos = data["repos"]
    nodes = _layout_nodes(repos, cx, cy, width, height)
    edges = _build_edges(nodes)

    style = f"""
.reveal {{ animation: reveal 0.55s ease-out backwards; }}
.pop {{ transform-box: fill-box; transform-origin: center;
        animation: pop 0.55s cubic-bezier(.2,1.25,.4,1) backwards; }}
.pulse {{ transform-box: fill-box; transform-origin: center;
          animation: pulse 3.4s ease-out infinite; }}
@keyframes reveal {{ from {{ opacity: 0; }} }}
@keyframes pop {{ from {{ opacity: 0; transform: scale(0.55); }} }}
@keyframes pulse {{ 0% {{ transform: scale(0.88); opacity: 0.72; }}
                   100% {{ transform: scale(1.42); opacity: 0; }} }}
@media (prefers-reduced-motion: reduce) {{
  .reveal, .pop, .pulse {{ animation: none; }}
}}
"""

    parts: list[str] = []

    # Header typography.
    parts.append(
        f'<text x="4" y="24" font-family="{MONO}" font-size="11.5" font-weight="700" '
        f'letter-spacing="0.16em" fill="{theme["map_accent"]}">◆ PROJECT MAP</text>'
    )
    parts.append(
        f'<text x="4" y="54" font-family="{SANS}" font-size="25" font-weight="750" '
        f'letter-spacing="-0.02em" fill="{theme["ink"]}">Everything I build, and how it connects</text>'
    )
    parts.append(
        f'<text x="4" y="77" font-family="{SANS}" font-size="13.5" fill="{theme["muted"]}">'
        f"Node size reflects stars · solid arcs share a language · dashed arcs share topics</text>"
    )

    # Subtle cartographic orbital rings & inner compass ticks around the hub.
    for rx, ry in ((145, 96), (266, 154)):
        parts.append(
            f'<ellipse cx="{cx:.0f}" cy="{cy:.0f}" rx="{rx}" ry="{ry}" fill="none" '
            f'stroke="{theme["ring"]}" stroke-width="1" stroke-dasharray="3 5" opacity="0.75"/>'
        )
    for label, tx, ty in (("N", cx, cy - 52), ("S", cx, cy + 59), ("W", cx - 56, cy + 3.5), ("E", cx + 56, cy + 3.5)):
        parts.append(
            f'<text x="{tx:.1f}" y="{ty:.1f}" text-anchor="middle" font-family="{MONO}" '
            f'font-size="9" font-weight="700" fill="{theme["muted"]}" opacity="0.55">{label}</text>'
        )

    # Radial spokes from center avatar to every repo.
    for idx, node in enumerate(nodes):
        parts.append(
            f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{node["x"]:.1f}" y2="{node["y"]:.1f}" '
            f'stroke="{theme["spoke"]}" stroke-width="1" stroke-dasharray="2 3" '
            f'class="reveal" style="animation-delay:{0.06 + idx * 0.03:.2f}s"/>'
        )

    # Curved connecting arcs (language & topic relationships).
    for e_idx, (a_i, b_i, kind, color) in enumerate(edges):
        a, b = nodes[a_i], nodes[b_i]
        mx, my = (a["x"] + b["x"]) / 2, (a["y"] + b["y"]) / 2
        # Curve gently outward away from center so arcs don't slice through the avatar.
        vx, vy = mx - cx, my - cy
        vlen = math.hypot(vx, vy) or 1.0
        bend = 34.0 if kind == "language" else 46.0
        qx = mx + (vx / vlen) * bend
        qy = my + (vy / vlen) * bend
        path_id = f"arc-{mode}-{e_idx}"
        stroke = color if kind == "language" else theme["topic_edge"]
        dash = "" if kind == "language" else ' stroke-dasharray="5 4"'
        opacity = "0.62" if kind == "language" else "0.52"
        parts.append(
            f'<path id="{path_id}" d="M{a["x"]:.1f},{a["y"]:.1f} Q{qx:.1f},{qy:.1f} {b["x"]:.1f},{b["y"]:.1f}" '
            f'fill="none" stroke="{stroke}" stroke-opacity="{opacity}" stroke-width="1.6"{dash} '
            f'class="reveal" style="animation-delay:{0.32 + e_idx * 0.06:.2f}s"/>'
        )
        dur = 3.8 + (e_idx % 4) * 0.9
        begin = 0.8 + e_idx * 0.35
        parts.append(
            f'<circle r="2.6" fill="{stroke}" opacity="0.85">'
            f'<animateMotion dur="{dur:.1f}s" begin="{begin:.1f}s" repeatCount="indefinite">'
            f'<mpath href="#{path_id}"/></animateMotion></circle>'
        )

    # Repository nodes.
    for idx, node in enumerate(nodes):
        x, y, r = node["x"], node["y"], node["r"]
        lang = node.get("language")
        color = _lang_color(lang, node.get("language_color"))
        glyph_ink = _contrast_ink(color)
        name = _shorten(node["name"], 25)
        stars = node.get("stars", 0)
        sub = f"★ {stars} · {lang}" if stars and lang else (f"★ {stars}" if stars else (lang or "repo"))
        delay = f"{0.18 + idx * 0.05:.2f}s"

        inner_mark = ""
        if r >= 18:
            font_sz = 12 if r >= 26 else 9.5
            inner_mark = (
                f'<text x="{x:.1f}" y="{y + font_sz * 0.36:.1f}" text-anchor="middle" '
                f'font-family="{MONO}" font-size="{font_sz}" font-weight="800" '
                f'letter-spacing="0.04em" fill="{glyph_ink}">{escape(_lang_abbr(lang))}</text>'
            )
        else:
            inner_mark = f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.2" fill="{glyph_ink}" opacity="0.85"/>'

        parts.append(
            f'<g class="pop" style="animation-delay:{delay}">'
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r + 5.5:.1f}" fill="{color}" opacity="0.16"/>'
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{color}" stroke="{theme["canvas_ring"]}" stroke-width="2"/>'
            f"{inner_mark}"
            f'<text x="{x:.1f}" y="{y + r + 16:.1f}" text-anchor="middle" font-family="{SANS}" '
            f'font-size="12.5" font-weight="650" fill="{theme["ink"]}" '
            f'paint-order="stroke" stroke="{theme["canvas_ring"]}" stroke-width="3.5" stroke-linejoin="round">{escape(name)}</text>'
            f'<text x="{x:.1f}" y="{y + r + 30:.1f}" text-anchor="middle" font-family="{MONO}" '
            f'font-size="10.2" fill="{theme["muted"]}" '
            f'paint-order="stroke" stroke="{theme["canvas_ring"]}" stroke-width="3.5" stroke-linejoin="round">{escape(sub)}</text>'
            f"</g>"
        )

    # Central avatar medallion.
    avatar_uri = data.get("avatar_data_uri", "")
    av_r = 35
    clip_id = f"map-avatar-{mode}"
    parts.append(
        f'<circle cx="{cx:.0f}" cy="{cy:.0f}" r="{av_r + 10}" fill="none" '
        f'stroke="{theme["map_accent"]}" stroke-opacity="0.55" stroke-width="1.5" class="pulse"/>'
    )
    parts.append(
        f'<circle cx="{cx:.0f}" cy="{cy:.0f}" r="{av_r + 4}" fill="{theme["canvas_ring"]}" '
        f'stroke="{theme["map_accent"]}" stroke-width="2"/>'
    )
    if avatar_uri:
        parts.append(
            f'<defs><clipPath id="{clip_id}"><circle cx="{cx:.0f}" cy="{cy:.0f}" r="{av_r}"/></clipPath></defs>'
            f'<image href="{avatar_uri}" x="{cx - av_r:.0f}" y="{cy - av_r:.0f}" '
            f'width="{av_r * 2}" height="{av_r * 2}" clip-path="url(#{clip_id})" preserveAspectRatio="xMidYMid slice"/>'
        )
    else:
        parts.append(
            f'<circle cx="{cx:.0f}" cy="{cy:.0f}" r="{av_r}" fill="{theme["bg_alt"]}"/>'
            f'<text x="{cx:.0f}" y="{cy + 6:.0f}" text-anchor="middle" font-family="{MONO}" '
            f'font-size="16" font-weight="700" fill="{theme["ink"]}">{escape(data["user"]["login"][:2].upper())}</text>'
        )

    label = f"A project map of {len(nodes)} public repositories by {data['user']['name']}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(label)}">\n'
        f"<style>{style}</style>\n"
        + "\n".join(parts)
        + "\n</svg>\n"
    )


def render_map_legend(data: dict, mode: str) -> str:
    theme = THEMES[mode]
    width, height = 880, 42
    counts: Counter[str] = Counter()
    colors: dict[str, str] = {}
    for repo in data["repos"]:
        lang = repo.get("language")
        if lang:
            counts[lang] += 1
            colors.setdefault(lang, _lang_color(lang, repo.get("language_color")))

    items = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    pills: list[str] = []
    x = 4.0
    for lang, count in items:
        label_text = f"{lang} · {count}"
        pill_w = 30 + len(label_text) * 7.4 + 12
        if x + pill_w > width - 4:
            break
        color = colors[lang]
        pills.append(
            f'<g transform="translate({x:.1f} 6)">'
            f'<rect width="{pill_w:.1f}" height="30" rx="8" fill="{theme["legend_bg"]}" '
            f'stroke="{theme["legend_stroke"]}" stroke-width="1"/>'
            f'<rect x="9" y="8" width="14" height="14" rx="4" fill="{color}"/>'
            f'<text x="30" y="19.5" font-family="{MONO}" font-size="11.5" font-weight="600" '
            f'fill="{theme["ink"]}" xml:space="preserve">{escape(lang)}'
            f'<tspan fill="{theme["muted"]}" font-weight="400"> · {count}</tspan></text>'
            f"</g>"
        )
        x += pill_w + 10.0

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="Languages on the project map">\n'
        + "\n".join(pills)
        + "\n</svg>\n"
    )


def render_about_card(data: dict, mode: str) -> str:
    theme = THEMES[mode]
    width, height = 880, 224
    user = data["user"]
    bio_text = (user.get("bio") or "").strip()
    active_repo = data.get("latest_repo")
    if active_repo:
        suffix = f"Currently working on {active_repo}."
        full_bio = f"{bio_text}. {suffix}" if bio_text and not bio_text.endswith(".") else f"{bio_text} {suffix}".strip()
    else:
        full_bio = bio_text
    bio_lines = _wrap_text(full_bio, max_chars=66, max_lines=2)

    meta_parts = [
        f"{user['followers']} followers",
        f"{user['repo_count']} repositories",
        f"★ {user['total_stars']} stars",
    ]
    if user.get("location"):
        meta_parts.append(user["location"])
    meta = "  ·  ".join(meta_parts)

    parts = [
        _cartographic_frame(width, height, theme, clip_id=f"about-clip-{mode}"),
        _compass_rose(834, 42, theme),
        f'<text x="36" y="48" font-family="{MONO}" font-size="11.5" font-weight="700" '
        f'letter-spacing="0.18em" fill="{theme["accent"]}">◆ THE CARTOGRAPHER</text>',
        f'<text x="36" y="96" font-family="{SANS}" font-size="30" font-weight="800" '
        f'letter-spacing="-0.02em" fill="{theme["ink"]}">{escape(user["name"])}</text>',
    ]

    for i, line in enumerate(bio_lines):
        parts.append(
            f'<text x="36" y="{131 + i * 24}" font-family="{SANS}" font-size="16" '
            f'fill="{theme["ink_soft"]}">{escape(line)}</text>'
        )

    parts.append(
        f'<text x="36" y="191" font-family="{MONO}" font-size="12.5" '
        f'fill="{theme["muted"]}">{escape(meta)}</text>'
    )

    # Right avatar medallion, well clear of top-right compass.
    av_cx, av_cy, av_r = 752, 126, 54
    avatar_uri = data.get("avatar_data_uri", "")
    av_clip = f"about-av-{mode}"
    parts.append(
        f'<circle cx="{av_cx}" cy="{av_cy}" r="{av_r + 6}" fill="{theme["bg"]}" '
        f'stroke="{theme["accent"]}" stroke-width="3.5"/>'
    )
    if avatar_uri:
        parts.append(
            f'<defs><clipPath id="{av_clip}"><circle cx="{av_cx}" cy="{av_cy}" r="{av_r}"/></clipPath></defs>'
            f'<image href="{avatar_uri}" x="{av_cx - av_r}" y="{av_cy - av_r}" '
            f'width="{av_r * 2}" height="{av_r * 2}" clip-path="url(#{av_clip})" preserveAspectRatio="xMidYMid slice"/>'
        )

    aria = f"About {user['name']}: {full_bio}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(aria)}">\n'
        + "\n".join(parts)
        + "\n</svg>\n"
    )


def render_project_card(repo: dict, index: int, mode: str) -> str:
    theme = THEMES[mode]
    width, height = 430, 218
    lang = repo.get("language") or "Project"
    color = _lang_color(lang, repo.get("language_color"))
    clip_id = f"card-clip-{repo['name']}-{mode}"
    glow_id = f"card-glow-{repo['name']}-{mode}"

    desc_lines = _wrap_text(repo.get("description") or "No description provided.", max_chars=54, max_lines=3)

    # Pick up to 3 informative, concise topics for chips.
    raw_topics = [t for t in repo.get("topics", []) if t not in GENERIC_TOPICS]
    chips = sorted(raw_topics, key=lambda t: (len(t) > 16, raw_topics.index(t)))[:3]

    pushed = repo.get("pushed_at", "")
    active_label = ""
    if len(pushed) >= 10:
        pushed_date = dt.date.fromisoformat(pushed[:10])
        active_label = pushed_date.strftime("%b %Y")

    parts = [
        f"<defs>"
        f'<radialGradient id="{glow_id}" cx="92%" cy="10%" r="58%">'
        f'<stop offset="0%" stop-color="{color}" stop-opacity="0.22"/>'
        f'<stop offset="100%" stop-color="{color}" stop-opacity="0"/>'
        f"</radialGradient>"
        f"</defs>",
        _cartographic_frame(
            width,
            height,
            theme,
            clip_id=clip_id,
            grid_step=30,
            surface=theme["card_surface"],
            outer_stroke=theme["card_border"],
            inset=6,
        ),
        f'<rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="11" fill="url(#{glow_id})"/>',
        # Top eyebrow + plate number.
        f'<circle cx="29" cy="30" r="4.5" fill="{color}"/>',
        f'<text x="41" y="34" font-family="{MONO}" font-size="11" font-weight="700" '
        f'letter-spacing="0.14em" fill="{theme["muted"]}">{escape(lang.upper())}</text>',
        f'<text x="{width - 24}" y="34" text-anchor="end" font-family="{MONO}" font-size="10.5" '
        f'letter-spacing="0.12em" fill="{theme["muted"]}" opacity="0.75">NO. {index + 1:02d}</text>',
        # Repo title.
        f'<text x="24" y="68" font-family="{SANS}" font-size="24" font-weight="800" '
        f'letter-spacing="-0.02em" fill="{theme["ink"]}">{escape(repo["name"])}</text>',
    ]

    # Description lines.
    for i, line in enumerate(desc_lines):
        parts.append(
            f'<text x="24" y="{94 + i * 19}" font-family="{SANS}" font-size="13.2" '
            f'fill="{theme["ink_soft"]}">{escape(line)}</text>'
        )

    # Topic pills.
    cx_chip = 24.0
    chip_y = 148
    for topic in chips:
        t_text = _shorten(topic, 18)
        tw = len(t_text) * 6.5 + 16
        if cx_chip + tw > width - 24:
            break
        parts.append(
            f'<rect x="{cx_chip:.1f}" y="{chip_y}" width="{tw:.1f}" height="21" rx="5" '
            f'fill="{theme["chip_bg"]}" stroke="{theme["chip_stroke"]}" stroke-width="0.9"/>'
            f'<text x="{cx_chip + tw / 2:.1f}" y="{chip_y + 14}" text-anchor="middle" '
            f'font-family="{MONO}" font-size="10.2" fill="{theme["chip_text"]}">{escape(t_text)}</text>'
        )
        cx_chip += tw + 7.0

    # Bottom metadata footer.
    parts.append(
        f'<line x1="24" y1="181" x2="{width - 24}" y2="181" stroke="{theme["border"]}" stroke-opacity="0.16"/>'
    )
    footer_left = f"updated {active_label}" if active_label else repo["name"]
    parts.append(
        f'<text x="24" y="200" font-family="{MONO}" font-size="11" fill="{theme["muted"]}">{escape(footer_left)}</text>'
    )

    stats_bits = []
    if repo.get("stars", 0) > 0:
        stats_bits.append(f"★ {repo['stars']}")
    if repo.get("forks", 0) > 0:
        fork_word = "fork" if repo["forks"] == 1 else "forks"
        stats_bits.append(f"{repo['forks']} {fork_word}")
    stats_bits.append("↗")
    footer_right = "  ·  ".join(stats_bits[:-1]) + ("  " if len(stats_bits) > 1 else "") + stats_bits[-1]
    parts.append(
        f'<text x="{width - 24}" y="200" text-anchor="end" font-family="{MONO}" font-size="11.5" '
        f'font-weight="600" fill="{theme["ink_soft"]}">{escape(footer_right)}</text>'
    )

    aria = f"{repo['name']}: {repo.get('description') or ''}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(aria)}">\n'
        + "\n".join(parts)
        + "\n</svg>\n"
    )


def _compute_streaks(weeks: list[dict]) -> tuple[int, int]:
    """Return (current_streak_days, longest_streak_days) across the calendar."""
    days = [day for week in weeks for day in week["contributionDays"]]
    if not days:
        return 0, 0

    longest = 0
    run = 0
    for day in days:
        if day["contributionCount"] > 0:
            run += 1
            longest = max(longest, run)
        else:
            run = 0

    # Active streak: if today has 0 contributions so far, count ending yesterday.
    idx = len(days) - 1
    if days[idx]["contributionCount"] == 0 and idx > 0:
        idx -= 1
    current = 0
    while idx >= 0 and days[idx]["contributionCount"] > 0:
        current += 1
        idx -= 1
    return current, longest


def render_log_card(data: dict, mode: str) -> str:
    theme = THEMES[mode]
    width, height = 880, 224
    calendar = data["calendar"]
    weeks = calendar["weeks"]
    recent_weeks = weeks[-26:]
    current_streak, longest_streak = _compute_streaks(weeks)
    total = calendar["totalContributions"]

    parts = [
        _cartographic_frame(width, height, theme, clip_id=f"log-clip-{mode}"),
        _compass_rose(834, 42, theme),
        f'<text x="36" y="46" font-family="{MONO}" font-size="11.5" font-weight="700" '
        f'letter-spacing="0.18em" fill="{theme["accent"]}">◆ EXPEDITION LOG · 26 WEEKS</text>',
    ]

    # 26-week contribution heatmap.
    cell = 13
    gap = 4
    step = cell + gap
    grid_x = 36
    grid_y = 78

    # Month labels above the first week each new month begins.
    last_month = None
    last_label_x = -999
    for w_idx, week in enumerate(recent_weeks):
        first_day = week["contributionDays"][0]["date"]
        month_key = first_day[:7]
        x = grid_x + w_idx * step
        if month_key != last_month and x - last_label_x >= 44:
            month_name = dt.date.fromisoformat(first_day).strftime("%b")
            parts.append(
                f'<text x="{x}" y="{grid_y - 9}" font-family="{MONO}" font-size="10" '
                f'fill="{theme["muted"]}">{month_name}</text>'
            )
            last_label_x = x
            last_month = month_key

        for d_idx, day in enumerate(week["contributionDays"]):
            level = HEAT_LEVELS.get(day.get("contributionLevel", "NONE"), 0)
            y = grid_y + d_idx * step
            parts.append(
                f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="3" '
                f'fill="{theme["heat"][level]}"/>'
            )

    # Vertical dashed divider between heatmap and stats.
    div_x = 508
    parts.append(
        f'<line x1="{div_x}" y1="42" x2="{div_x}" y2="196" stroke="{theme["border"]}" '
        f'stroke-opacity="0.22" stroke-dasharray="3 4"/>'
    )

    # Right-hand expedition stats.
    stat_x = 540
    stats = [
        ("DAYS TRAVELLING", f"{current_streak} day" + ("" if current_streak == 1 else "s")),
        ("LONGEST JOURNEY", f"{longest_streak} day" + ("" if longest_streak == 1 else "s")),
        ("STEPS THIS YEAR", f"{total:,}"),
    ]
    for i, (label, value) in enumerate(stats):
        y_label = 66 + i * 54
        parts.append(
            f'<text x="{stat_x}" y="{y_label}" font-family="{MONO}" font-size="11" '
            f'letter-spacing="0.14em" fill="{theme["muted"]}">{label}</text>'
        )
        parts.append(
            f'<text x="{stat_x}" y="{y_label + 25}" font-family="{SANS}" font-size="24" '
            f'font-weight="800" letter-spacing="-0.02em" fill="{theme["ink"]}">{value}</text>'
        )

    aria = (
        f"Last 26 weeks of GitHub contributions: {current_streak} day current streak, "
        f"{longest_streak} day longest streak, {total:,} contributions this year"
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(aria)}">\n'
        + "\n".join(parts)
        + "\n</svg>\n"
    )
