#!/usr/bin/env python3
"""Build the darius-atsu profile README images in a "Warm Editorial" style.

Every word on these images comes from the public site dariusatsu.com, and the
activity calendar comes from the public, signed-out GitHub contributions page.
Nothing here may come from private repos or local notes.

Usage: python scripts/build_profile.py            (writes assets/profile/)
       STATIC=1 python scripts/build_profile.py   (animations off, for previews)
Needs: pip install fonttools brotli
"""
import base64
import colorsys
import io
import os
import re
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from html import unescape
from pathlib import Path
from xml.sax.saxutils import escape

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "scripts" / "fonts"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "assets" / "profile"
GITHUB_USER = "darius-atsu"
OUT.mkdir(parents=True, exist_ok=True)
STATIC = bool(os.environ.get("STATIC"))
W = 846


def hsl(h, s, l, a=None):
    r, g, b = colorsys.hls_to_rgb(h / 360, l / 100, s / 100)
    hx = "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))
    return (hx, a) if a is not None else (hx, 1)


# Colour tokens: light = Warm Editorial, dark = ink
THEMES = {
    "light": dict(bg=hsl(30, 25, 94), fg=hsl(0, 0, 15), primary=hsl(0, 72, 47), primary_fg=hsl(30, 25, 94),
                  secondary=hsl(30, 15, 88), muted_fg=hsl(0, 0, 38), text2=hsl(0, 0, 36), text_muted=hsl(0, 0, 42),
                  border=hsl(0, 0, 15, .1), surface=hsl(0, 0, 0, .05), frame=hsl(0, 0, 15, .1)),
    "dark": dict(bg=hsl(20, 10, 9), fg=hsl(30, 20, 90), primary=hsl(0, 78, 66), primary_fg=hsl(20, 10, 9),
                 secondary=hsl(20, 8, 17), muted_fg=hsl(30, 8, 68), text2=hsl(30, 8, 72), text_muted=hsl(30, 6, 62),
                 border=hsl(30, 20, 90, .12), surface=hsl(0, 0, 100, .07), frame=hsl(30, 20, 90, .12)),
}


def paint(c, attr="fill"):
    hx, a = c
    return f'{attr}="{hx}"' + (f' {attr}-opacity="{a}"' if a != 1 else "")


# ---------------------------------------------------------------- content (from dariusatsu.com)
HERO_LABEL = "london, uk · open to remote"
HERO_RIGHT = "it · data · development"
NAME = "Darius Atsu"
INTRO = ["Technical generalist moving into", "IT support, data and development."]
BADGES = ["it support", "data & reporting", "development", "automation", "technical operations"]

SKILLS = [
    ("IT & platforms", "Practical support across the Microsoft ecosystem, identity, device management and IT service workflows."),
    ("Development & automation", "Hands-on feature support, internal tools and scripts that reduce repetitive work and improve workflows."),
    ("Data & reporting", "Turning business requirements and untidy datasets into clear, useful analytical outputs."),
    ("Support & operations", "Calm troubleshooting, careful documentation and a systems-thinking approach shaped by real operational responsibility."),
    ("Leadership & customer care", "Experience leading teams of 5 to 20, training staff and resolving sensitive or escalated customer issues."),
]

CTA_LABEL = "open to opportunities"
CTA_HEAD = "Let’s talk."
CTA_BODY = ("I’m looking for my next role in technology and IT. If you need a practical problem-solver "
            "who can learn quickly and communicate clearly, I’d like to hear from you.")
CTA_BUTTON = "dariusatsu.com  →"
CTA_META = "on-site in london, hybrid or remote"

ALL_TEXT = "".join([HERO_LABEL, HERO_RIGHT, NAME, *INTRO, *BADGES, *(a + b for a, b in SKILLS),
                    CTA_LABEL, CTA_HEAD, CTA_BODY, CTA_BUTTON, CTA_META, "skills & capabilities", "0123456789 ",
                    "activity public github contributions, last 12 months less more updated active days "
                    "busiest day streak in a row janfebmaraprmayjunjulaugsepoctnovdec"])


