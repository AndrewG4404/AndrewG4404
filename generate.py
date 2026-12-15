#!/usr/bin/env python3
"""Render the animated SVGs used by README.md.

    assets/header.svg  falling ASCII, the name in ANSI-shadow blocks, a z-buffered ASCII torus
    assets/life.svg    Conway's Game of Life, seeded from the last year of GitHub contributions

Standard library only. Needs GITHUB_TOKEN (any token that can read public profile data).
A GitHub Action runs this every day, so life.svg changes as the contribution graph does.
SVG animation is SMIL: it's the only kind of motion GitHub lets a README show.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import pathlib
import random
import urllib.request

USER = os.environ.get("GH_USER", "AndrewG4404")
OUT = pathlib.Path(__file__).resolve().parent / "assets"
GREEN = "#a8f0c0"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"
TODAY = dt.date.today().isoformat()


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def flip(k: int, n: int, period: float) -> str:
    """SMIL that shows frame k of an n-frame loop for 1/n of the period."""
    return (f'<animate attributeName="opacity" values="1;0" keyTimes="0;{1 / n:.5f}" calcMode="discrete" '
            f'dur="{period}s" begin="{k * period / n:.3f}s" repeatCount="indefinite"/>')


# --------------------------------------------------------------------------- data

LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}


def fetch_calendar() -> list[list[int]]:
    """Contribution levels as columns (weeks) of 7 days, 0-4."""
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SystemExit("GITHUB_TOKEN is not set")
    query = """query($login: String!) { user(login: $login) { contributionsCollection { contributionCalendar {
        weeks { contributionDays { weekday contributionLevel } } } } } }"""
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "profile-readme-renderer"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if body.get("errors"):
        raise SystemExit(f"GitHub API error: {body['errors']}")
    weeks = body["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    cal = []
    for w in weeks:
        col = [0] * 7
        for d in w["contributionDays"]:
            col[d["weekday"]] = LEVELS.get(d["contributionLevel"], 0)
        cal.append(col)
    return cal


# --------------------------------------------------------------------------- header.svg

NAME_ART = [
    " █████╗ ███╗   ██╗██████╗ ██████╗ ███████╗██╗    ██╗",
    "██╔══██╗████╗  ██║██╔══██╗██╔══██╗██╔════╝██║    ██║",
    "███████║██╔██╗ ██║██║  ██║██████╔╝█████╗  ██║ █╗ ██║",
    "██╔══██║██║╚██╗██║██║  ██║██╔══██╗██╔══╝  ██║███╗██║",
    "██║  ██║██║ ╚████║██████╔╝██║  ██║███████╗╚███╔███╔╝",
    "╚═╝  ╚═╝╚═╝  ╚═══╝╚═════╝ ╚═╝  ╚═╝╚══════╝ ╚══╝╚══╝ ",
]


def name_paths(x0: float, y0: float, cw: float, ch: float) -> tuple[str, str]:
    """Draw the ANSI-shadow art as shapes, so it doesn't depend on the viewer's fonts."""
    blocks, lines = [], []
    for r, row in enumerate(NAME_ART):
        for c, g in enumerate(row):
            x, y = x0 + c * cw, y0 + r * ch
            mx, my, rx, by = x + cw / 2, y + ch / 2, x + cw, y + ch
            if g == "█":
                blocks.append(f"M{x:.1f} {y:.1f}h{cw}v{ch}h-{cw}z")
            seg = {
                "═": f"M{x:.1f} {my:.1f}H{rx:.1f}", "║": f"M{mx:.1f} {y:.1f}V{by:.1f}",
                "╗": f"M{x:.1f} {my:.1f}H{mx:.1f}V{by:.1f}", "╔": f"M{rx:.1f} {my:.1f}H{mx:.1f}V{by:.1f}",
                "╝": f"M{x:.1f} {my:.1f}H{mx:.1f}V{y:.1f}", "╚": f"M{rx:.1f} {my:.1f}H{mx:.1f}V{y:.1f}",
            }.get(g)
            if seg:
                lines.append(seg)
    return "".join(blocks), "".join(lines)


def torus_frames(n: int, w: int = 44, h: int = 28, kx: float = 26, ky: float = 18) -> list[list[str]]:
    """donut.c, more or less: rotate a torus, project, z-buffer, shade by surface normal."""
    ramp = ".,-~:;=!*#$@"
    frames = []
    for k in range(n):
        a, b = 4 * math.pi * k / n, 2 * math.pi * k / n  # both end on whole turns, so the loop is seamless
        sa, ca, sb, cb = math.sin(a), math.cos(a), math.sin(b), math.cos(b)
        z = [0.0] * (w * h)
        out = [" "] * (w * h)
        for jt in range(90):
            th = jt * 0.07
            ct, st = math.cos(th), math.sin(th)
            for ip in range(315):
                ph = ip * 0.02
                sp, cp = math.sin(ph), math.cos(ph)
                hh = ct + 2
                d = 1 / (sp * hh * sa + st * ca + 5)
                t = sp * hh * ca - st * sa
                x = int(w / 2 + kx * d * (cp * hh * cb - t * sb))
                y = int(h / 2 + ky * d * (cp * hh * sb + t * cb))
                lum = int(8 * ((st * sa - sp * ct * ca) * cb - sp * ct * sa - st * ca - cp * ct * sb))
                o = x + w * y
                if 0 <= y < h and 0 <= x < w and d > z[o]:
                    z[o] = d
                    out[o] = ramp[max(lum, 0)]
        frames.append(["".join(out[r * w:(r + 1) * w]) for r in range(h)])
    return frames


def header_svg(rng: random.Random) -> str:
    W, H = 860, 260
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="{MONO}">',
         '<title>Andrew Gonzalez (@AndrewG4404)</title>',
         '<defs>',
         '<linearGradient id="shine" gradientUnits="userSpaceOnUse" x1="-320" y1="0" x2="0" y2="0">'
         f'<stop offset="0" stop-color="#d8d8d8"/><stop offset=".5" stop-color="{GREEN}"/><stop offset="1" stop-color="#d8d8d8"/>'
         '<animateTransform attributeName="gradientTransform" type="translate" from="0 0" to="900 0" dur="4s" repeatCount="indefinite"/>'
         '</linearGradient>',
         '<linearGradient id="lit" x1="0" y1="0" x2="1" y2="1">'
         '<stop offset="0" stop-color="#c8f7d6"/><stop offset=".45" stop-color="#d0d0d0"/><stop offset="1" stop-color="#4a4a4a"/></linearGradient>',
         '<radialGradient id="vig" cx=".33" cy=".5" r=".6">'
         '<stop offset="0" stop-opacity=".93"/><stop offset=".6" stop-opacity=".6"/><stop offset="1" stop-opacity=".15"/></radialGradient>',
         f'<clipPath id="clip"><rect width="{W}" height="{H}" rx="10"/></clipPath>',
         '</defs>',
         '<g clip-path="url(#clip)">',
         f'<rect width="{W}" height="{H}" fill="#000"/>']

    # falling ASCII
    glyphs = "01{}[]<>/\\|#*+=-_:;$%&~^"
    p.append('<g font-size="13">')
    for c in range(48):
        x = 8 + c * 18
        ln = rng.randint(6, 15)
        spans = []
        for i in range(ln):
            head = i == ln - 1
            fill = GREEN if head and rng.random() < 0.6 else "#9a9a9a"
            op = 1 if head else round(0.08 + 0.5 * i / ln, 2)
            spans.append(f'<tspan x="{x}" dy="16" fill="{fill}" fill-opacity="{op}">{esc(rng.choice(glyphs))}</tspan>')
        dur = rng.uniform(4, 10)
        p.append(f'<g><text x="{x}" y="0">{"".join(spans)}</text>'
                 f'<animateTransform attributeName="transform" type="translate" from="0 {-ln * 16}" to="0 280" '
                 f'dur="{dur:.2f}s" begin="{-rng.uniform(0, dur):.2f}s" repeatCount="indefinite"/></g>')
    p.append('</g>')
    p.append(f'<rect width="{W}" height="{H}" fill="url(#vig)"/>')

    # name
    blocks, lines = name_paths(40, 50, 9.4, 19)
    p.append(f'<path d="{lines}" fill="none" stroke="#5a5a5a" stroke-width="1.6"/>')
    p.append(f'<path d="{blocks}" fill="url(#shine)" shape-rendering="crispEdges"/>')
    p.append(f'<text x="40" y="206" fill="#777" font-size="14">@{USER}</text>')
    p.append(f'<rect x="{40 + 8.45 * (len(USER) + 1) + 4:.0f}" y="194" width="8" height="15" fill="{GREEN}">'
             '<animate attributeName="opacity" values="1;0" dur="1s" calcMode="discrete" repeatCount="indefinite"/></rect>')

    # torus
    n, period, lh = 90, 9, 8.6
    p.append('<g font-size="10" fill="url(#lit)" transform="translate(588 4)">')
    for k, rows in enumerate(torus_frames(n)):
        spans = "".join(f'<tspan x="0" dy="{lh}">{r}</tspan>' for r in rows)
        p.append(f'<text opacity="0">{spans}{flip(k, n, period)}</text>')
    p.append('</g></g></svg>')
    return "\n".join(p)


# --------------------------------------------------------------------------- life.svg

def seed_life(cal: list[list[int]], gw: int, gh: int, block: int, rng: random.Random) -> list[list[int]]:
    """Each contribution day becomes a block x block patch; busier days plant denser patches."""
    density = [0, 0.4, 0.55, 0.7, 0.85]
    g = [[0] * gw for _ in range(gh)]
    ox = (gw - len(cal) * block) // 2
    oy = (gh - 7 * block) // 2
    for x, col in enumerate(cal):
        for y, lv in enumerate(col):
            for dy in range(block):
                for dx in range(block):
                    if lv and rng.random() < density[lv]:
                        g[oy + y * block + dy][ox + x * block + dx] = 1
    return g


def step(g: list[list[int]]) -> list[list[int]]:
    gh, gw = len(g), len(g[0])
    nxt = [[0] * gw for _ in range(gh)]
    for y in range(gh):
        up, row, dn = g[(y - 1) % gh], g[y], g[(y + 1) % gh]
        for x in range(gw):
            l, r = (x - 1) % gw, (x + 1) % gw
            n = up[l] + up[x] + up[r] + row[l] + row[r] + dn[l] + dn[x] + dn[r]
            nxt[y][x] = 1 if n == 3 or (n == 2 and row[x]) else 0
    return nxt


def runs_path(cells: list[tuple[int, int]], s: int, ox: int, oy: int) -> str:
    """Horizontal runs of cells as one compact path (keeps the file small)."""
    cells.sort(key=lambda c: (c[1], c[0]))
    out, i = [], 0
    while i < len(cells):
        x, y = cells[i]
        j = i
        while j + 1 < len(cells) and cells[j + 1] == (cells[j][0] + 1, y):
            j += 1
        out.append(f"M{ox + x * s} {oy + y * s}h{(j - i + 1) * s - 1}v{s - 1}h-{(j - i + 1) * s - 1}z")
        i = j + 1
    return "".join(out)


def life_svg(cal: list[list[int]], rng: random.Random) -> str:
    W, H, S, GW, GH, OX, OY = 860, 172, 5, 168, 26, 10, 10
    n, period = 120, 15
    g = seed_life(cal, GW, GH, 3, rng)
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="{MONO}">',
         "<title>Conway's Game of Life, seeded from my contribution graph</title>",
         f'<rect width="{W}" height="{H}" rx="10" fill="#000"/>']
    prev = None
    for k in range(n):
        alive, born = [], []
        for y in range(GH):
            for x in range(GW):
                if g[y][x]:
                    (born if prev is not None and not prev[y][x] else alive).append((x, y))
        pop = len(alive) + len(born)
        p.append(f'<g opacity="0"><path d="{runs_path(alive, S, OX, OY)}" fill="#d6d6d6"/>'
                 f'<path d="{runs_path(born, S, OX, OY)}" fill="{GREEN}"/>'
                 f'<text x="850" y="162" fill="#666" font-size="11" text-anchor="end">gen {k:03d}  pop {pop:04d}</text>'
                 f'{flip(k, n, period)}</g>')
        prev, g = g, step(g)
    p.append('<text x="10" y="162" fill="#555" font-size="11">'
             f"conway's game of life, seeded from my contribution graph · {TODAY}</text>")
    p.append("</svg>")
    return "\n".join(p)


# --------------------------------------------------------------------------- main

def main() -> None:
    OUT.mkdir(exist_ok=True)
    rng = random.Random(TODAY)  # same output for the same day, new layout tomorrow
    cal = fetch_calendar()
    (OUT / "header.svg").write_text(header_svg(rng), encoding="utf-8")
    (OUT / "life.svg").write_text(life_svg(cal, rng), encoding="utf-8")
    for f in ("header.svg", "life.svg"):
        print(f"{f}: {(OUT / f).stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
