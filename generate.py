#!/usr/bin/env python3
"""Render assets/profile.svg, the whole profile README as one animated image.

    hero   original north-star emblem + extended wordmark, drawn as vector strokes
    life   Conway's Game of Life seeded from the last year of contributions
    stats  contributions, streaks, public repos, language mix, all live from the API

Standard library only. Needs GITHUB_TOKEN. A GitHub Action runs it daily.

Performance notes (GitHub shows this as an <img>, so the whole image repaints on every tick):
  * no filters/blur: glows are radial gradients
  * no hidden text flipbooks: the Game of Life frames are single paths
  * one-shot intro animations freeze; only a few cheap things keep moving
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
TODAY = dt.date.today()
W, H = 860, 1000

LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# --------------------------------------------------------------------------- data

QUERY = """query($login: String!) { user(login: $login) {
  contributionsCollection { contributionCalendar { totalContributions
    weeks { contributionDays { date weekday contributionCount contributionLevel } } } }
  repositories(ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false, first: 100) {
    totalCount nodes { languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name } } } } }
} }"""


def fetch() -> dict:
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SystemExit("GITHUB_TOKEN is not set")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "profile-readme-renderer"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if body.get("errors"):
        raise SystemExit(f"GitHub API error: {body['errors']}")
    u = body["data"]["user"]
    cal = u["contributionsCollection"]["contributionCalendar"]

    grid, days = [], []
    for w in cal["weeks"]:
        col = [0] * 7
        for d in w["contributionDays"]:
            col[d["weekday"]] = LEVELS.get(d["contributionLevel"], 0)
            days.append(d["contributionCount"])
        grid.append(col)

    longest = run = 0
    for c in days:
        run = run + 1 if c else 0
        longest = max(longest, run)
    current = 0
    tail = days[:-1] if days and days[-1] == 0 else days  # today not over yet
    for c in reversed(tail):
        if not c:
            break
        current += 1

    langs: dict[str, int] = {}
    for repo in u["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]

    return {"grid": grid, "total": cal["totalContributions"], "longest": longest, "current": current,
            "repos": u["repositories"]["totalCount"], "langs": sorted(langs.items(), key=lambda kv: -kv[1])}


# --------------------------------------------------------------------------- pieces

def starfield(rng: random.Random) -> str:
    still = "".join(f'<circle cx="{rng.uniform(0, W):.0f}" cy="{rng.uniform(0, H):.0f}" r="{rng.choice((0.6, 0.8, 1.1))}"/>'
                    for _ in range(140))
    twinkle = []
    for _ in range(18):
        dur = rng.uniform(2.5, 6)
        fill = GREEN if rng.random() < 0.3 else "#fff"
        twinkle.append(f'<circle cx="{rng.uniform(0, W):.0f}" cy="{rng.uniform(0, H):.0f}" r="1.4" fill="{fill}">'
                       f'<animate attributeName="opacity" values=".1;1;.1" dur="{dur:.1f}s" begin="{-rng.uniform(0, dur):.1f}s" '
                       f'repeatCount="indefinite"/></circle>')
    return f'<g fill="#fff" opacity=".35">{still}</g><g>{"".join(twinkle)}</g>'


def sparkle(r: float, waist: float = 0) -> str:
    """Four-point star with concave sides."""
    w = waist
    return (f"M0 {-r}Q{w} {-w} {r} 0Q{w} {w} 0 {r}Q{-w} {w} {-r} 0Q{-w} {-w} 0 {-r}Z")


def emblem(cx: float, cy: float) -> str:
    ticks = []
    for i in range(72):
        a = 2 * math.pi * i / 72
        long_ = i % 6 == 0
        r1, r2 = 124, 136 if long_ else 130
        ticks.append(f"M{r1 * math.cos(a):.1f} {r1 * math.sin(a):.1f}L{r2 * math.cos(a):.1f} {r2 * math.sin(a):.1f}")
    return f"""
