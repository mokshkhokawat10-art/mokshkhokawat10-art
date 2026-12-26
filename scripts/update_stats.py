#!/usr/bin/env python3
"""Draw the GitHub cards in assets/stats/ from public data.

Commits are counted in the repositories themselves, so work made with a git
email that is not linked to the account still counts. Standard library only,
and no login: it reads only what any visitor can see.

    python scripts/update_stats.py
"""
import json
import math
import random
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path

USER = "mokshkhokawat10-art"
OUT = Path(__file__).resolve().parent.parent / "assets" / "stats"
LOCAL = timezone(timedelta(hours=5, minutes=30))  # days start at midnight here
SKIP_LANGUAGES = {"JARVIS"}  # a virtualenv copy is committed there and would count as Python
WEEKS = 26
DAY = timedelta(days=1)

BG, LINE, EDGE = "#0b0818", "#241a4d", "#3d2c78"
INK, SOFT, DIM = "#f3ecff", "#bdb4e2", "#9a8fd0"
PURPLE, BLUE, LAMP = "#a855f7", "#38a8ff", "#ffbd66"
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,'Cascadia Mono',Consolas,'Liberation Mono',monospace"

# 5x7 pixel glyphs: five columns, one byte each, lowest bit on top.
GLYPHS = {
    "0": "3e5149453e", "1": "00427f4000", "2": "4261514946", "3": "2241494936", "4": "1814127f10",
    "5": "2745454539", "6": "3c4a494930", "7": "0171090503", "8": "3649494936", "9": "064949291e",
    "A": "7e1111117e", "B": "7f49494936", "C": "3e41414122", "D": "7f4141413e", "E": "7f49494941",
    "F": "7f09090901", "G": "3e41494979", "J": "2040413f01", "L": "7f40404040", "M": "7f020c027f",
    "N": "7f0408107f", "O": "3e4141413e", "P": "7f09090906", "R": "7f09192946", "S": "4649494931",
    "T": "01017f0101", "U": "3f4040403f", "V": "1f2040201f", "Y": "0708700807",
}


# ---------------------------------------------------------------- data

