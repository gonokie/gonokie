"""Draw the animated terminal card shown at the top of the profile README.

The card is a self-contained SVG: GitHub serves README images without external
fonts or scripts, so the styling and animation are inline CSS. Every element is
visible without animation; the entrance effects only fill backwards from their
start, so a viewer that doesn't animate still shows the whole card. Animations
play once on load, except the cursor, and are switched off for reduced motion.
"""

from html import escape

WIDTH = 860
PAD = 28
LINE = 26
FONT = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, 'Liberation Mono', monospace"

# GitHub's linguist colours, so the bars match the language dots elsewhere on GitHub.
LANGUAGE_COLORS = {
    "rust": "#dea584",
    "python": "#3572a5",
    "typescript": "#3178c6",
    "javascript": "#f1e05a",
    "go": "#00add8",
    "c++": "#f34b7d",
    "c": "#555555",
    "shell": "#89e051",
}

STYLE = """
.bg { fill: #0d1117; stroke: #30363d; }
.bar-bg { fill: #161b22; }
text { font-family: FONT; font-size: 15px; fill: #c9d1d9; }
.title { font-size: 13px; fill: #8b949e; }
.name { font-size: 44px; font-weight: 800; letter-spacing: 2px; fill: url(#grad); }
.prompt { fill: #3fb950; font-weight: 700; }
.strong { fill: #f0f6fc; font-weight: 700; }
.muted { fill: #8b949e; }
.accent { fill: #79c0ff; }
.label { fill: #8b949e; }
.n1 { fill: #f2cc60; font-weight: 700; }
.n2 { fill: #3fb950; font-weight: 700; }
.n3 { fill: #d2a8ff; font-weight: 700; }
.n4 { fill: #ff7b72; font-weight: 700; }
.reveal { animation: reveal 0.5s ease-out backwards; }
.grow-x { transform-box: fill-box; transform-origin: left;
          animation: grow-x 0.9s cubic-bezier(.2,.8,.2,1) backwards; }
.grow-y { transform-box: fill-box; transform-origin: bottom;
          animation: grow-y 0.7s cubic-bezier(.2,.8,.2,1) backwards; }
.cursor { animation: blink 1.1s steps(1) infinite; fill: #3fb950; }
@keyframes reveal { from { opacity: 0; transform: translateY(4px); } }
@keyframes grow-x { from { transform: scaleX(0); } }
@keyframes grow-y { from { transform: scaleY(0); } }
@keyframes blink { 50% { opacity: 0; } }
@media (prefers-reduced-motion: reduce) {
  .reveal, .grow-x, .grow-y { animation: none; }
  .cursor { animation: none; }
}
""".replace("FONT", FONT)


class Card:
    """Collects SVG elements top to bottom, staggering their entrance."""

    def __init__(self):
        self.parts = []
        self.y = 0
        self.delay = 0.2

    def next_delay(self, step=0.12):
        delay = self.delay
        self.delay += step
        return f"animation-delay:{delay:.2f}s"

    def text(self, x, spans, size_class=""):
        """Add one line of text made of (css class, text) spans."""
        tspans = "".join(
            f'<tspan class="{cls}">{escape(content)}</tspan>' for cls, content in spans
        )
        self.parts.append(
            f'<text x="{x}" y="{self.y}" class="reveal {size_class}" '
            f'style="{self.next_delay()}" xml:space="preserve">{tspans}</text>'
        )


