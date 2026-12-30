"""Draws the contribution calendar as the wake of a butterfly.

The threads come down from the image above, on the left. A butterfly follows them,
crosses the last six months and leaves the bundle behind it.
The bundle is as wide as the week was busy: the weekly sum of GitHub's own levels
(0 to 4 for each day), lightly smoothed. The butterfly comes to rest on this week.

    GITHUB_TOKEN=... python3 -I scripts/flight.py <user> <output folder>
    python3 -I scripts/flight.py --file calendar.json <output folder>

Only the Python standard library is used.
"""
import datetime
import json
import math
import os
import pathlib
import sys
import urllib.request

SHAPES = json.loads((pathlib.Path(__file__).parent / "flight_shapes.json").read_text())
IVORY, MUTED, ORANGE, THREAD = "#e8e0d2", "#b4b3ab", "#ff6a1f", "#efddc2"
LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
WEEKS, THREADS = 26, 26
FLIGHT, LOOP = 9, 15  # seconds: the flight, and how often the light runs through the threads again
QUERY = """query($login: String!) { user(login: $login) { contributionsCollection { contributionCalendar {
  weeks { contributionDays { date contributionLevel } } } } } }"""


def fetch(user, token):
    """The same calendar GitHub shows on the profile: a list of (date, level)."""
    body = json.dumps({"query": QUERY, "variables": {"login": user}}).encode()
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        answer = json.load(response)
    if answer.get("errors"):
        raise SystemExit(f"GitHub refused the query: {answer['errors']}")
    weeks = answer["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return [(d["date"], LEVELS[d["contributionLevel"]]) for w in weeks for d in w["contributionDays"]]


def to_weeks(days):
    """The last weeks, each one starting on Sunday as on GitHub: a list of [(date, level), ...]."""
    days = sorted((datetime.date.fromisoformat(d), level) for d, level in days)
    last = days[-1][0]
    start = last - datetime.timedelta(days=(last.weekday() + 1) % 7 + 7 * (WEEKS - 1))
    weeks = [[] for _ in range(WEEKS)]
    for date, level in days:
        if date >= start:
            weeks[(date - start).days // 7].append((date, level))
    return weeks


def widths(weeks):
    """How far the threads open at any point of the way, from 0 to 1."""
    totals = [sum(level for _, level in week) for week in weeks]

    def smooth(x):
        near = [math.exp(-(((x - i) / 0.7) ** 2) / 2) for i in range(len(totals))]
        return sum(k * t for k, t in zip(near, totals)) / 1.76

    top = max(max(smooth(i / 4) for i in range(4 * len(totals))), 1)
    return lambda x: smooth(x) / top


def curve(points):
    """A smooth line through the points."""
    p = [points[0]] + points + [points[-1]]
    out = [f"M{points[0][0]:.1f} {points[0][1]:.1f}"]
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        out.append(
            f"C{b[0] + (c[0] - a[0]) / 6:.1f} {b[1] + (c[1] - a[1]) / 6:.1f}"
            f" {c[0] - (d[0] - b[0]) / 6:.1f} {c[1] - (d[1] - b[1]) / 6:.1f} {c[0]:.1f} {c[1]:.1f}"
        )
    return "".join(out)


def descent(kind, end):
    """The threads of the image above, down to the first week: the middle line, its normals, the threads."""
    middle, threads = SHAPES["joint"][kind]["middle"], SHAPES["joint"][kind]["threads"]
    normals = []
    for (ax, ay), (bx, by) in zip(middle, middle[1:] + [end]):
        d = math.dist((ax, ay), (bx, by))
        normals.append(((ay - by) / d, (bx - ax) / d))
    return middle, normals, threads


def progress(line):
    """The share of the line that lies before each of its points."""
    length = [0]
    for a, b in zip(line, line[1:]):
        length.append(length[-1] + math.dist(a, b))
    return [n / length[-1] for n in length]


def word(shape, x, y, fill):
    return f'<path fill="{fill}" transform="translate({x:.1f} {y})" d="{shape["d"]}"/>'


def draw(kind, weeks, width, height, left, middle, spread, title, size, moving=True):
    pitch = (width - 2 * left) / (WEEKS - 1)
    X = lambda i: left + i * pitch
    open_ = widths(weeks)
    today = WEEKS - 1
    steps = [i / 2 for i in range(2 * today + 1)]
    ends = lambda x: min(1, (today - x) / 2.5)  # the threads meet again at the butterfly

    way = [(X(x), middle + 9 * math.sin(x * 0.42 + 0.5) - 0.9 * max(0, x - 21) ** 2) for x in steps]
    middle_line, normals, above = descent(kind, way[0])
    threads = []
    for k in range(THREADS):
        phase = k / THREADS * 2 * math.pi
        reach = 1 if k % 2 else 0.62
        line = []
        for x, (px, py) in zip(steps, way):
            half = (8 + spread * open_(x)) * ends(x) + 3 * (1 - ends(x))
            line.append((px, py + half * reach * math.sin(phase + x * 0.33 + 0.4 * math.sin(x * 0.21))))
        threads.append((line, 0.68 + 0.32 * (0.5 + 0.5 * math.cos(phase))))
    # every thread goes on from one of the threads above, in the same order, so that they do not jump
    order = sorted(range(THREADS), key=lambda k: -threads[k][0][0][1])
    for place, k in enumerate(order):
        line, alpha = threads[k]
        offset = line[0][1] - way[0][1]
        path = []
        for i, (x, y) in enumerate(above[place * len(above) // THREADS]):
            t = max(0, i / len(middle_line) - 0.55) / 0.45
            t = t * t * (3 - 2 * t)
            (mx, my), (nx, ny) = middle_line[i], normals[i]
            path.append((x + (mx + nx * offset - x) * t, y + (my + ny * offset - y) * t))
        threads[k] = (path + line, alpha)
    way = [tuple(point) for point in middle_line] + way

    # the flight, and the light that runs along the threads together with it
    along = [sum(p) / THREADS for p in zip(*(progress(line) for line, _ in threads))]
    fly, drawn, light = [], [], []
    for i, (x, y) in enumerate(way):
        a, b = way[max(i - 1, 0)], way[min(i + 1, len(way) - 1)]
        turn = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) * 0.6
        share = i / (len(way) - 1)
        fly.append(f"{share * 100:.2f}%{{transform:translate({x:.1f}px,{y:.1f}px) rotate({turn:.1f}deg)}}")
        drawn.append(f"{share * 100:.2f}%{{stroke-dashoffset:{1 - along[i]:.4f}}}")
        light.append(f"{share * FLIGHT / LOOP * 100:.2f}%{{stroke-dashoffset:{-along[i]:.4f}}}")
    light.append("100%{stroke-dashoffset:-1.3}")
    rest = fly[-1][fly[-1].index("transform"):-1]

    months, seen = [], None
    for i, week in enumerate(weeks):
        if week and week[0][0].month != seen:
            if week[0][0].day <= 7:
                months.append(word(SHAPES["months"][week[0][0].month - 1], X(i) - 4, height - 28, MUTED))
            seen = week[0][0].month

    wing = lambda k: (
        f'<path fill="#5a2413" stroke="#a8501f" stroke-width="1.6" d="{SHAPES["wing"][k]}"/>'
        f'<path fill="url(#o)" d="{SHAPES["cells"][k]}"/>'
        + "".join(f'<circle cx="{a}" cy="{b}" r="1.9" fill="#f4ead6"/>' for a, b in SHAPES["tips"][k])
    )
    bundle = "".join(
        f'<path pathLength="1" stroke-opacity="{alpha:.2f}" d="{curve(line)}"/>' for line, alpha in threads
    )
    active = sum(1 for week in weeks for _, level in week if level)
    label = f"Contributions in the last six months, week by week: {active} active days."
    motion = f"""
.b{{animation:fly {FLIGHT}s linear both}}
.w{{stroke-dasharray:1 1;animation:drawn {FLIGHT}s linear both}}
.t{{animation:light {LOOP}s linear infinite both}}
.t1{{stroke-dasharray:0 1.78 .22 0}}.t2{{stroke-dasharray:0 1.86 .14 0}}.t3{{stroke-dasharray:0 1.93 .07 0}}
.e{{animation:stay 1s {FLIGHT - 1}s both}}
.f{{animation:flap .45s ease-in-out {2 * round(FLIGHT / 0.9)} alternate,breathe 2.6s {FLIGHT}s ease-in-out infinite alternate}}
@keyframes flap{{from{{transform:scaleX(1)}}to{{transform:scaleX(.42)}}}}
@keyframes breathe{{from{{transform:scaleX(1)}}to{{transform:scaleX(.8)}}}}
@keyframes stay{{from{{opacity:0}}}}
@keyframes fly{{{"".join(fly)}}}
@keyframes drawn{{{"".join(drawn)}}}
@keyframes light{{{"".join(light)}}}
"""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="{label}"><title>{label}</title>
<defs>
<linearGradient id="n" x1="0" y1="0" x2="0" y2="1"><stop stop-color="{SHAPES["light"][kind][0]}"/><stop offset="1" stop-color="{SHAPES["light"][kind][1]}"/></linearGradient>
<linearGradient id="d"><stop stop-opacity="0"/><stop offset="1" stop-opacity="{SHAPES["light"]["side"]}"/></linearGradient>
<radialGradient id="o" gradientUnits="userSpaceOnUse" cx="0" cy="0" r="125"><stop stop-color="#e0700f"/><stop offset=".5" stop-color="#ff8a1c"/><stop offset="1" stop-color="#ff9d33"/></radialGradient>
<filter id="s" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="9"/></filter>
<g id="r">{wing("h")}{wing("f")}</g>
<g id="q"><path d="{SHAPES["wing"]["h"]}"/><path d="{SHAPES["wing"]["f"]}"/></g>
<g id="g">{bundle}</g>
</defs>
<style>{motion if moving else f".b{{{rest}}}"}</style>
<rect width="{width}" height="{height}" fill="url(#n)"/><rect width="{width}" height="{height}" fill="url(#d)"/>
{title}
{"".join(months)}
<g fill="none" stroke="#0b141d" stroke-width="2.2" opacity=".28" transform="translate(4 8)"><use href="#g" class="w"/></g>
<g fill="none" stroke="{THREAD}" stroke-width=".85"><use href="#g" class="w"/></g>
<g fill="none" stroke="{ORANGE}"><g class="e"><use href="#g" stroke-dasharray="0 .87 .13 0" opacity=".55"/><use href="#g" stroke-dasharray="0 .93 .07 0"/></g>
{'<use href="#g" class="t t1" opacity=".4"/><use href="#g" class="t t2" opacity=".6"/><use href="#g" class="t t3" stroke-width="1.2"/>' if moving else ""}</g>
<g class="b"><g transform="scale({size})">
<g transform="translate(18 34) rotate(47)" fill="#07111a" opacity=".5" filter="url(#s)"><g class="f"><use href="#q"/></g><g transform="scale(-1 1)"><g class="f"><use href="#q"/></g></g></g>
<g transform="rotate(47)"><g class="f"><use href="#r"/></g><g transform="scale(-1 1)"><g class="f"><use href="#r"/></g></g>
<path d="M0-16C-4-6-4 20 0 44C4 20 4-6 0-16Z" fill="{IVORY}"/><path d="M-1-14C-6-30-13-42-22-52M1-14C6-30 13-42 22-52" fill="none" stroke="{IVORY}" stroke-width="2.4" stroke-linecap="round"/><circle cx="-22" cy="-52" r="3" fill="{IVORY}"/><circle cx="22" cy="-52" r="3" fill="{IVORY}"/></g></g></g>
</svg>
"""


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "--file":
        days, folder = json.loads(pathlib.Path(sys.argv[2]).read_text()), sys.argv[3]
    else:
        days, folder = fetch(sys.argv[1], os.environ["GITHUB_TOKEN"]), sys.argv[2]
    weeks, w = to_weeks(days), SHAPES["words"]
    wide = word(w["wide"], 47, 70, IVORY) + word(w["note"], 48, 99, MUTED)
    tall = (word(w["half1"], 25, 62, IVORY) + word(w["half2"], 25, 108, IVORY)
            + word(w["note1"], 26, 146, MUTED) + word(w["note2"], 26, 171, MUTED))
    out = pathlib.Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    for name, moving in (("flight", True), ("flight-still", False)):
        (out / f"{name}.svg").write_text(draw("wide", weeks, 900, 360, 76, 220, 70, wide, 0.44, moving))
    (out / "flight-phone.svg").write_text(draw("phone", weeks, 450, 420, 50, 284, 60, tall, 0.34))


if __name__ == "__main__":
    main()