# ---------------------------------------------------------------- fonts
def make_font(src, axes):
    f = instancer.instantiateVariableFont(TTFont(FONTS / src), axes)
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.layout_features = ["kern", "liga"]
    opts.name_IDs = []
    opts.notdef_outline = True
    sub = subset.Subsetter(opts)
    sub.populate(text=ALL_TEXT + ALL_TEXT.upper() + ALL_TEXT.lower())
    sub.subset(f)
    buf = io.BytesIO()
    f.flavor = "woff2"
    f.save(buf)
    return f, base64.b64encode(buf.getvalue()).decode()


FONT = {
    "serif": make_font("PlayfairDisplay.ttf", {"wght": 400}),
    "sans": make_font("InstrumentSans.ttf", {"wght": 400, "wdth": 100}),
    "sans500": make_font("InstrumentSans.ttf", {"wght": 500, "wdth": 100}),
}
FACE = {"serif": ("DOS Serif", 400), "sans": ("DOS Sans", 400), "sans500": ("DOS Sans", 500)}
FALLBACK = {"serif": "'Playfair Display',Georgia,serif",
            "sans": "'Instrument Sans',-apple-system,'Segoe UI',sans-serif"}


def font_css(keys):
    out = []
    for k in keys:
        fam, wt = FACE[k]
        out.append(f"@font-face{{font-family:'{fam}';font-weight:{wt};"
                   f"src:url(data:font/woff2;base64,{FONT[k][1]}) format('woff2')}}")
    return "".join(out)


def measure(text, key, size, track=0.0):
    f = FONT[key][0]
    cmap, hmtx, upm = f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm
    w = sum(hmtx[cmap[ord(ch)]][0] if ord(ch) in cmap else upm * .5 for ch in text)
    return w / upm * size + track * size * len(text)


def wrap(text, key, size, width):
    lines, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if measure(trial, key, size) > width and cur:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    return lines + [cur]


def balanced(text, key, size, width):
    """Wrap into the fewest lines, then narrow the measure so lines come out even (no lone last word)."""
    n = len(wrap(text, key, size, width))
    lo, hi = width * 0.5, width
    for _ in range(24):
        mid = (lo + hi) / 2
        if len(wrap(text, key, size, mid)) > n:
            lo = mid
        else:
            hi = mid
    return wrap(text, key, size, hi)


def txt(x, y, s, key, size, color, anchor="start", track=0.0, extra=""):
    fam, wt = FACE[key]
    fb = FALLBACK["serif" if key == "serif" else "sans"]
    ls = f' letter-spacing="{track*size:.2f}"' if track else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="\'{fam}\',{fb}" font-weight="{wt}" font-size="{size}" '
            f'{paint(color)} text-anchor="{anchor}"{ls} {extra}>{escape(s)}</text>')


# ---------------------------------------------------------------- shared frame + motion
EASE = "cubic-bezier(.22,1,.36,1)"
BASE_CSS = (f"@keyframes up{{from{{opacity:0;transform:translateY(18px)}}to{{opacity:1;transform:none}}}}"
            f".u{{animation:up .7s {EASE} both}}"
            "@keyframes pulse{0%,100%{opacity:1}50%{opacity:.25}}.pulse{animation:pulse 2.4s ease-in-out infinite}")
MOTION_OFF = "*{animation:none!important}" if STATIC else "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"


def svg(name, theme, h, body, aria, fonts, css=""):
    T = THEMES[theme]
    frame = (f'<rect x=".5" y=".5" width="{W-1}" height="{h-1}" rx="6" {paint(T["bg"])} '
             f'{paint(T["frame"], "stroke")}/>')
    doc = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" role="img" '
           f'aria-label="{escape(aria)}"><title>{escape(aria)}</title>'
           f'<style>{font_css(fonts)}{BASE_CSS}{css}{MOTION_OFF}</style>{frame}{body}</svg>')
    (OUT / f"{name}-{theme}.svg").write_text(doc)


def g(delay, inner):
    return f'<g class="u" style="animation-delay:{delay:.2f}s">{inner}</g>'