def render_card(stats, bio):
    card = Card()
    add = card.parts.append

    # Window chrome: traffic lights and a title.
    for i, color in enumerate(("#ff5f56", "#ffbd2e", "#27c93f")):
        add(f'<circle cx="{PAD + i * 20}" cy="22" r="6" fill="{color}"/>')
    add(f'<text x="{WIDTH / 2}" y="27" text-anchor="middle" class="title">{escape(bio["user"])}@github: ~</text>')
    add(f'<line x1="1" y1="44" x2="{WIDTH - 1}" y2="44" stroke="#30363d"/>')

    card.y = 104
    card.text(PAD, [("name", bio["user"])])
    card.y += 40
    card.text(PAD, [("prompt", "❯ "), ("strong", bio["name"]), ("muted", f"  ·  {bio['role']}")])
    card.y += LINE
    card.text(PAD, [("prompt", "❯ "), ("accent", bio["focus"])])

    # Numbers.
    card.y += LINE + 18
    card.text(
        PAD,
        [
            ("label", "prs this month  "),
            ("n1", str(stats["opened"])), ("muted", " opened   "),
            ("n2", str(stats["merged"])), ("muted", " merged   "),
            ("n3", str(stats["repos"])), ("muted", " repos in 90 days"),
        ],
    )
    card.y += LINE
    card.text(PAD, [("label", "uptime          "), ("n4", stats["uptime"]), ("muted", " on github")])

    # Weekly activity as growing columns, which stand taller than a line of text.
    card.y += LINE + 20
    card.text(PAD, [("label", "activity")])
    weekly = stats["weekly"]
    peak = max(weekly, default=0) or 1
    column, gap, height = 18, 6, 30
    left = PAD + 144
    for i, count in enumerate(weekly):
        h = max(2, round(count / peak * height))
        x = left + i * (column + gap)
        add(f'<rect x="{x}" y="{card.y - height + 4}" width="{column}" height="{height}" rx="3" class="bar-bg"/>')
        add(
            f'<rect x="{x}" y="{card.y + 4 - h}" width="{column}" height="{h}" rx="3" fill="url(#spark)" '
            f'class="grow-y" style="animation-delay:{card.delay + i * 0.05:.2f}s"/>'
        )
    card.delay += 0.3
    total_x = left + len(weekly) * (column + gap) + 10
    card.text(total_x, [("n2", str(sum(weekly))), ("muted", f" contributions · {len(weekly)} weeks")])

    # Languages as coloured bars.
    card.y += LINE + 12
    languages = stats["languages"]
    total = sum(count for _, count in languages) or 1
    bar_width = 420
    for name, count in languages:
        color = LANGUAGE_COLORS.get(name, "#8b949e")
        card.text(PAD, [("label", name)])
        x = PAD + 144
        add(f'<rect x="{x}" y="{card.y - 11}" width="{bar_width}" height="12" rx="6" class="bar-bg"/>')
        add(
            f'<rect x="{x}" y="{card.y - 11}" width="{round(count / total * bar_width)}" height="12" rx="6" '
            f'fill="{color}" class="grow-x" style="{card.next_delay(0.1)}"/>'
        )
        card.text(x + bar_width + 14, [("muted", f"{count} repo" + ("" if count == 1 else "s"))])
        card.y += LINE

    # A prompt waiting for input.
    card.y += 6
    card.text(PAD, [("prompt", "❯ ")])
    add(f'<rect x="{PAD + 20}" y="{card.y - 14}" width="9" height="18" class="cursor"/>')

    height = card.y + 28
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" viewBox="0 0 {WIDTH} {height}" role="img" aria-label="{escape(bio['name'])} · {escape(bio['role'])}">
<defs>
<linearGradient id="grad" x1="0" x2="1" y1="0" y2="0">
<stop offset="0" stop-color="#79c0ff"/><stop offset="0.5" stop-color="#d2a8ff"/><stop offset="1" stop-color="#ff7b72"/>
</linearGradient>
<linearGradient id="spark" x1="0" x2="0" y1="1" y2="0">
<stop offset="0" stop-color="#238636"/><stop offset="1" stop-color="#56d364"/>
</linearGradient>
</defs>
<style>{STYLE}</style>
<rect x="0.5" y="0.5" width="{WIDTH - 1}" height="{height - 1}" rx="12" class="bg"/>
{chr(10).join(card.parts)}
</svg>
"""
