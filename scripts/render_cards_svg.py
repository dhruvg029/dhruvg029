#!/usr/bin/env python3
"""
Render the profile README's cards as animated SVGs into cards/.

Design: "Three Worlds", matched to avivashishta.com (paper, ink, and one colour per
world: BUILD blue, BRAND red, LEARN yellow; Instrument Serif, Geist, Geist Mono).

Every card is a standalone SVG shown through <img>, so it can only use what GitHub
allows there: inline CSS animations, SMIL and fonts embedded as data URIs (no JS,
no external requests). Fonts are subset WOFFs in fonts/ (SIL OFL).

Live numbers come from data/contributions.json (fetch_contributions.py). The
brand and blog numbers are set by hand below; they come from data/stats.json in
the avivashishta.com repo.

Run by .github/workflows/update-profile-art.yml after fetch_contributions.py.
"""
import base64
import datetime
import json
import os
import re
from html import escape

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
DATA = os.path.join(ROOT, "data", "contributions.json")
OUT = os.path.join(ROOT, "svgs")
FONTS = os.path.join(ROOT, "fonts")
PORTRAIT = os.path.join(ROOT, "svgs/dhruv-ascii.svg")

# ---- brand tokens -----------------------------------------------------------
PAPER = "#f3f3f1"
PAPER_DEEP = "#e2e2de"
INK = "#111111"
INK_SOFT = "#3a3a3c"
MUTED = "#6e6e73"
RULE = "#dcdcd7"
TECH = "#2f55ff"
STUDIO = "#ef3b2d"
LEARN = "#ffc81a"
W = 880  # full card width, GitHub's README column at 100%

SERIF = "'Instrument Serif', Georgia, serif"
SANS = "Geist, system-ui, -apple-system, sans-serif"
MONO = "'Geist Mono', ui-monospace, SFMono-Regular, Menlo, monospace"

FONT_FILES = {
    "serif": ("Instrument Serif", "normal", 400, "serif-400.woff"),
    "serif-i": ("Instrument Serif", "italic", 400, "serif-italic.woff"),
    "sans": ("Geist", "normal", 400, "geist-400.woff"),
    "sans-b": ("Geist", "normal", 600, "geist-600.woff"),
    "mono": ("Geist Mono", "normal", 400, "geistmono-400.woff"),
}

BASE_CSS = """
@keyframes rise{from{opacity:0;transform:translateY(16px)}to{opacity:1;transform:none}}
@keyframes fade{from{opacity:0}to{opacity:1}}
@keyframes grow{from{transform:scaleY(0)}to{transform:scaleY(1)}}
@keyframes pop{0%{opacity:0;transform:scale(.3)}70%{opacity:1;transform:scale(1.15)}100%{opacity:1;transform:none}}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.25}}
@keyframes nudge{0%,100%{transform:none}50%{transform:translateX(4px)}}
@keyframes nudgeup{0%,100%{transform:none}50%{transform:translate(3px,-3px)}}
.r{opacity:0;animation:rise .8s cubic-bezier(.2,.7,.2,1) both;transform-box:fill-box}
.f{opacity:0;animation:fade .9s ease-out both}
.g{transform-box:fill-box;transform-origin:bottom;transform:scaleY(0);animation:grow .8s cubic-bezier(.2,.7,.2,1) both}
.p{opacity:0;transform-box:fill-box;transform-origin:center;animation:pop .4s ease-out both}
.live{animation:pulse 1.6s ease-in-out infinite}
.n{transform-box:fill-box;animation:nudge 1.8s ease-in-out infinite}
.nu{transform-box:fill-box;animation:nudgeup 1.8s ease-in-out infinite}
@keyframes tilein{0%{opacity:0;transform:translateY(90px) scale(.6) rotate(-9deg)}55%{opacity:1;transform:translateY(-10px) scale(1.05) rotate(2deg)}75%{transform:translateY(3px) scale(.98) rotate(-.8deg)}90%{transform:translateY(-1px) scale(1.01) rotate(.2deg)}100%{opacity:1;transform:none}}
@keyframes slidein{from{opacity:0;transform:translateX(-26px)}to{opacity:1;transform:none}}
@keyframes arrowin{0%{opacity:0;transform:translateX(-30px)}60%{opacity:1;transform:translateX(6px)}100%{opacity:1;transform:none}}
@keyframes roll{from{transform:translateY(60px)}to{transform:none}}
@keyframes sheen{0%{transform:translateX(-260px) skewX(-20deg)}22%,100%{transform:translateX(420px) skewX(-20deg)}}
@keyframes ring{0%{opacity:.7;transform:scale(.2)}100%{opacity:0;transform:scale(2.4)}}
.ti{opacity:0;transform-box:fill-box;transform-origin:50% 60%;animation:tilein 1.1s cubic-bezier(.2,.8,.2,1) both}
.sl{opacity:0;transform-box:fill-box;animation:slidein .6s cubic-bezier(.2,.7,.2,1) both}
.ai{opacity:0;transform-box:fill-box;animation:arrowin .7s cubic-bezier(.2,.7,.2,1) both}
.ro{transform-box:fill-box;animation:roll .8s cubic-bezier(.15,.8,.2,1) both}
.sh{animation:sheen 5s ease-in-out infinite}
.rg{opacity:0;transform-box:fill-box;transform-origin:center;animation:ring 1s ease-out both}
@media (prefers-reduced-motion: reduce){.r,.f,.g,.p,.live,.n,.nu,.ti,.sl,.ai,.ro,.rg{animation:none!important;opacity:1!important;transform:none!important}.sh,.rg{display:none}}
"""