def api(path):
    request = urllib.request.Request("https://api.github.com" + path, headers={
        "Accept": "application/vnd.github+json", "User-Agent": "profile-stats"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def pages(path):
    found, page = [], 1
    while True:
        batch = api(f"{path}?per_page=100&page={page}")
        found += batch
        if len(batch) < 100:
            return found
        page += 1


def read(repo):
    """Return (commits, bytes per language) for one repository."""
    base = f"/repos/{USER}/{repo['name']}"
    try:
        return pages(base + "/commits"), {} if repo["name"] in SKIP_LANGUAGES else api(base + "/languages")
    except urllib.error.HTTPError as error:
        if error.code == 409:  # empty repository
            return [], {}
        raise


def collect():
    """Return (public repo count, commits per day, bytes per language)."""
    repos = [r for r in pages(f"/users/{USER}/repos") if not r["fork"]]
    days, languages = Counter(), Counter()
    with ThreadPoolExecutor(6) as pool:
        for commits, sizes in pool.map(read, repos):
            languages.update(sizes)
            for author in (c["commit"]["author"] for c in commits):
                if "[bot]" not in author["name"]:
                    when = datetime.fromisoformat(author["date"].replace("Z", "+00:00"))
                    days[when.astimezone(LOCAL).date()] += 1
    return len(repos), days, languages


def streaks(days, today):
    """Return (current, longest) runs of days with a commit. Today may still be empty."""
    run = longest = 0
    last = None
    for day in sorted(days):
        run = run + 1 if last and day - last == DAY else 1
        longest, last = max(longest, run), day
    return (run if last and today - last <= DAY else 0), longest


# ---------------------------------------------------------------- drawing

def rect(x, y, w, h, fill, extra=""):
    return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{fill}"{extra}/>'


def pixels(text, x, y, size, fill):
    d = ""
    for i, char in enumerate(text):
        glyph = GLYPHS.get(char)
        for col in range(5 if glyph else 0):
            bits = int(glyph[col * 2:col * 2 + 2], 16)
            for row in range(7):
                if bits >> row & 1:
                    d += f"M{x + (i * 6 + col) * size:g} {y + row * size:g}h{size}v{size}h-{size}z"
    return f'<path fill="{fill}" d="{d}"/>'


def label(text, x, y, size=13, fill=SOFT, font="s", anchor="start"):
    return f'<text x="{x:g}" y="{y:g}" class="{font}" font-size="{size}" fill="{fill}" text-anchor="{anchor}">{escape(text)}</text>'


def card(name, width, height, title, body, style=""):
    w, h = width, height
    outline = f"M6 0H{w-6}V2H{w-2}V6H{w}V{h-6}H{w-2}V{h-2}H{w-6}V{h}H6V{h-2}H2V{h-6}H0V6H2V2H6z"
    border = (f"M6 1H{w-6}M6 {h-1}H{w-6}M1 6V{h-6}M{w-1} 6V{h-6}M6 1V3H2M{w-6} 1V3H{w-2}"
              f"M6 {h-1}V{h-3}H2M{w-6} {h-1}V{h-3}H{w-2}")
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-labelledby="t">'
           f'<title id="t">{escape(title)}</title><style>.s{{font-family:{SANS}}}.m{{font-family:{MONO}}}{style}'
           f'@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>'
           f'<clipPath id="r"><path d="{outline}"/></clipPath><g clip-path="url(#r)">{rect(0, 0, w, h, BG)}{body}'
           f'<path d="{border}" stroke="{EDGE}" stroke-width="2" fill="none" shape-rendering="crispEdges"/></g></svg>\n')
    (OUT / name).write_text(svg, encoding="utf-8", newline="\n")


def overview(repo_count, days, today):
    total, (current, longest) = sum(days.values()), streaks(days, today)
    body = label("Commits in public repos", 18, 31) + label(f"{today.day} {today:%b %Y}", 398, 31, 12, DIM, "m", "end")
    body += pixels(str(total), 18, 46, 6, INK)
    if days:
        body += label(f"since {min(days):%B %Y}", 24 + len(str(total)) * 36, 87, 13, DIM)
    tiles = [(longest, "Longest streak"), (current, "Current streak"), (len(days), "Active days"), (repo_count, "Public repos")]
    for i, (value, name) in enumerate(tiles):
        x = 18 + i * 98
        body += pixels(str(value), x, 116, 3, BLUE if i < 2 else INK) + label(name, x, 156, 12)
        if i < 2:
            body += label("day" if value == 1 else "days", x + 3 + len(str(value)) * 18, 137, 12, DIM)
    body += label("Last 28 days", 18, 186, 12, DIM)
    top = max([days[today - DAY * i] for i in range(28)] + [1])
    for i in range(28):
        count = days[today - DAY * (27 - i)]
        level = math.ceil(count / top * 4)
        fill = ("#1c1440", "#4b2a86", "#7138bd", "#9148e0", "#c58bff")[level]
        body += rect(18 + i * 13.6, 196, 11, 18, fill)
    card("overview.svg", 416, 232, f"{total} commits in {repo_count} public repositories, longest streak {longest} days", body)


def language_bars(languages):
    total, top = sum(languages.values()) or 1, languages.most_common(6)
    peak = top[0][1] if top else 1
    body = label("Languages by code size", 18, 31) + label("public repos", 398, 31, 12, DIM, "m", "end")
    for i, (name, size) in enumerate(top):
        y, cells = 50 + i * 29, 21
        body += label(name.replace(" Notebook", ""), 18, y + 12, 13, INK, "m") + rect(118, y, cells * 10 - 2, 14, "#1c1440")
        body += rect(118, y, max(2, (cells * 10 - 2) * size / peak), 14, PURPLE)
        body += "".join(rect(126 + c * 10, y, 2, 14, BG) for c in range(cells - 1))
        body += label(f"{size / total:.1%}", 398, y + 12, 13, SOFT, "m", "end")
    card("languages.svg", 416, 232, "Most used languages by code size", f'<g shape-rendering="crispEdges">{body}</g>')


def skyline(days, today):
    """One building per week, one lit window per commit."""
    start = today - DAY * ((today.weekday() + 1) % 7 + 7 * (WEEKS - 1))  # weeks start on Sunday
    weeks = [sum(days[start + DAY * (7 * w + d)] for d in range(7)) for w in range(WEEKS)]
    per, ground = max(1, math.ceil(max(weeks) / 60)), 111
    pitch = min(7, 80 // max(1, math.ceil(max(weeks) / per / 3)))  # height of one floor
    rnd = random.Random(7)
    art = "".join(rect(0, i * 16, 423, 16, c) for i, c in enumerate(("#080a22", "#0b0e2f", "#10123c", "#171748", "#211b56", "#2d2064", "#3c2674")))
    stars = [f"M{rnd.randint(4, 418)} {rnd.randint(4, 74)}h1v1h-1z" for _ in range(60)]
    art += f'<path fill="#7a80d8" d="{"".join(stars[:38])}"/><path class="tw" fill="#e4e2ff" d="{"".join(stars[38:])}"/>'
    moon = [(x, y) for y in range(-8, 9) for x in range(-8, 9) if x * x + y * y <= 68 and (x + 4) ** 2 + (y + 3) ** 2 > 52]
    art += f'<path fill="#f3ecff" d="{"".join(f"M{262 + x} {27 + y}h1v1h-1z" for x, y in moon)}"/>'
    months = ""
    for w, count in enumerate(weeks):
        x, first = 4 + w * 16, start + DAY * 7 * w
        if first.day <= 7 and w < WEEKS - 1:
            months += pixels(f"{first:%b}".upper(), x, 118, 1, DIM)
        if not count:  # a quiet week is a park
            for tx in rnd.sample(range(0, 12, 3), 2):
                tall = rnd.randint(3, 6)
                art += rect(x + tx, ground - tall, 3, tall - 1, "#1a3550") + rect(x + tx + 1, ground - 1, 1, 1, "#1a2440")
            continue
        lit = math.ceil(count / per)
        floors = math.ceil(lit / 3)
        height, now = floors * pitch + 4, w == WEEKS - 1
        y = ground - height
        art += rect(x, y, 12, height, "#0f0d2b") + rect(x, y, 12, 1, PURPLE if now else "#4a429c") + rect(x, y, 1, height, PURPLE if now else "#2b2668")
        if not now and rnd.random() < 0.5:
            art += rect(x + 8, y - 5, 1, 5, "#2b2668")
        for n in range(floors * 3):
            wx, wy = x + 2 + n % 3 * 3, ground - pitch - n // 3 * pitch
            art += rect(wx, wy, 2, pitch - 2 - (pitch > 5), (LAMP if (n * 7 + w) % 5 else "#ffe0ad") if n < lit else "#1f1b4a")
        if now or count == max(weeks) and count not in weeks[w + 1:]:
            text = str(count)
            art += pixels(text, x + 6 - len(text) * 3, y - 10, 1, INK)
    art += rect(0, ground, 423, 17, "#090714") + rect(0, ground, 423, 1, PURPLE) + rect(212, ground, 211, 1, BLUE)
    art += '<g class="car"><path fill="#fff3d6" d="M7 113h2v1h-2z"/><path fill="#ff5f7a" d="M0 113h1v1h-1z"/><path fill="#5a43b0" d="M1 112h6v2h-6z"/></g>'
    total = sum(weeks)
    text = pixels(str(total), 18, 18, 3, INK) + label(f"commits in the last {WEEKS} weeks", 26 + len(str(total)) * 18, 36, 17, INK)
    text += rect(712, 23, 10, 10, LAMP) + label(f"= {per} commit{'s' if per > 1 else ''}", 730, 34, 17, INK)
    style = (".tw{animation:tw 5s ease-in-out infinite}@keyframes tw{50%{opacity:.25}}"
             ".car{animation:car 16s linear infinite}@keyframes car{0%{transform:translateX(-12px)}70%,100%{transform:translateX(430px)}}")
    card("skyline.svg", 846, 256, f"{total} commits in the last {WEEKS} weeks, one building per week",
         f'<g transform="scale(2)" shape-rendering="crispEdges">{art}{months}</g>{text}', style)


def main():
    repo_count, days, languages = collect()  # any API error stops here, so the last good cards stay in place
    today = datetime.now(LOCAL).date()
    OUT.mkdir(parents=True, exist_ok=True)
    overview(repo_count, days, today)
    language_bars(languages)
    skyline(days, today)
    print(f"{sum(days.values())} commits, {repo_count} repos, {len(days)} active days")


if __name__ == "__main__":
    main()