<g transform="translate({cx} {cy})">
  <circle r="190" fill="url(#glow)"><animate attributeName="opacity" values=".55;1;.55" dur="5s" repeatCount="indefinite"/></circle>
  <g opacity="0">
    <animate attributeName="opacity" from="0" to="1" dur="1.2s" fill="freeze"/>
    <animateTransform attributeName="transform" type="scale" from=".7" to="1" dur="1.4s" fill="freeze" calcMode="spline" keyTimes="0;1" keySplines=".16 1 .3 1"/>
    <g>
      <path d="{''.join(ticks)}" stroke="#4a4a4a" stroke-width="1.4"/>
      <circle r="124" fill="none" stroke="#2a2a2a"/>
      <circle r="140" fill="none" stroke="{GREEN}" stroke-opacity=".5" stroke-width="1.4" stroke-dasharray="40 840" stroke-linecap="round"/>
      <animateTransform attributeName="transform" type="rotate" from="0" to="360" dur="60s" repeatCount="indefinite"/>
    </g>
    <circle r="100" fill="none" stroke="#fff" stroke-opacity=".28" stroke-dasharray="1.5 7">
      <animateTransform attributeName="transform" type="rotate" from="360" to="0" dur="40s" repeatCount="indefinite"/>
    </circle>
    <path d="{sparkle(58, 6)}" transform="rotate(45)" fill="{GREEN}" fill-opacity=".35"/>
    <path d="{sparkle(92, 7)}" fill="#fff"/>
    <circle r="5" fill="#000"/>
  </g>