PAD = 56
TRACK_WIDE = 0.1   # tracking-widest
TRACK = 0.025      # tracking-wide


def label(x, y, s, T, anchor="start", dot=False):
    out = ""
    if dot:
        out += f'<circle class="pulse" cx="{x+3.5}" cy="{y-4.5}" r="3.5" {paint(T["primary"])}/>'
        x += 16
    return out + txt(x, y, s, "sans500", 13, T["primary"], anchor, TRACK_WIDE)


# ---------------------------------------------------------------- hero
def hero(theme):
    T = THEMES[theme]
    b = []
    b.append(g(0, label(PAD, 70, HERO_LABEL, T, dot=True)
              + txt(W - PAD, 70, HERO_RIGHT, "sans", 13, T["text_muted"], "end", TRACK_WIDE)))
    b.append(g(.08, txt(PAD - 3, 162, NAME, "serif", 78, T["primary"])))
    b.append(g(.16, txt(PAD, 214, INTRO[0], "serif", 27, T["fg"])
               + txt(PAD, 250, INTRO[1], "serif", 27, T["fg"])))
    b.append(g(.24, f'<rect x="{PAD}" y="284" width="{W-2*PAD}" height="1" {paint(T["border"])}/>'))
    x, chips = PAD, []
    for s in BADGES:
        tw = measure(s, "sans500", 12, TRACK)
        chips.append(f'<rect x="{x}" y="306" width="{tw+16:.1f}" height="22" rx="2" {paint(T["secondary"])}/>'
                     + txt(x + 8, 321, s, "sans500", 12, T["fg"], track=TRACK))
        x += tw + 16 + 8
    b.append(g(.32, "".join(chips)))
    aria = (f"{NAME}. London, UK, open to remote. IT, data and development. "
            f"{' '.join(INTRO)} Areas: {', '.join(BADGES)}.")
    svg("hero", theme, 360, "".join(b), aria, ["serif", "sans", "sans500"])


# ---------------------------------------------------------------- skills
def skills(theme):
    T = THEMES[theme]
    b = [g(0, label(PAD, 64, "skills & capabilities", T))]
    y = 92
    inner_x = PAD + 16 + 40 + 24
    avail = W - PAD - 16 - inner_x
    n, cycle = len(SKILLS), 2.2 * len(SKILLS)
    css = []
    for i, (title, desc) in enumerate(SKILLS):
        lines = balanced(desc, "sans", 14, avail)
        rh = 50 + 21 * len(lines)
        delay = -(cycle - i * 2.2)
        share = 100 / n
        css.append(f"@keyframes h{i}{{0%,{share-1:.1f}%{{opacity:1}}{share:.1f}%,100%{{opacity:0}}}}"
                   f"@keyframes t{i}{{0%,{share-1:.1f}%{{fill:{T['primary'][0]}}}{share:.1f}%,100%{{fill:{T['fg'][0]}}}}}"
                   f".h{i}{{animation:h{i} {cycle:.1f}s linear {delay:.1f}s infinite}}"
                   f".t{i}{{animation:t{i} {cycle:.1f}s linear {delay:.1f}s infinite}}")
        row = [f'<rect class="h{i}" x="{PAD}" y="{y}" width="{W-2*PAD}" height="{rh}" opacity="0" {paint(T["surface"])}/>',
               f'<rect x="{PAD+16}" y="{y + rh/2 - 20:.1f}" width="40" height="40" rx="4" {paint(T["secondary"])} {paint(T["border"], "stroke")}/>',
               txt(PAD + 36, y + rh / 2 + 4.5, f"{i+1:02d}", "sans", 13, T["muted_fg"], "middle"),
               txt(inner_x, y + 30, title, "sans500", 16, T["fg"], extra=f'class="t{i}"')]
        for j, ln in enumerate(lines):
            row.append(txt(inner_x, y + 52 + j * 20, ln, "sans", 14, T["text2"]))
        row.append(f'<rect x="{PAD}" y="{y+rh-1}" width="{W-2*PAD}" height="1" {paint(T["border"])}/>')
        b.append(g(.08 * (i + 1), "".join(row)))
        y += rh
    h = y + 48
    aria = "Skills and capabilities. " + " ".join(f"{a}: {d}" for a, d in SKILLS)
    svg("skills", theme, h, "".join(b), aria, ["sans", "sans500"], "".join(css))