def font_face(fonts):
    rules = []
    for key in fonts:
        entries = FONT_FILES.get(key)
        if not entries:
            continue
        if isinstance(entries, (str, os.PathLike)):
            entries = (entries,)
        for fn in entries:
            path = os.path.join(FONTS, fn)
            if not os.path.exists(path):
                continue
            with open(path, "rb") as f:
                b64 = base64.b64encode(f.read()).decode()
            rules.append(
                f'@font-face{{font-family:"{key}";src:url(data:font/woff;base64,{b64}) format("woff");}}'
            )
    return "".join(rules)


GAP = 12          # gap between cards, baked into the SVGs (GitHub's own spacing is uneven)
BOTTOM = 12       # bottom padding per row, matching GAP
COL = W / 3       # each card in a row of three is exactly a third of the column

def svg(w, h, body, fonts, label, extra_css="", left=0, right=0, bottom=BOTTOM):
    """Card of w x h drawn at x=left inside a transparent canvas, padded so rows tile exactly."""
    if left:
        body = f'<g transform="translate({left:.3f} 0)">{body}</g>'
    w, h = w + left + right, h + bottom
    css = font_face(fonts) + BASE_CSS + extra_css
    if os.environ.get("STATIC"):  # preview: show every animation at its end state
        css += ".r,.f,.g,.p,.live,.n,.nu,.ti,.sl,.ai,.ro{animation:none!important;opacity:1!important;transform:none!important}.sh,.rg{display:none}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.3f}" height="{h}" viewBox="0 0 {w:.3f} {h}" '
        f'role="img" aria-label="{escape(label)}"><title>{escape(label)}</title>'
        f"<style>{css}</style>{body}</svg>"
    )


def write(name, content):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name)
    with open(path, "w") as f:
        f.write(content)
    print(f"wrote svgs/{name} ({len(content) // 1024} KB)")


def d(s):  # animation delay attribute
    return f'style="animation-delay:{s:.2f}s"'

def wrap(text, n):
    lines, line = [], ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > n:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return lines + [line] if line else lines

def text_lines(x, y, lines, lh, attrs):
    return "".join(
        f'<text x="{x}" y="{y + i * lh}" {attrs}>{escape(l)}</text>' for i, l in enumerate(lines)
    )

