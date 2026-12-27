"""Draw the README banner from the public GDP revisions table.

Each dot is one quarter. It starts at the growth rate first published and moves to today's value.
Run from the repository root: python docs/images/revisions_banner.py
"""

import json
import re
from pathlib import Path
from urllib.request import urlopen

URL = "https://aansensei.dev/macro-event-lab/data/revisions.json"
HERE = Path(__file__).parent
LOW, HIGH = -9.0, 8.0
THEMES = {
    "light": {"bg": "#ffffff", "edge": "#dbe7ef", "text": "#062033", "muted": "#3f5b6e", "accent": "#0369a1", "ghost": "#6f8799"},
    "dark": {"bg": "#0b0f14", "edge": "#1e293b", "text": "#f8fafc", "muted": "#a6b4c6", "accent": "#00d2ee", "ghost": "#8494a8"},
}
STYLE = """
text{font-family:Inter,system-ui,-apple-system,"Segoe UI",sans-serif;fill:%(text)s}.m{fill:%(muted)s}
.d{animation:d 13s cubic-bezier(.45,0,.2,1) infinite backwards;animation-delay:var(--t)}
.w{stroke-dasharray:1;animation:w 13s cubic-bezier(.45,0,.2,1) infinite backwards;animation-delay:var(--t)}
.a{animation:a 13s linear infinite}.b{animation:b 13s linear infinite}
@keyframes d{0%%,14%%{transform:translateY(var(--y))}34%%,90%%{transform:none}97%%,100%%{transform:translateY(var(--y))}}
@keyframes w{0%%,14%%{stroke-dashoffset:1}34%%,90%%{stroke-dashoffset:0}97%%,100%%{stroke-dashoffset:1}}
@keyframes a{0%%,16%%{opacity:1}21%%,94%%{opacity:0}99%%,100%%{opacity:1}}
@keyframes b{0%%,24%%{opacity:0}30%%,90%%{opacity:1}94%%,100%%{opacity:0}}
@media(prefers-reduced-motion:reduce){*{animation:none!important}.a{opacity:0}}
"""


def load():
    with urlopen(URL, timeout=30) as reply:
        gdp = next(s for s in json.load(reply)["series"] if s["series"] == "gdp")
    points = [p for p in gdp["points"] if p["settled"]]
    if len(points) != gdp["n"]:
        raise SystemExit("the settled quarters do not match the published count")
    return gdp, points


def plot(points, x0, x1, y0, y1, size, radius, c):
    def y(value):
        return y0 + (HIGH - value) / (HIGH - LOW) * (y1 - y0)

    out = [f'<path d="M{x0} {y(0):.1f}H{x1}" stroke="{c["ghost"]}" stroke-width="1.2" stroke-dasharray="3 5"/>']
    out.append(f'<text class="m" x="{x0 - 12}" y="{y(0) + size * 0.35:.1f}" font-size="{size}" text-anchor="end">0%</text>')
    step = (x1 - x0) / (len(points) - 1)
    for i, p in enumerate(points):
        x = x0 + i * step
        if i % 24 == 0:
            out.append(f'<text class="m" x="{x:.1f}" y="{y1 + size * 1.7:.1f}" font-size="{size}" text-anchor="middle">{p["period"][:4]}</text>')
        if not (LOW <= p["first"] <= HIGH and LOW <= p["latest"] <= HIGH):
            continue
        first, latest = y(p["first"]), y(p["latest"])
        late = f'style="--t:{i * 0.018:.2f}s;--y:{first - latest:.1f}px"'
        if first != latest:
            out.append(f'<path class="w" {late} pathLength="1" d="M{x:.1f} {first:.1f}V{latest:.1f}" stroke="{c["ghost"]}" stroke-width="1.6"/>')
            out.append(f'<circle cx="{x:.1f}" cy="{first:.1f}" r="{radius * 0.62:.1f}" stroke="{c["ghost"]}" stroke-width="1.2" fill="{c["bg"]}"/>')
        out.append(f'<circle class="d" {late} cx="{x:.1f}" cy="{latest:.1f}" r="{radius}" fill="{c["accent"]}"/>')
    return "".join(out)


def text(x, y, size, words, weight=400, extra=""):
    return f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" {extra}>{words}</text>'


def draw(gdp, points, theme, phone):
    c = THEMES[theme]
    logo = (HERE.parents[1] / "web" / "brand" / f"logo-{theme}.svg").read_text("utf-8")
    logo = re.sub(r"^<svg[^>]*>|<metadata>.*?</metadata>|</svg>\s*$", "", logo, flags=re.S)
    average = f'{gdp["mean_abs_revision"]:.1f} points'
    first_words, today = "As first published", f'As of {gdp["latest_vintage"]}'
    if phone:
        w, h = 780, 930
        body = [f'<g transform="translate(28 26) scale(1.45)">{logo}</g>']
        body += [text(40, 190, 46, "Published once,", 700), text(40, 246, 46, "then revised.", 700)]
        body += [text(40, 300, 27, "Who predicted the first version best?", 400, 'class="m"')]
        body += [text(40, 372, 28, first_words, 600, 'class="a"'), text(40, 372, 28, today, 600, f'class="b" style="fill:{c["accent"]}"')]
        body += [plot(points, 92, 742, 404, 770, 26, 5.2, c)]
        body += [text(40, 862, 26, f"US GDP growth, {len(points)} quarters. The average", 400, 'class="m"'), text(40, 896, 26, f"figure moved by {average}.", 400, 'class="m"')]
    else:
        w, h = 1280, 440
        body = [f'<g transform="translate(46 36) scale(1.2)">{logo}</g>']
        body += [text(56, 186, 47, "Published once,", 700), text(56, 242, 47, "then revised.", 700)]
        body += [text(56, 288, 21, "Who predicted the first version best?", 400, 'class="m"')]
        body += [text(56, 362, 17, f"US GDP growth, {len(points)} quarters.", 400, 'class="m"'), text(56, 387, 17, f"The average figure moved by {average}.", 400, 'class="m"')]
        body += [text(560, 58, 19, first_words, 600, 'class="a"'), text(560, 58, 19, today, 600, f'class="b" style="fill:{c["accent"]}"')]
        body += [plot(points, 606, 1226, 78, 376, 16, 4.4, c)]
    title = f"Macro Event Lab. {len(points)} dots show US GDP growth as first published, then each dot moves to its value as of {gdp['latest_vintage']}."
    note = "Two quarters of 2020 fall outside the scale and are not drawn."
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" fill="none" role="img" aria-labelledby="t d">'
        f'<title id="t">{title}</title><desc id="d">{note}</desc><style>{STYLE % c}</style>'
        f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="16" fill="{c["bg"]}" stroke="{c["edge"]}" stroke-width="2"/>{"".join(body)}</svg>\n'
    )


def main():
    gdp, points = load()
    outside = [p["period"] for p in points if not (LOW <= min(p["first"], p["latest"]) and max(p["first"], p["latest"]) <= HIGH)]
    if len(outside) != 2 or any(not p.startswith("2020") for p in outside):
        raise SystemExit(f"the note about quarters outside the scale is wrong: {outside}")
    for theme in THEMES:
        for phone in (False, True):
            name = f"banner-{theme}{'-phone' if phone else ''}.svg"
            (HERE / name).write_text(draw(gdp, points, theme, phone), encoding="utf-8", newline="\n")
            print(name)


if __name__ == "__main__":
    main()