# ---------------------------------------------------------------- let's talk
def talk(theme):
    T = THEMES[theme]
    b = [g(0, label(PAD, 70, CTA_LABEL, T, dot=True)),
         g(.08, txt(PAD - 2, 146, CTA_HEAD, "serif", 64, T["primary"]))]
    lines = balanced(CTA_BODY, "serif", 21, W - 2 * PAD - 40)
    body = "".join(txt(PAD, 196 + i * 34, ln, "serif", 21, T["muted_fg"]) for i, ln in enumerate(lines))
    b.append(g(.16, body))
    by = 196 + len(lines) * 34 + 10
    bw = measure(CTA_BUTTON, "sans500", 14, TRACK) + 40
    btn = (f'<rect x="{PAD}" y="{by}" width="{bw:.1f}" height="40" rx="4" {paint(T["primary"])}/>'
           + txt(PAD + 20, by + 25, CTA_BUTTON, "sans500", 14, T["primary_fg"], track=TRACK)
           + txt(PAD + bw + 20, by + 25, CTA_META, "sans", 13, T["text_muted"], track=TRACK))
    b.append(g(.24, btn))
    h = by + 40 + 52
    aria = f"Open to opportunities. {CTA_HEAD} {CTA_BODY} Visit dariusatsu.com. Open to roles on-site in London, hybrid or remote."
    svg("talk", theme, h, "".join(b), aria, ["serif", "sans", "sans500"])


# ---------------------------------------------------------------- activity (public GitHub calendars)
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
QUIET_WEEKS = 4  # a gap this many weeks long or longer ends a run of activity


def sources():
    """Accounts whose public calendars are summed. Set CONTRIBUTION_SOURCES (comma-separated) to change it."""
    raw = os.environ.get("CONTRIBUTION_SOURCES", "").strip()
    return [u.strip() for u in raw.split(",") if u.strip()] or [GITHUB_USER]


def fetch_calendar(user):
    """Read one contribution calendar exactly as a signed-out visitor sees it. No token is used."""
    req = urllib.request.Request(f"https://github.com/users/{user}/contributions",
                                 headers={"User-Agent": "Mozilla/5.0 (profile-readme-builder)"})
    html = urllib.request.urlopen(req, timeout=30).read().decode()
    counts = {}
    for m in re.finditer(r'<tool-tip[^>]*for="(contribution-day-component-[\d-]+)"[^>]*>([^<]*)', html):
        n = re.match(r"\s*(\d+) contributions?", unescape(m.group(2)))
        counts[m.group(1)] = int(n.group(1)) if n else 0
    days = {}
    for m in re.finditer(r"<td\b[^>]*data-date=[^>]*>", html):
        tag = m.group(0)
        d = date.fromisoformat(re.search(r'data-date="([\d-]+)"', tag).group(1))
        days[d] = counts.get(re.search(r'id="([^"]+)"', tag).group(1), 0)
    if len(days) < 300:
        raise ValueError(f"only {len(days)} days parsed")
    return days


def fetch_contributions():
    """Sum the calendars day by day. Any failure aborts, so a partial total is never published."""
    total = {}
    for user in sources():
        for d, c in fetch_calendar(user).items():
            total[d] = total.get(d, 0) + c
    return sorted(total.items())