</g>"""


# Extended geometric letterforms, stroked. Box is 96 x 64.
LETTERS = {
    "A": "M0 64L48 0L96 64",
    "N": "M0 64V0L96 64V0",
    "D": "M0 0H64A32 32 0 0 1 64 64H0Z",
    "R": "M0 64V0H76A16 16 0 0 1 76 32H0M62 32L96 64",
    "E": "M96 0H0V64H96M0 32H84",
    "W": "M0 0L24 64L48 14L72 64L96 0",
}


def wordmark(word: str, y: float) -> str:
    lw, gap = 96, 26
    x0 = (W - (len(word) * lw + (len(word) - 1) * gap)) / 2
    out = []
    for i, ch in enumerate(word):
        b = 0.5 + i * 0.12
        out.append(f'<path transform="translate({x0 + i * (lw + gap):.0f} {y})" d="{LETTERS[ch]}" pathLength="1" '
                   f'stroke-dasharray="1" stroke-dashoffset="1">'
                   f'<animate attributeName="stroke-dashoffset" from="1" to="0" begin="{b:.2f}s" dur="1s" fill="freeze" '
                   f'calcMode="spline" keyTimes="0;1" keySplines=".65 0 .35 1"/></path>')
    return (f'<g fill="none" stroke="url(#sweep)" stroke-width="12" stroke-linejoin="miter" stroke-miterlimit="3">'
            f'{"".join(out)}</g>')


def fade_in(begin: float, body: str) -> str:
    return f'<g opacity="0"><animate attributeName="opacity" from="0" to="1" begin="{begin}s" dur=".8s" fill="freeze"/>{body}</g>'


def section_rule(y: float, num: str, label: str, note: str) -> str:
    return (f'<line x1="40" x2="820" y1="{y}" y2="{y}" stroke="#222"/>'
            f'<text x="40" y="{y - 10}" font-size="11" fill="#777" letter-spacing="3">{num} <tspan fill="#fff">{label}</tspan></text>'
            f'<text x="820" y="{y - 10}" font-size="11" fill="#555" text-anchor="end">{esc(note)}</text>')


# --------------------------------------------------------------------------- game of life

def seed_life(grid: list[list[int]], gw: int, gh: int, block: int, rng: random.Random) -> list[list[int]]:
    density = [0, 0.4, 0.55, 0.7, 0.85]
    grid = grid[-(gw // block):]  # most recent weeks that fit
    g = [[0] * gw for _ in range(gh)]
    ox, oy = (gw - len(grid) * block) // 2, (gh - 7 * block) // 2
    for x, col in enumerate(grid):
        for y, lv in enumerate(col):
            if lv:
                for dy in range(block):
                    for dx in range(block):
                        if rng.random() < density[lv]:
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


def runs(cells: list[tuple[int, int]], s: int) -> str:
    cells.sort(key=lambda c: (c[1], c[0]))
    out, i = [], 0
    while i < len(cells):
        x, y = cells[i]
        j = i
        while j + 1 < len(cells) and cells[j + 1] == (cells[j][0] + 1, y):
            j += 1
        w = (j - i + 1) * s - 1
        out.append(f"M{x * s} {y * s}h{w}v{s - 1}h-{w}z")
        i = j + 1
    return "".join(out)


def life(grid: list[list[int]], rng: random.Random, x0: float, y0: float) -> str:
    S, GW, GH, N, T = 5, 156, 26, 120, 15
    g = seed_life(grid, GW, GH, 3, rng)
    frames, prev = [], None
    for k in range(N):
        alive, born = [], []
        for y in range(GH):
            for x in range(GW):
                if g[y][x]:
                    (born if prev is not None and not prev[y][x] else alive).append((x, y))
        frames.append(
            f'<g opacity="0"><path d="{runs(alive, S)}" fill="#d6d6d6"/><path d="{runs(born, S)}" fill="{GREEN}"/>'
            f'<text x="{GW * S}" y="{GH * S + 22}" font-size="11" fill="#666" text-anchor="end">'
            f'gen {k:03d}  pop {len(alive) + len(born):04d}</text>'
            f'<animate attributeName="opacity" values="1;0" keyTimes="0;{1 / N:.5f}" calcMode="discrete" '
            f'dur="{T}s" begin="{k * T / N:.3f}s" repeatCount="indefinite"/></g>')
        prev, g = g, step(g)
    frame = f'<rect x="-10" y="-10" width="{GW * S + 20}" height="{GH * S + 20}" rx="8" fill="#050505" stroke="#1d1d1d"/>'
    return f'<g transform="translate({x0} {y0})">{frame}{"".join(frames)}</g>'


# --------------------------------------------------------------------------- stats

def count_up(x: float, y: float, value: int, begin: float, size: int = 44) -> str:
    """Number that ticks up once and then stays (12 discrete frames, then frozen)."""
    steps = 12
    parts = []
    for k in range(1, steps + 1):
        v = round(value * (1 - (1 - k / steps) ** 3))
        t = begin + (k - 1) * 0.07
        timing = (f'<set attributeName="opacity" to="1" begin="{t:.2f}s" fill="freeze"/>' if k == steps
                  else f'<set attributeName="opacity" to="1" begin="{t:.2f}s" dur=".07s"/>')
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="#fff" opacity="0">{v}{timing}</text>')
    return "".join(parts)


def stats(d: dict, y: float) -> str:
    cols = [(d["total"], "contributions", "last 12 months"), (d["longest"], "best streak", "days in a row"),
            (d["current"], "streak now", "days"), (d["repos"], "public repos", "not forks")]
    out = []
    for i, (v, label, sub) in enumerate(cols):
        x = 40 + i * 140
        out.append(count_up(x, y + 44, v, 1.8 + i * 0.15))
        out.append(f'<text x="{x}" y="{y + 68}" font-size="11" fill="#bbb">{label}</text>'
                   f'<text x="{x}" y="{y + 84}" font-size="10" fill="#555">{sub}</text>')

    # language mix
    langs = d["langs"]
    total = sum(s for _, s in langs) or 1
    top = [(n, s) for n, s in langs[:4] if s / total >= 0.01]
    other = total - sum(s for _, s in top)
    segs = top + ([("Other", other)] if other / total >= 0.01 else [])
    shades = ["#ffffff", GREEN, "#8a8a8a", "#4a4a4a", "#262626"]
    bx, bw = 620, 200
    x = bx
    bar, legend = [], []
    for i, (name, size) in enumerate(segs):
        w = bw * size / total
        bar.append(f'<rect x="{x:.1f}" y="{y + 10}" width="{max(w - 2, 1):.1f}" height="8" fill="{shades[i]}"/>')
        legend.append(f'<rect x="{bx}" y="{y + 32 + i * 16}" width="7" height="7" fill="{shades[i]}"/>'
                      f'<text x="{bx + 14}" y="{y + 39 + i * 16}" font-size="11" fill="#999">{esc(name.lower())}'
                      f'<tspan x="{bx + bw}" text-anchor="end" fill="#555">{100 * size / total:.0f}%</tspan></text>')
        x += w
    clip = (f'<clipPath id="barclip"><rect x="{bx}" y="{y + 10}" height="8" width="0">'
            f'<animate attributeName="width" from="0" to="{bw}" begin="2s" dur="1.2s" fill="freeze" '
            f'calcMode="spline" keyTimes="0;1" keySplines=".16 1 .3 1"/></rect></clipPath>')
    out.append(f'{clip}<g clip-path="url(#barclip)">{"".join(bar)}</g>{fade_in(2.2, "".join(legend))}')
    return "".join(out)


# --------------------------------------------------------------------------- page

def page(d: dict) -> str:
    rng = random.Random(TODAY.isoformat())
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="{MONO}">
<title>Andrew Gonzalez (@{USER})</title>
<defs>
  <radialGradient id="glow"><stop offset="0" stop-color="#fff" stop-opacity=".22"/><stop offset=".35" stop-color="{GREEN}" stop-opacity=".08"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>
  <radialGradient id="vig" cx=".5" cy=".22" r=".9"><stop offset="0" stop-color="#0b0b0b"/><stop offset="1" stop-color="#000"/></radialGradient>
  <linearGradient id="sweep" gradientUnits="userSpaceOnUse" x1="-260" y1="0" x2="0" y2="0">
    <stop offset="0" stop-color="#fff"/><stop offset=".5" stop-color="{GREEN}"/><stop offset="1" stop-color="#fff"/>
    <animateTransform attributeName="gradientTransform" type="translate" values="0 0;1120 0;1120 0" keyTimes="0;.3;1" dur="7s" begin="1.6s" repeatCount="indefinite"/>
  </linearGradient>
  <clipPath id="page"><rect width="{W}" height="{H}" rx="12"/></clipPath>
</defs>
<g clip-path="url(#page)">
<rect width="{W}" height="{H}" fill="url(#vig)"/>
{starfield(rng)}
{emblem(430, 205)}
{wordmark("ANDREW", 382)}
{fade_in(1.4, f'<text x="430" y="492" font-size="13" fill="#fff" text-anchor="middle" letter-spacing="14">GONZALEZ</text>'
              f'<text x="430" y="520" font-size="11" fill="#666" text-anchor="middle" letter-spacing="4">@{USER.upper()}</text>')}
{fade_in(1.8, section_rule(600, "01", "LIFE", "conway's game of life, seeded from my contribution graph"))}
{fade_in(1.8, life(d["grid"], rng, 40, 625))}
{fade_in(1.8, section_rule(840, "02", "NUMBERS", "live from the github api"))}
{stats(d, 850)}
<text x="430" y="982" font-size="10" fill="#444" text-anchor="middle" letter-spacing="2">RENDERED {TODAY.isoformat()} BY GENERATE.PY · UPDATES DAILY</text>
</g>
</svg>"""


def main() -> None:
    OUT.mkdir(exist_ok=True)
    svg = page(fetch())
    (OUT / "profile.svg").write_text(svg, encoding="utf-8")
    print(f"profile.svg: {len(svg.encode()) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
