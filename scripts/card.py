"""Draw the animated terminal card shown at the top of the profile README.

The card is a self-contained SVG: GitHub serves README images without external
fonts or scripts, so the styling and animation are inline CSS. Every element is
visible without animation; the entrance effects only fill backwards from their
start, so a viewer that doesn't animate still shows the whole card. Animations
play once on load, except the cursor, and are switched off for reduced motion.
"""

from html import escape

WIDTH = 860
PAD = 26
LINE = 23
FONT = "ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, 'Liberation Mono', monospace"

# Colours sampled from the profile picture: its background is Catppuccin Mocha's
# base (#1e1e2e) and its hair is a slate indigo, so the highlights come from the
# same palette.
PALETTE = {
    "base": "#1e1e2e",
    "frame": "#383e60",
    "track": "#2a2c44",
    "hair": "#474d6e",
    "text": "#cdd6f4",
    "skin": "#d3d5dc",
    "muted": "#7f849c",
    "lavender": "#b4befe",
    "periwinkle": "#9aa3d6",
    "blue": "#89b4fa",
    "mauve": "#cba6f7",
    "pink": "#f5c2e7",
    "rosewater": "#f5e0dc",
}

# Language bars take successive palette colours rather than GitHub's own, which
# would clash with the card.
LANGUAGE_RAMP = ["lavender", "blue", "mauve", "pink", "periwinkle", "rosewater"]

STYLE = """
.bg { fill: BASE; stroke: FRAME; }
.bar-bg { fill: TRACK; }
text { font-family: FONT; font-size: 13.5px; fill: TEXT; }
.title { font-size: 12px; fill: MUTED; }
.name { font-size: 38px; font-weight: 800; letter-spacing: 2px; fill: url(#grad); }
.prompt { fill: PINK; font-weight: 700; }
.strong { fill: SKIN; font-weight: 700; }
.muted { fill: MUTED; }
.accent { fill: LAVENDER; }
.label { fill: MUTED; }
.n1 { fill: PINK; font-weight: 700; }
.n2 { fill: LAVENDER; font-weight: 700; }
.n3 { fill: BLUE; font-weight: 700; }
.n4 { fill: MAUVE; font-weight: 700; }
.reveal { animation: reveal 0.5s ease-out backwards; }
.grow-x { transform-box: fill-box; transform-origin: left;
          animation: grow-x 0.9s cubic-bezier(.2,.8,.2,1) backwards; }
.grow-y { transform-box: fill-box; transform-origin: bottom;
          animation: grow-y 0.7s cubic-bezier(.2,.8,.2,1) backwards; }
.cursor { animation: blink 1.1s steps(1) infinite; fill: PINK; }
@keyframes reveal { from { opacity: 0; transform: translateY(4px); } }
@keyframes grow-x { from { transform: scaleX(0); } }
@keyframes grow-y { from { transform: scaleY(0); } }
@keyframes blink { 50% { opacity: 0; } }
@media (prefers-reduced-motion: reduce) {
  .reveal, .grow-x, .grow-y { animation: none; }
  .cursor { animation: none; }
}
"""
for _name, _color in PALETTE.items():
    STYLE = STYLE.replace(_name.upper(), _color)
STYLE = STYLE.replace("FONT", FONT)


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
    for i, color in enumerate(("#f38ba8", "#f9e2af", "#a6e3a1")):
        add(f'<circle cx="{PAD + i * 18}" cy="20" r="5.5" fill="{color}"/>')
    add(f'<text x="{WIDTH / 2}" y="24" text-anchor="middle" class="title">{escape(bio["user"])}@github: ~</text>')
    add(f'<line x1="1" y1="40" x2="{WIDTH - 1}" y2="40" stroke="{PALETTE["frame"]}"/>')

    card.y = 92
    card.text(PAD, [("name", bio["user"])])
    card.y += 34
    card.text(PAD, [("prompt", "❯ "), ("strong", bio["name"]), ("muted", f"  ·  {bio['role']}")])
    card.y += LINE
    card.text(PAD, [("prompt", "❯ "), ("accent", bio["focus"])])

    # Numbers.
    card.y += LINE + 14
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
    card.y += LINE + 16
    card.text(PAD, [("label", "activity")])
    weekly = stats["weekly"]
    peak = max(weekly, default=0) or 1
    column, gap, height = 16, 5, 26
    left = PAD + 130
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
    card.y += LINE + 10
    languages = stats["languages"]
    total = sum(count for _, count in languages) or 1
    bar_width = 460
    for index, (name, count) in enumerate(languages):
        color = PALETTE[LANGUAGE_RAMP[index % len(LANGUAGE_RAMP)]]
        card.text(PAD, [("label", name)])
        x = PAD + 130
        add(f'<rect x="{x}" y="{card.y - 10}" width="{bar_width}" height="10" rx="5" class="bar-bg"/>')
        add(
            f'<rect x="{x}" y="{card.y - 10}" width="{round(count / total * bar_width)}" height="10" rx="5" '
            f'fill="{color}" class="grow-x" style="{card.next_delay(0.1)}"/>'
        )
        card.text(x + bar_width + 14, [("muted", f"{count} repo" + ("" if count == 1 else "s"))])
        card.y += LINE

    # A prompt waiting for input.
    card.y += 4
    card.text(PAD, [("prompt", "❯ ")])
    add(f'<rect x="{PAD + 18}" y="{card.y - 13}" width="8" height="16" class="cursor"/>')

    height = card.y + 24
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" viewBox="0 0 {WIDTH} {height}" role="img" aria-label="{escape(bio['name'])} · {escape(bio['role'])}">
<defs>
<linearGradient id="grad" x1="0" x2="1" y1="0" y2="0">
<stop offset="0" stop-color="{PALETTE['periwinkle']}"/><stop offset="0.5" stop-color="{PALETTE['lavender']}"/><stop offset="1" stop-color="{PALETTE['pink']}"/>
</linearGradient>
<linearGradient id="spark" x1="0" x2="0" y1="1" y2="0">
<stop offset="0" stop-color="{PALETTE['hair']}"/><stop offset="1" stop-color="{PALETTE['lavender']}"/>
</linearGradient>
</defs>
<style>{STYLE}</style>
<rect x="0.5" y="0.5" width="{WIDTH - 1}" height="{height - 1}" rx="12" class="bg"/>
{chr(10).join(card.parts)}
</svg>
"""