def fetch_repo_count():
    """Repositories owned across the accounts, private ones included, as a single number. Only the count is
    used; no repository names or details are read into the images. REPO_TOKENS holds one read-only token per
    account (comma-separated). Without it, the public repository counts of the source accounts are summed."""
    import json
    tokens = [t.strip() for t in os.environ.get("REPO_TOKENS", "").split(",") if t.strip()]
    def get(url, token=None):
        h = {"Accept": "application/vnd.github+json", "User-Agent": "profile-readme-builder"}
        if token:
            h["Authorization"] = f"Bearer {token}"
        return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=30))
    if not tokens:
        return sum(get(f"https://api.github.com/users/{u}")["public_repos"] for u in sources())
    ids = set()
    for token in tokens:
        page = 1
        while True:
            batch = get(f"https://api.github.com/user/repos?affiliation=owner&per_page=100&page={page}", token)
            ids.update(r["id"] for r in batch)
            if len(batch) < 100:
                break
            page += 1
    return len(ids)


def levels(days):
    """0-4 shading from quartiles of the non-zero days, as GitHub does for a single calendar."""
    nz = sorted(c for _, c in days if c)
    if not nz:
        return {d: 0 for d, _ in days}
    q = [nz[min(len(nz) - 1, int(len(nz) * f))] for f in (.25, .5, .75)]
    return {d: 0 if c == 0 else 1 + sum(c > t for t in q) for d, c in days}