def activity(data):
    h = 424
    card_w = max(W, 920)
    mono = 'ui-monospace, SFMono-Regular, Menlo, Consolas, monospace'
    bg = "#0d1117"
    bg2 = "#111722"
    tile_bg = "#161b22"
    frame = "#30363d"
    ink = "#e6edf3"
    muted = "#7d8590"
    accent = "#39d353"

    # GitHub-inspired contribution greens (low -> peak)
    g_empty = "#1b2420"
    g_low = "#0e4429"
    g_mid = "#006d32"
    g_high = "#26a641"
    g_peak = "#39d353"

    def _short_date(iso_str):
        dt = datetime.date.fromisoformat(iso_str)
        fmt = "%b %#d" if os.name == "nt" else "%b %-d"
        return dt.strftime(fmt)

    def _span(streak):
        if not streak.get("length"):
            return "—" # or "&#8212;"
        return f'{_short_date(streak["start"])} - {_short_date(streak["end"])}'

    # ---- Left: compact 12-month bar chart ----
    monthly = data["monthly"][-12:]
    best = max(monthly[:-1] or monthly, key=lambda m: m["total"])
    top = max(best["total"], 1)
    x0, x1, base, maxh, gap = 36, 504, 366, 185, 8
    bw = (x1 - x0 - gap * (len(monthly) - 1)) / len(monthly)
    bars = []
    for i, m in enumerate(monthly):
        total = m["total"]
        is_best = m is best
        ratio = total / top
        bh = max(4, round(ratio * maxh))
        x = x0 + i * (bw + gap)

        if is_best:
            fill, stroke = g_peak, g_peak
        elif total == 0:
            fill, stroke = g_empty, frame
        elif ratio < 0.25:
            fill, stroke = g_low, "#195c37"
        elif ratio < 0.55:
            fill, stroke = g_mid, "#1f7a44"
        else:
            fill, stroke = g_high, "#2eb84c"

        label = datetime.date.fromisoformat(m["month"] + "-01").strftime("%b")
        bars.append(
            f'<rect class="g" style="animation-delay:{2.2 + i * 0.07:.2f}s" x="{x:.1f}" y="{base - bh}" '
            f'width="{bw:.1f}" height="{bh}" rx="4" fill="{fill}" stroke="{stroke}" stroke-width="1">'
            f'<title>{label}: {total:,}</title></rect>'
            f'<text class="f" style="animation-delay:{2.2 + i * 0.07:.2f}s" x="{x + bw / 2:.1f}" y="{base + 24}" '
            f'text-anchor="middle" font-family="{mono}" font-size="11" fill="{muted}">{label}</text>'
        )
        if is_best:
            bars.append(
                f'<text class="p" style="animation-delay:3.2s" x="{x + bw / 2:.1f}" y="{base - bh - 10}" '
                f'text-anchor="middle" font-family="{mono}" font-size="11" font-weight="700" fill="{g_peak}">{total:,}</text>'
            )

    # ---- Right: 2x3 stat tiles matching stats.svg ----
    cur = data["current_streak"]
    lng = data["longest_streak"]
    best_day = data["best_day"]
    n_days = max(len(data.get("days", [])), 1)
    active_days = data["active_days"]
    total_contrib = data["total_contributions"]
    avg_active = data.get("avg_per_active_day", total_contrib / max(active_days, 1))

    tiles = [
        ("current streak", f'{cur["length"]:,}', " days", _span(cur), accent),
        ("longest streak", f'{lng["length"]:,}', " days", _span(lng), ink),
        ("contributions", f"{total_contrib:,}", "", "in the last year", ink),
        ("active days", f"{active_days:,}", f" / {n_days}", f"{active_days / n_days:.0%} of the year", ink),
        ("best day", f'{best_day["count"]:,}', "", _short_date(best_day["date"]), ink),
        ("avg / active day", f"{avg_active:,.1f}", "", "contributions", ink),
    ]

    grid_x = card_w - 36 - (165 * 2 + 14)
    grid_y = 36
    tile_w, tile_h, t_gap = 165, 114, 14
    tile_svg = []
    for i, (label, val_str, suffix, caption, val_color) in enumerate(tiles):
        col, row = i % 2, i // 2
        tx = grid_x + col * (tile_w + t_gap)
        ty = grid_y + row * (tile_h + t_gap)
        tile_svg.append(
            f'<g class="r" {d(2.3 + i * 0.08)}>'
            f'<rect x="{tx}" y="{ty}" width="{tile_w}" height="{tile_h}" rx="10" '
            f'fill="{tile_bg}" stroke="{frame}" stroke-width="1"/>'
            f'<text x="{tx + 14}" y="{ty + 28}" font-family="{mono}" font-size="11" fill="{muted}">$ {label}</text>'
            f'<text x="{tx + 14}" y="{ty + 72}" font-family="{mono}" font-size="28" font-weight="700" fill="{val_color}">'
            f'{val_str}<tspan font-size="13" font-weight="400" fill="{muted}">{suffix}</tspan></text>'
            f'<text x="{tx + 14}" y="{ty + 98}" font-family="{mono}" font-size="11" fill="{muted}">{caption}</text>'
            f'</g>'
        )

    bg_grad = (
        "<defs>"
        '<linearGradient id="bgGrad" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0%" stop-color="{bg2}"/>'
        f'<stop offset="100%" stop-color="{bg}"/>'
        "</linearGradient>"
        "</defs>"
    )

    body = f"""
    {bg_grad}
    <rect x="0.5" y="0.5" width="{card_w - 1}" height="{h - 1}" rx="14" fill="url(#bgGrad)" stroke="{frame}" stroke-width="1"/>
    <text class="f" {d(1.9)} x="36" y="54" font-family="{mono}" font-size="12" letter-spacing="1" fill="{muted}">$ last-12-months dhruvg029@github</text>
    <text class="r" {d(2.0)} x="36" y="110" font-family="{mono}" font-size="44" font-weight="700" fill="{ink}">{total_contrib:,} <tspan font-size="24" font-weight="400" fill="{muted}">contributions</tspan></text>
    {''.join(bars)}
    {''.join(tile_svg)}
    """
    write(
        "activity.svg",
        svg(
            card_w,
            h,
            body,
            [],
            f'{total_contrib:,} contributions in the last year, {cur["length"]}-day streak',
            bottom=0,
        ),
    )

MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
BG = "#0d1117"
BG2 = "#111722"
FRAME = "#30363d"
INK = "#e6edf3"
INK_SOFT = "#c9d1d9"
MUTED = "#7d8590"
ACCENT = "#39d353"

REPO_W, REPO_H = 880 / 3 - 8, 176
REPOS = [
    ("GenerativeAI-Bootcamp", "Materials and resources related to Generative AI terminologies", "LLMs, Langchain, Langgraph, MCP", ACCENT),
    ("ML-Deployment-Bootcamp", "Resources related to deployment of ML and AI Models and learn about cloud related terminologies.", "AWS, Azure, Docker", ACCENT),
    ("Data-Science-Bootcamp", "The treasure of practical implementations needed for Data Science and AI.", "Python, ML, DL, Images", ACCENT),
    ("Automated-Cycling-Forecaster", "An end-to-end Machine Learning project for cycling data in Flanders, Belgium.", "Docker, MLFlow, Airflow, AWS", ACCENT),
    ("Dialysis-Treatment-Analysis", "Check how the features between treatments influence the number of days hospitalized for kidney patients.", "R, Statistical Analysis", ACCENT),
    ("Duolingo-Spaced-Repetition-Analysis", "Analysis for the spaced repetition Duolingo dataset for learning experience of the users.", "Python, Regression", ACCENT),
]

def repo_card(i, name, desc, lang, color, stars=0):
    delay = 4.6 + i * 0.12
    meta = f"{lang} &#183; &#9733; {stars}" if stars else f"{lang} &#183; live"
    grad_id = f"repoBg{i}"
    body = f"""
<defs>
  <linearGradient id="{grad_id}" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0%" stop-color="{BG2}"/>
    <stop offset="100%" stop-color="{BG}"/>
  </linearGradient>
</defs>
<rect x="0.5" y="0.5" width="{REPO_W - 1}" height="{REPO_H - 1}" rx="14"
      fill="url(#{grad_id})" stroke="{FRAME}" stroke-width="1"/>
<g class="r" {d(delay)}>
  <rect x="24" y="29" width="8" height="8" rx="2" fill="{color}"/>
  <text x="40" y="39" font-family="{MONO}" font-weight="600" font-size="16" fill="{INK}">{escape(name)}</text>
  {text_lines(24, 70, wrap(desc, 34), 20, f'font-family="{MONO}" font-size="13" fill="{INK_SOFT}"')}
  <text x="24" y="{REPO_H - 22}" font-family="{MONO}" font-size="12" fill="{MUTED}">{meta}</text>
</g>
"""
    write(
        f"repo-{name}.svg",
        svg(REPO_W, REPO_H, body, [], f"{name}: {desc}", left=1, right=1, bottom=0),
    )

def repo_stars():
    stars = {}
    try:
        import requests

        for name, *_ in REPOS:
            r = requests.get(f"https://api.github.com/repos/dhruvg029/{name}", timeout=10)
            if r.ok:
                stars[name] = r.json().get("stargazers_count", 0)
    except Exception as e:  # offline: keep going without stars
        print(f"stars unavailable: {e}")
    return stars

if __name__ == "__main__":
    
    data = json.load(open(DATA))
    activity(data)

    stars = repo_stars()
    for i, (name, desc, lang, color) in enumerate(REPOS):
        repo_card(i, name, desc, lang, color, stars.get(name) if name != "india-protest-map" else 0)