def activity(theme, days, repos):
    T = THEMES[theme]
    last = days[-1][0]
    total = sum(c for _, c in days)
    active = sum(1 for _, c in days if c)
    best_day, best = max(days, key=lambda x: (x[1], x[0]))

    b = [g(0, label(PAD, 64, "activity", T)
           + txt(W - PAD, 64, "github contributions, last 12 months", "sans", 13, T["text_muted"], "end", TRACK_WIDE))]

    # One row: three figures on the left, the recent heatmap on the right.
    gy0 = 116                                  # top of the heatmap
    stats = [(f"{total:,}", "contributions"), (str(active), "active days"),
             (str(best), f"busiest day · {best_day.day} {MONTHS[best_day.month-1]}"), (str(repos), "repositories")]
    xs, x = [], PAD
    for num, cap in stats:
        xs.append(x)
        x += max(measure(num, "serif", 44), measure(cap, "sans", 12, TRACK)) + 44

    # Heatmap: as many recent weeks as fit. It is solid from the start of the current run of activity (the
    # first active week after the last quiet stretch of QUIET_WEEKS or more); every week before that is drawn
    # empty and fades out towards the left edge, so older activity and the dormancy are both hidden.
    lv = levels(days)
    shades = [T["secondary"]] + [(T["primary"][0], o) for o in (.3, .52, .76, 1)]
    avail = W - PAD - (x - 44 + 36)
    ncols = max(8, min(53, int((avail + 3) / 14.5)))
    pitch = min(16.0, (avail + 3) / ncols)
    cell = pitch - 3
    radius = cell * .34
    grid_first = last - timedelta(days=(last.weekday() + 1) % 7) - timedelta(weeks=ncols - 1)
    grid_first = max(grid_first, days[0][0] - timedelta(days=(days[0][0].weekday() + 1) % 7))
    ncols = (last - grid_first).days // 7 + 1

    mid = gy0 + (7 * pitch - 3) / 2           # figures sit centred against the heatmap
    st = [txt(sx, mid + 6, num, "serif", 44, T["primary"] if k == 0 else T["fg"])
          + txt(sx + 1, mid + 30, cap, "sans", 12, T["text_muted"], track=TRACK)
          for k, (sx, (num, cap)) in enumerate(zip(xs, stats))]
    b.append(g(.08, "".join(st)))
    gx0 = W - PAD - (ncols * pitch - 3)

    active_cols, col_month = set(), {}
    for d, cnt in days:
        if d >= grid_first:
            wk = (d - grid_first).days // 7
            col_month[wk] = (d.year, d.month)  # month of the column's last day
            if cnt:
                active_cols.add(wk)
    # Walk back from the newest active week until a gap of QUIET_WEEKS or more empty weeks.
    start = 0
    if active_cols:
        run = sorted(active_cols)
        start = run[-1]
        for a in reversed(run[:-1]):
            if start - a - 1 >= QUIET_WEEKS:
                break
            start = a

    cols = {}
    for d, cnt in days:
        if d < grid_first:
            continue
        wk, row = (d - grid_first).days // 7, (d.weekday() + 1) % 7
        shade = shades[lv[d]] if wk >= start else shades[0]
        cls = ' class="pulse"' if d == last and cnt else ""
        cols.setdefault(wk, []).append(f'<rect{cls} x="{gx0 + wk*pitch:.1f}" y="{gy0 + row*pitch:.1f}" '
                                       f'width="{cell:.1f}" height="{cell:.1f}" rx="{radius:.1f}" {paint(shade)}/>')

    def opacity(wk):
        return 1.0 if wk >= start else .45 * .62 ** (start - wk - 1)

    grid = []
    for wk, v in sorted(cols.items()):
        op = opacity(wk)
        inner = f'<g class="c" style="animation-delay:{.2 + wk * .02:.3f}s">{"".join(v)}</g>'
        grid.append(f'<g opacity="{op:.2f}">{inner}</g>' if op < 1 else inner)

    labels, seen, next_x = [], set(), -99
    for wk in sorted(cols):
        ym = col_month[wk]
        if ym in seen or wk < start or wk not in active_cols:   # label months by their active weeks only
            continue
        seen.add(ym)
        lx_, name, anchor = gx0 + wk * pitch, MONTHS[ym[1] - 1], "start"
        if lx_ + measure(name, "sans", 11) > W - PAD:
            lx_, anchor = W - PAD, "end"
        if lx_ >= next_x:                      # leave room for the previous label
            labels.append(txt(lx_, gy0 - 10, name, "sans", 11, T["text_muted"], anchor))
            next_x = lx_ + measure(name, "sans", 11) + 6
    b.append(g(.16, "".join(labels)) + "".join(grid))

    ly = gy0 + 7 * pitch + 34
    leg = [f'<rect x="{PAD}" y="{ly-22}" width="{W-2*PAD}" height="1" {paint(T["border"])}/>',
           txt(W - PAD, ly + 8, "more", "sans", 11, T["text_muted"], "end")]
    lx = W - PAD - measure("more", "sans", 11) - 8 - 5 * pitch + 3
    leg.append(txt(lx - 8, ly + 8, "less", "sans", 11, T["text_muted"], "end"))
    for k, sh in enumerate(shades):
        leg.append(f'<rect x="{lx + k*pitch:.1f}" y="{ly + 9 - cell:.1f}" width="{cell:.1f}" height="{cell:.1f}" rx="{radius:.1f}" {paint(sh)}/>')
    now = datetime.now(timezone.utc).date()
    leg.append(txt(PAD, ly + 8, f"updated {now.day} {MONTHS[now.month-1]} {now.year}", "sans", 11, T["text_muted"]))
    b.append(g(.3, "".join(leg)))

    css = "@keyframes fi{from{opacity:0}to{opacity:1}}.c{animation:fi .5s ease-out both}"
    aria = (f"GitHub activity for the last 12 months: {total} contributions over {active} active days. "
            f"Busiest day {best_day.isoformat()} with {best}. {repos} repositories. Heatmap of recent weeks, with quiet weeks faded.")
    svg("activity", theme, int(ly + 44), "".join(b), aria, ["serif", "sans", "sans500"], css)

try:
    DAYS = fetch_contributions()
except Exception as exc:  # keep the last good activity images rather than publishing a broken one
    # Only the error type is printed, so account names never reach the public run logs.
    print(f"activity: skipped, could not read a contribution calendar ({type(exc).__name__})", file=sys.stderr)
    DAYS = None
try:
    REPOS = fetch_repo_count()
except Exception as exc:  # e.g. an expired token: keep the last good images and fail the run so it is noticed
    print(f"activity: skipped, could not count repositories ({type(exc).__name__})", file=sys.stderr)
    REPOS = None

for th in THEMES:
    hero(th)
    skills(th)
    if DAYS and REPOS is not None:
        activity(th, DAYS, REPOS)
    talk(th)
print("\n".join(f"{p.name} {p.stat().st_size}" for p in sorted(OUT.iterdir())))
if DAYS is None or REPOS is None:
    sys.exit(1)
