"""Build the GitHub portfolio page (diagram-design editorial skin, set in Asap).

Usage: python3 build.py <data-dir> <out.html> [light|dark]

<data-dir> holds, per repository, the files written by fetch_data.sh:
<name>.repo.json, <name>.lang.json, <name>.extra.json and <name>.dates.
Editorial facts (groups, one-line descriptions, stacks) live in repos.json.
"""
import datetime as dt
import glob
import json
import math
import os
import sys
from collections import Counter

DATA, OUT = sys.argv[1], sys.argv[2]
THEME = sys.argv[3] if len(sys.argv) > 3 else "light"

PAPER, INK, MUTED, SOFT, ACCENT, LINK = "#f5f5f5", "#2d3142", "#4f5d75", "#5a6580", "#bf4520", "#2e5aa8"
ACCENT_TINT = "rgba(191,69,32,0.08)"
ON_FILL = "#fffffe"  # text on solid accent/link fills
SANS = MONO = "'Asap', sans-serif"  # closest free match to GE Inspira

MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July",
               "August", "September", "October", "November", "December"]
MON_ABBR = {f"{i + 1:02d}": n[:3] for i, n in enumerate(MONTH_NAMES)}
WORDS = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
         "sixteen seventeen eighteen nineteen twenty").split()


def words(n):
    return WORDS[n] if 0 <= n < len(WORDS) else f"{n:,}"


def month_name(key):  # "2026-07" -> "July 2026"
    return f"{MONTH_NAMES[int(key[5:7]) - 1]} {key[:4]}"


def month_short(key):  # "2026-07" -> "Jul 2026"
    return f"{MON_ABBR[key[5:7]]} {key[:4]}"


CFG = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "repos.json")))
FOCAL = CFG["focal"]
FOCAL_TITLE = CFG.get("focal_title", CFG["focal"])

# ---------------------------------------------------------------- load data
R = {}
for path in sorted(glob.glob(os.path.join(DATA, "*.repo.json"))):
    repo = json.load(open(path))
    base = path[: -len(".repo.json")]
    name = repo["name"]
    meta = next((v for k, v in CFG["repos"].items() if k.lower() == name.lower()), None)
    if meta is None:
        meta = dict(desc=(repo.get("description") or "New repository")[:38],
                    stack=repo.get("language") or "New", live=bool(repo.get("homepage")), sister=False)
    extra = json.load(open(base + ".extra.json"))
    langs = json.load(open(base + ".lang.json"))
    dates = [l.strip() for l in open(base + ".dates") if l.strip()]
    R[name] = dict(meta, public=not repo["private"], pushed=repo["pushed_at"], created=repo["created_at"],
                   commits=extra["commits"], prs=extra["prs"], release=extra["latest_release"],
                   releases=extra["releases"], first=min(dates) if dates else repo["created_at"],
                   langs=langs, months=Counter(d[:7] for d in dates))
if FOCAL not in R:
    FOCAL = FOCAL_TITLE = max(R, key=lambda n: R[n]["commits"])

# Groups from the config, keeping only repos that still exist; new repos join default_group.
GROUPS = []
placed = set()
for g in CFG["groups"]:
    names = [n for c in g["repos"] for n in R if n.lower() == c.lower()]
    placed.update(names)
    GROUPS.append([g["tag"], g["name"], g["sub"], names])
for n in sorted(set(R) - placed, key=lambda n: -R[n]["commits"]):
    next(g for g in GROUPS if g[0] == CFG["default_group"])[3].append(n)
GROUPS = [tuple(g) for g in GROUPS if g[3]]

# Heatmap window: the last eight calendar months, ending this month.
TODAY = dt.datetime.now(dt.timezone.utc).date()
MONTHS = []
y, m = TODAY.year, TODAY.month
for _ in range(8):
    MONTHS.insert(0, f"{y}-{m:02d}")
    y, m = (y, m - 1) if m > 1 else (y - 1, 12)
MONTH_LABELS = [MON_ABBR[k[5:]].upper() for k in MONTHS]

TOTAL_C = sum(r["commits"] for r in R.values())
TOTAL_PR = sum(r["prs"] for r in R.values())
TOTAL_REL = sum(r["releases"] for r in R.values())
N_PUBLIC = sum(r["public"] for r in R.values())
N_LIVE = sum(r["live"] for r in R.values())
MONTH_TOT = [sum(r["months"].get(m, 0) for r in R.values()) for m in MONTHS]
ALL_MONTHS = sorted({k for r in R.values() for k, v in r["months"].items() if v})
MAX_C = max(r["commits"] for r in R.values())
TODAY_STR = f"{TODAY.day} {MON_ABBR[f'{TODAY.month:02d}']} {TODAY.year}"


def fmt(n):
    return f"{n:,}"


def short_date(iso):
    return f"{MON_ABBR[iso[5:7]]} {int(iso[8:10])}"


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Svg:
    def __init__(self):
        self.parts = []

    def add(self, s):
        self.parts.append(s)

    def text(self, x, y, s, size, fill=INK, family=SANS, weight=None, anchor="start", extra=""):
        w = f' font-weight="{weight}"' if weight else ""
        size = round(size * 1.1, 1)  # Asap sets smaller than Geist; keep labels legible
        self.add(f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" font-family="{family}"{w} text-anchor="{anchor}"{extra}>{esc(s)}</text>')

    def tag(self, x, y, w, label, stroke, color, fill="transparent"):
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="12" rx="2" fill="{fill}" stroke="{stroke}" stroke-width="0.8"/>')
        self.text(x + w / 2, y + 9, label, 7, color, MONO, anchor="middle", extra=' letter-spacing="0.08em"')

    def body(self, indent="        "):
        return ("\n" + indent).join(self.parts)


# ============================================================ FIG 1 · map
W1 = 1280
GW, GAP = 276, 32
X0 = (W1 - (4 * GW + 3 * GAP)) // 2  # 40
ROOT_W, ROOT_H, ROOT_Y = 280, 64, 40
ROOT_X = (W1 - ROOT_W) // 2
BUS_Y = ROOT_Y + ROOT_H + 32
GROUP_Y = BUS_Y + 32
HEAD_H, ROW_H = 72, 72
max_rows = max(len(g[3]) for g in GROUPS)
LEG1_Y = GROUP_Y + HEAD_H + ROW_H * max_rows + 8 + 40
H1 = LEG1_Y + 60

s = Svg()
centers = [X0 + i * (GW + GAP) + GW // 2 for i in range(4)]
mid = W1 // 2
s.add(f'<path d="M {mid} {ROOT_Y + ROOT_H} L {mid} {BUS_Y}" fill="none" stroke="{MUTED}" stroke-width="1"/>')
l, r = centers[0], centers[3]
s.add(f'<path d="M {mid} {BUS_Y} L {l + 8} {BUS_Y} Q {l} {BUS_Y} {l} {BUS_Y + 8} L {l} {GROUP_Y}" fill="none" stroke="{MUTED}" stroke-width="1"/>')
s.add(f'<path d="M {mid} {BUS_Y} L {r - 8} {BUS_Y} Q {r} {BUS_Y} {r} {BUS_Y + 8} L {r} {GROUP_Y}" fill="none" stroke="{MUTED}" stroke-width="1"/>')
for c in centers[1:3]:
    s.add(f'<path d="M {c} {BUS_Y} L {c} {GROUP_Y}" fill="none" stroke="{MUTED}" stroke-width="1"/>')

# Root
s.add(f'<rect x="{ROOT_X}" y="{ROOT_Y}" width="{ROOT_W}" height="{ROOT_H}" rx="6" fill="{PAPER}"/>')
s.add(f'<rect x="{ROOT_X}" y="{ROOT_Y}" width="{ROOT_W}" height="{ROOT_H}" rx="6" fill="#ffffff" stroke="{INK}" stroke-width="1.2"/>')
s.tag(ROOT_X + 8, ROOT_Y + 8, 44, "GITHUB", "rgba(45,49,66,0.40)", INK)
s.text(mid, ROOT_Y + 30, "@vijaybpanangi", 12, INK, SANS, 600, "middle")
s.text(mid, ROOT_Y + 44, "Vijay Panangipally · Toronto", 9, MUTED, MONO, anchor="middle")
s.text(mid, ROOT_Y + 56, f"{len(R)} repos · {fmt(TOTAL_C)} commits · {fmt(TOTAL_PR)} PRs", 9, MUTED, MONO, anchor="middle")

BAR_W = 72
for gi, (gtag, gname, gsub, names) in enumerate(GROUPS):
    x, y = X0 + gi * (GW + GAP), GROUP_Y
    h = HEAD_H + ROW_H * len(names) + 8
    gc = sum(R[n]["commits"] for n in names)
    s.add(f'<g id="group-{gtag.lower()}">')
    s.add(f'<rect x="{x}" y="{y}" width="{GW}" height="{h}" rx="6" fill="{PAPER}"/>')
    s.add(f'<rect x="{x}" y="{y}" width="{GW}" height="{h}" rx="6" fill="#ffffff" stroke="{INK}" stroke-width="1"/>')
    s.tag(x + 16, y + 12, 32, gtag, "rgba(45,49,66,0.40)", INK)
    s.text(x + GW - 16, y + 21, f"{len(names)} REPOS", 7, MUTED, MONO, anchor="end", extra=' letter-spacing="0.14em"')
    s.text(x + 16, y + 44, gname, 12, INK, SANS, 600)
    s.text(x + GW - 16, y + 44, f"{fmt(gc)} commits", 9, INK, MONO, anchor="end")
    s.text(x + 16, y + 58, gsub, 9, MUTED, MONO)
    s.text(x + GW - 16, y + 58, f"{gc / TOTAL_C:.0%} of all work", 9, MUTED, MONO, anchor="end")
    s.add(f'<line x1="{x + 16}" y1="{y + HEAD_H}" x2="{x + GW - 16}" y2="{y + HEAD_H}" stroke="rgba(45,49,66,0.25)" stroke-width="0.8"/>')
    for ri, n in enumerate(names):
        d = R[n]
        ry = y + HEAD_H + ri * ROW_H
        focal = n == FOCAL
        if ri > 0:
            s.add(f'<line x1="{x + 16}" y1="{ry}" x2="{x + GW - 16}" y2="{ry}" stroke="rgba(45,49,66,0.10)" stroke-width="0.8"/>')
        if focal:
            s.add(f'<rect x="{x + 6}" y="{ry + 4}" width="{GW - 12}" height="{ROW_H - 8}" rx="4" fill="{ACCENT_TINT}" stroke="{ACCENT}" stroke-width="1"/>')
        if d["sister"]:
            s.add(f'<circle cx="{x + 10}" cy="{ry + 14}" r="2.5" fill="{LINK}"/>')
        s.text(x + 16, ry + 18, n, 12, ACCENT if focal else INK, SANS, 600)
        vx = x + GW - 16 - 44
        if d["public"]:
            s.tag(vx, ry + 8, 44, "PUBLIC", "rgba(46,90,168,0.60)", LINK)
        else:
            s.tag(vx, ry + 8, 44, "PRIVATE", "rgba(79,93,117,0.40)", MUTED)
        if d["live"]:
            s.tag(vx - 4 - 32, ry + 8, 32, "LIVE", LINK, ON_FILL, fill=LINK)
        s.text(x + 16, ry + 32, d["desc"], 9, MUTED, MONO)
        s.text(x + 16, ry + 46, d["stack"], 9, SOFT, SANS)
        if d["release"]:
            s.text(x + GW - 16, ry + 46, d["release"].replace("trackyourapp-", ""), 8, MUTED, MONO, anchor="end")
        bw = max(2, round(math.sqrt(d["commits"] / MAX_C) * BAR_W))
        s.add(f'<rect x="{x + 16}" y="{ry + 56}" width="{BAR_W}" height="4" rx="2" fill="rgba(45,49,66,0.08)"/>')
        s.add(f'<rect x="{x + 16}" y="{ry + 56}" width="{bw}" height="4" rx="2" fill="{ACCENT if focal else INK}" fill-opacity="{1 if focal else 0.7}"/>')
        s.text(x + 16 + BAR_W + 8, ry + 61, f"{fmt(d['commits'])} commits · {fmt(d['prs'])} PRs", 8, MUTED, MONO)
        s.text(x + GW - 16, ry + 61, short_date(d["pushed"]), 8, MUTED, MONO, anchor="end")
    s.add("</g>")

# Legend 1
ly = LEG1_Y
s.add(f'<line x1="40" y1="{ly}" x2="{W1 - 40}" y2="{ly}" stroke="rgba(45,49,66,0.10)" stroke-width="0.8"/>')
s.text(40, ly + 16, "LEGEND", 8, MUTED, MONO, extra=' letter-spacing="0.18em"')
ky = ly + 32
s.add(f'<rect x="40" y="{ky}" width="14" height="10" rx="2" fill="{ACCENT_TINT}" stroke="{ACCENT}" stroke-width="1"/>')
s.text(60, ky + 8, "Flagship product", 8.5, MUTED)
s.tag(164, ky - 1, 32, "LIVE", LINK, ON_FILL, fill=LINK)
s.text(202, ky + 8, "Serving a public domain", 8.5, MUTED)
s.tag(332, ky - 1, 40, "PUBLIC", "rgba(46,90,168,0.60)", LINK)
s.tag(376, ky - 1, 44, "PRIVATE", "rgba(79,93,117,0.40)", MUTED)
s.text(426, ky + 8, "Visibility", 8.5, MUTED)
s.add(f'<circle cx="492" cy="{ky + 5}" r="2.5" fill="{LINK}"/>')
s.text(500, ky + 8, "Sister site (family of four)", 8.5, MUTED)
s.add(f'<rect x="644" y="{ky + 3}" width="40" height="4" rx="2" fill="{INK}" fill-opacity="0.7"/>')
s.text(690, ky + 8, "Commits (√ scale)", 8.5, MUTED)
s.text(W1 - 40, ky + 8, "Right column: latest release, last push date.", 8.5, MUTED, anchor="end", extra=' font-style="italic"')
FIG1 = s.body()

# ============================================================ FIG 2 · heatmap
W2 = 1280
ORDER = sorted(R, key=lambda n: R[n]["first"])
GROUP_OF = {n: g[0] for g in GROUPS for n in g[3]}
LABEL_X = 220
CELL_X0, CW, CH, CG = 232, 100, 24, 4
SPARK_TOP, SPARK_H = 40, 56
MLABEL_Y = SPARK_TOP + SPARK_H + 20
CELL_Y0 = MLABEL_Y + 12
TOT_X = CELL_X0 + 8 * (CW + CG) + 24  # bar column
TOT_W = 108
FOCAL_CELL = (FOCAL, max(MONTHS, key=lambda m: R[FOCAL]["months"].get(m, 0)))
nonfocal_vals = [R[n]["months"].get(m, 0) for n in R for m in MONTHS if (n, m) != FOCAL_CELL]
VMAX = max(nonfocal_vals)
VMIN = min(v for v in nonfocal_vals if v > 0)
grid_bottom = CELL_Y0 + len(ORDER) * (CH + CG) - CG
LEG2_Y = grid_bottom + 32
H2 = LEG2_Y + 60

h = Svg()
# Monthly totals sparkline bars
mt_max = max(MONTH_TOT)
for i, (m, t) in enumerate(zip(MONTHS, MONTH_TOT)):
    cx = CELL_X0 + i * (CW + CG)
    bh = max(2, round(t / mt_max * (SPARK_H - 16)))
    peak = t == mt_max
    h.add(f'<rect x="{cx + 24}" y="{SPARK_TOP + SPARK_H - bh}" width="{CW - 48}" height="{bh}" rx="2" fill="{INK}" fill-opacity="{0.62 if peak else 0.22}"/>')
    h.text(cx + CW / 2, SPARK_TOP + SPARK_H - bh - 4, fmt(t), 8, INK if peak else MUTED, MONO, anchor="middle")
    h.text(cx + CW / 2, MLABEL_Y, MONTH_LABELS[i], 9, INK, MONO, 500, "middle", extra=' letter-spacing="0.14em"')
h.text(LABEL_X, SPARK_TOP + SPARK_H - 2, "COMMITS / MONTH", 7, MUTED, MONO, anchor="end", extra=' letter-spacing="0.14em"')
h.add(f'<line x1="{CELL_X0}" y1="{SPARK_TOP + SPARK_H}" x2="{CELL_X0 + 8 * (CW + CG) - CG}" y2="{SPARK_TOP + SPARK_H}" stroke="rgba(45,49,66,0.25)" stroke-width="0.8"/>')
h.text(TOT_X, MLABEL_Y, "TOTAL", 9, INK, MONO, 500, extra=' letter-spacing="0.14em"')

for ri, n in enumerate(ORDER):
    d = R[n]
    y = CELL_Y0 + ri * (CH + CG)
    h.text(48, y + 16, GROUP_OF[n], 7, MUTED, MONO, extra=' letter-spacing="0.14em"')
    h.text(LABEL_X, y + 16, n, 11, ACCENT if n == FOCAL else INK, SANS, 600, "end")
    for ci, m in enumerate(MONTHS):
        v = d["months"].get(m, 0)
        x = CELL_X0 + ci * (CW + CG)
        h.add(f'<rect x="{x}" y="{y}" width="{CW}" height="{CH}" rx="2" fill="{PAPER}"/>')
        if (n, m) == FOCAL_CELL:
            h.add(f'<rect data-row="{n}" data-col="{m}" data-value="{v}" data-focal="true" x="{x}" y="{y}" width="{CW}" height="{CH}" rx="2" fill="{ACCENT}" fill-opacity="0.85" stroke="{ACCENT}" stroke-width="1.2"/>')
            h.text(x + CW / 2, y + 16, fmt(v), 9, ON_FILL, MONO, 600, "middle")
            continue
        if v == 0:
            h.add(f'<rect data-row="{n}" data-col="{m}" data-value="0" x="{x}" y="{y}" width="{CW}" height="{CH}" rx="2" fill="rgba(45,49,66,0.025)"/>')
            continue
        op = max(0.06, math.sqrt(v / VMAX) * 0.65)
        h.add(f'<rect data-row="{n}" data-col="{m}" data-value="{v}" x="{x}" y="{y}" width="{CW}" height="{CH}" rx="2" fill="rgba(45,49,66,{op:.3f})"/>')
        h.text(x + CW / 2, y + 16, fmt(v), 9, PAPER if op >= 0.40 else INK, MONO, anchor="middle")
    bw = max(2, round(d["commits"] / MAX_C * TOT_W))
    h.add(f'<rect x="{TOT_X}" y="{y + 8}" width="{bw}" height="8" rx="2" fill="{ACCENT if n == FOCAL else INK}" fill-opacity="{0.85 if n == FOCAL else 0.55}"/>')
    h.text(TOT_X + bw + 6, y + 16, fmt(d["commits"]), 9, INK, MONO)

ly = LEG2_Y
h.add(f'<line x1="40" y1="{ly}" x2="{W2 - 40}" y2="{ly}" stroke="rgba(45,49,66,0.10)" stroke-width="0.8"/>')
h.text(40, ly + 16, "LEGEND", 8, MUTED, MONO, extra=' letter-spacing="0.18em"')
ky = ly + 32
h.text(40, ky + 8, "LOW", 7, MUTED, MONO, extra=' letter-spacing="0.14em"')
for i, op in enumerate([0.06, 0.18, 0.32, 0.48, 0.65]):
    h.add(f'<rect x="{64 + i * 22}" y="{ky}" width="18" height="10" rx="2" fill="rgba(45,49,66,{op})"/>')
h.text(176, ky + 8, "HIGH", 7, MUTED, MONO, extra=' letter-spacing="0.14em"')
h.add(f'<rect x="220" y="{ky}" width="18" height="10" rx="2" fill="{ACCENT}" fill-opacity="0.85"/>')
h.text(244, ky + 8, f"Peak cell: {FOCAL}, {month_name(FOCAL_CELL[1])} · {fmt(R[FOCAL]['months'].get(FOCAL_CELL[1], 0))} commits", 8.5, MUTED)
h.text(W2 - 40, ky + 8, f"Ramp: √ scale, {VMIN}–{VMAX} commits (peak cell excluded). Rows ordered by first commit. Totals are all-time, default branch only.", 8.5, MUTED, anchor="end", extra=' font-style="italic"')
FIG2 = h.body()

# ============================================================ cards
lang_count = Counter(l for r in R.values() for l in r["langs"])
no_code = [n for n, r in R.items() if not r["langs"]]
lang_rows = "\n".join(
    f'<div class="lbar"><span class="lname">{l}</span><span class="ltrack"><span style="width:{c / len(R) * 100:.1f}%"></span></span><span class="lval">{c}</span></div>'
    for l, c in lang_count.most_common())
rel_sorted = sorted((r for r in R.items() if r[1]["releases"]), key=lambda kv: -kv[1]["releases"])
rel_max = rel_sorted[0][1]["releases"]
rel_rows = "\n".join(
    f'<div class="lbar"><span class="lname">{n}</span><span class="ltrack"><span class="{"hot" if n == FOCAL else ""}" style="width:{max(2, d["releases"] / rel_max * 100):.1f}%"></span></span><span class="lval">{d["releases"]}</span></div>'
    for n, d in rel_sorted)
peak_i = MONTH_TOT.index(max(MONTH_TOT))
busiest_repo = max(R, key=lambda n: R[n]["months"].get(MONTHS[peak_i], 0))
EMPTY = dict(commits=0, prs=0, releases=0, release="", months=Counter())
ty = R[FOCAL]
active_months = len(ALL_MONTHS)

html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>vijaybpanangi · GitHub portfolio</title>
  <meta name="description" content="{words(len(R)).title()} repositories, one builder: a map of every project on the vijaybpanangi GitHub account, with {words(active_months)} months of commit history.">
  <meta name="color-scheme" content="__SCHEME__">
  <meta name="theme-color" content="#f5f5f5">
  <link href="https://fonts.googleapis.com/css2?family=Asap:ital,wght@0,300..700;1,300..700&display=swap" rel="stylesheet">
  <style>
    *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
    :root {{
      --color-paper: #f5f5f5; --color-paper-2: #ececec; --color-ink: #2d3142; --color-muted: #4f5d75;
      --color-soft: #5a6580; --color-rule: rgba(45,49,66,0.12); --color-accent: #bf4520;
      --color-accent-tint: rgba(191,69,32,0.08); --color-link: #2e5aa8;
      --font-sans: 'Asap', system-ui, sans-serif; --font-serif: 'Asap', system-ui, sans-serif;
      --font-mono: 'Asap', system-ui, sans-serif;
    }}
    body {{ font-variant-numeric: tabular-nums; font-family: var(--font-sans); background: var(--color-paper); color: var(--color-ink); padding: 3.5rem 2rem 3rem; }}
    .container {{ max-width: 1280px; margin: 0 auto; }}
    .eyebrow {{ font-family: var(--font-mono); font-size: 0.66rem; font-weight: 500; letter-spacing: 0.18em; text-transform: uppercase; color: var(--color-muted); }}
    .header {{ display: grid; grid-template-columns: 1.4fr 1fr; gap: 2.5rem; align-items: end; margin-bottom: 2.25rem; }}
    .header .eyebrow {{ margin-bottom: 0.9rem; }}
    h1 {{ font-family: var(--font-serif); font-weight: 600; font-size: clamp(2.1rem, 3.2vw + 1rem, 3.4rem); letter-spacing: -0.02em; line-height: 1.02; }}
    h1 em {{ font-style: italic; font-weight: 500; color: var(--color-accent); }}
    .subtitle {{ font-size: 0.98rem; line-height: 1.6; color: var(--color-muted); max-width: 46ch; }}
    .subtitle strong {{ color: var(--color-ink); font-weight: 600; }}
    .kpis {{ display: grid; grid-template-columns: repeat(6, 1fr); border-top: 1px solid var(--color-ink); border-bottom: 1px solid var(--color-rule); margin-bottom: 3rem; }}
    .kpi {{ padding: 1.1rem 1.1rem 1.2rem; border-left: 1px solid var(--color-rule); }}
    .kpi:first-child {{ border-left: none; padding-left: 0; }}
    .kpi .num {{ font-family: var(--font-serif); font-weight: 500; font-size: 2.5rem; line-height: 1; letter-spacing: -0.02em; margin: 0.55rem 0 0.4rem; }}
    .kpi .num.accent {{ color: var(--color-accent); }}
    .kpi .note {{ font-family: var(--font-mono); font-size: 0.68rem; color: var(--color-soft); }}
    .figure {{ margin-bottom: 3.25rem; }}
    .fig-head {{ display: flex; justify-content: space-between; align-items: baseline; gap: 2rem; border-bottom: 1px solid var(--color-rule); padding-bottom: 0.75rem; margin-bottom: 0.5rem; }}
    .fig-head h2 {{ font-family: var(--font-serif); font-weight: 600; font-size: 1.6rem; letter-spacing: -0.015em; }}
    .fig-head h2 .fig-no {{ font-family: var(--font-mono); font-size: 0.66rem; letter-spacing: 0.18em; color: var(--color-muted); vertical-align: middle; margin-right: 0.75rem; }}
    .fig-head p {{ font-family: var(--font-serif); font-style: italic; color: var(--color-muted); font-size: 1.02rem; max-width: 56ch; text-align: right; }}
    .diagram-container {{ width: 100%; overflow-x: auto; }}
    svg.diagram {{ width: 100%; min-width: 1280px; display: block; }}
    @media print {{ .diagram-container {{ overflow-x: visible; }} svg.diagram {{ min-width: 0; }} }}
    .cards {{ display: grid; grid-template-columns: 1.25fr 1fr 0.9fr; gap: 1rem; }}
    .cards.two {{ grid-template-columns: 0.9fr 1.35fr; margin-top: 1rem; }}
    .card {{ background: #ffffff; border: 1px solid var(--color-rule); border-radius: 6px; padding: 1.25rem 1.35rem; }}
    .card.focal {{ border-color: var(--color-accent); border-left: 3px solid var(--color-accent); }}
    .card .eyebrow {{ margin-bottom: 0.6rem; }}
    .card-header {{ display: flex; align-items: center; gap: 0.6rem; margin-bottom: 0.9rem; padding-bottom: 0.85rem; border-bottom: 1px solid rgba(45,49,66,0.08); }}
    .card-dot {{ width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0; }}
    .card-dot.coral {{ background: var(--color-accent); }} .card-dot.ink {{ background: var(--color-ink); }}
    .card-dot.link {{ background: var(--color-link); }} .card-dot.muted {{ background: var(--color-muted); }}
    .card h3 {{ font-size: 0.9rem; font-weight: 600; letter-spacing: -0.005em; }}
    .card ul {{ list-style: none; color: var(--color-muted); font-size: 0.82rem; line-height: 1.55; }}
    .card li {{ margin-bottom: 0.35rem; padding-left: 0.9rem; position: relative; }}
    .card li::before {{ content: '—'; position: absolute; left: 0; color: rgba(45,49,66,0.25); font-size: 0.75rem; }}
    .card li b {{ color: var(--color-ink); font-weight: 600; }}
    .stats {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 0.5rem; margin-bottom: 1rem; }}
    .stats div {{ border-left: 1px solid var(--color-rule); padding-left: 0.6rem; }}
    .stats div:first-child {{ border-left: none; padding-left: 0; }}
    .stats .n {{ font-family: var(--font-serif); font-weight: 500; font-size: 1.6rem; line-height: 1.05; color: var(--color-accent); }}
    .stats .l {{ font-family: var(--font-mono); font-size: 0.62rem; letter-spacing: 0.12em; text-transform: uppercase; color: var(--color-muted); }}
    .lbar {{ display: grid; grid-template-columns: 7.5rem 1fr 2rem; align-items: center; gap: 0.6rem; margin-bottom: 0.42rem; font-size: 0.78rem; }}
    .lname {{ font-family: var(--font-mono); color: var(--color-ink); font-size: 0.72rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
    .ltrack {{ height: 6px; background: rgba(45,49,66,0.07); border-radius: 3px; overflow: hidden; }}
    .ltrack span {{ display: block; height: 100%; background: rgba(45,49,66,0.62); border-radius: 3px; }}
    .ltrack span.hot {{ background: var(--color-accent); }}
    .lval {{ font-family: var(--font-mono); font-size: 0.72rem; color: var(--color-muted); text-align: right; }}
    .card .foot {{ font-family: var(--font-mono); font-size: 0.66rem; color: var(--color-soft); margin-top: 0.8rem; }}
    .family {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 0.6rem; }}
    .family div {{ border: 1px solid var(--color-rule); border-radius: 4px; padding: 0.7rem 0.75rem; }}
    .family .d {{ font-family: var(--font-mono); font-size: 0.72rem; color: var(--color-link); margin-bottom: 0.3rem; }}
    .family .t {{ font-size: 0.76rem; color: var(--color-muted); line-height: 1.45; }}
    .theme-link {{ margin-left: 1rem; color: var(--color-link); text-decoration: none; border: 1px solid var(--color-rule); border-radius: 3px; padding: 0.15rem 0.45rem; }}
    .theme-link:hover {{ border-color: var(--color-link); }}
    .footer {{ margin-top: 2.5rem; padding-top: 1.25rem; border-top: 1px solid rgba(45,49,66,0.10); font-family: var(--font-mono); font-size: 0.7rem; letter-spacing: 0.04em; color: var(--color-soft); display: flex; justify-content: space-between; flex-wrap: wrap; gap: 0.5rem; }}
    @media (max-width: 900px) {{
      .header, .cards, .cards.two {{ grid-template-columns: 1fr; }}
      .kpis {{ grid-template-columns: repeat(3, 1fr); }}
      .kpi:nth-child(4) {{ border-left: none; padding-left: 0; }}
      .fig-head {{ flex-direction: column; }} .fig-head p {{ text-align: left; }}
    }}
  </style>
</head>
<body>
<div class="container">

  <header class="header">
    <div>
      <p class="eyebrow">GitHub portfolio · @vijaybpanangi · as of {TODAY_STR} <a class="theme-link" href="__OTHER_HREF__">__OTHER_LABEL__</a></p>
      <h1>{words(len(R)).title()} repositories,<br><em>one builder.</em></h1>
    </div>
    <p class="subtitle">Everything on the account, grouped by what it's for: <strong>{words(N_LIVE)} live websites</strong>, a small <strong>education and publishing business</strong>, products <strong>in development</strong>, and the <strong>career</strong> repos behind them, with {words(active_months)} months of commit history.</p>
  </header>

  <section class="kpis" aria-label="Headline numbers">
    <div class="kpi"><p class="eyebrow">Repositories</p><p class="num">{len(R)}</p><p class="note">{N_PUBLIC} public · {len(R) - N_PUBLIC} private</p></div>
    <div class="kpi"><p class="eyebrow">Commits</p><p class="num">{fmt(TOTAL_C)}</p><p class="note">default branches</p></div>
    <div class="kpi"><p class="eyebrow">Pull requests</p><p class="num">{fmt(TOTAL_PR)}</p><p class="note">opened, all states</p></div>
    <div class="kpi"><p class="eyebrow">Releases</p><p class="num">{TOTAL_REL}</p><p class="note">across {len(rel_sorted)} repos</p></div>
    <div class="kpi"><p class="eyebrow">Live sites</p><p class="num accent">{N_LIVE}</p><p class="note">all on Cloudflare</p></div>
    <div class="kpi"><p class="eyebrow">Active months</p><p class="num">{active_months}</p><p class="note">{month_short(ALL_MONTHS[0])} → {month_short(ALL_MONTHS[-1])}</p></div>
  </section>

  <section class="figure">
    <div class="fig-head">
      <h2><span class="fig-no">FIG. 1</span>The portfolio map</h2>
      <p>{words(len(GROUPS)).title()} groups, {words(len(R))} repos. {FOCAL_TITLE} alone carries {R[FOCAL]['commits'] / TOTAL_C:.0%} of every commit on the account.</p>
    </div>
    <div class="diagram-container">
      <svg class="diagram" viewBox="0 0 {W1} {H1}" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="portfolio-map-title portfolio-map-desc">
        <title id="portfolio-map-title">vijaybpanangi's GitHub portfolio map</title>
        <desc id="portfolio-map-desc">All 13 repositories on the vijaybpanangi account in four groups (live websites, Ezzi Clarity, in development, career and profile), each with its purpose, stack, visibility, commit and pull request counts, latest release and last push date.</desc>
        <rect width="100%" height="100%" fill="{PAPER}"/>
        {FIG1}
      </svg>
    </div>
  </section>

  <section class="figure">
    <div class="fig-head">
      <h2><span class="fig-no">FIG. 2</span>Where the commits went</h2>
      <p>Each repo has a burst of work, then it ships. Over the last eight months, {month_name(MONTHS[peak_i])} was the busiest, with {fmt(MONTH_TOT[peak_i])} commits; {busiest_repo} made {fmt(R[busiest_repo]['months'].get(MONTHS[peak_i], 0))} of them.</p>
    </div>
    <div class="diagram-container">
      <svg class="diagram" viewBox="0 0 {W2} {H2}" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="commit-heatmap-title commit-heatmap-desc">
        <title id="commit-heatmap-title">Commits per repository, last eight months</title>
        <desc id="commit-heatmap-desc">Heatmap of commits on each of the {len(R)} repositories for each month from {month_name(MONTHS[0])} to {month_name(MONTHS[-1])}, with monthly totals above and all-time repository totals to the right.</desc>
        <rect width="100%" height="100%" fill="{PAPER}"/>
        {FIG2}
      </svg>
    </div>
  </section>

  <section class="figure">
    <div class="fig-head">
      <h2><span class="fig-no">FIG. 3</span>The details</h2>
      <p>The flagship, what ships most often, and the languages underneath.</p>
    </div>
    <div class="cards">
      <div class="card focal">
        <p class="eyebrow">Flagship</p>
        <div class="card-header"><span class="card-dot coral"></span><h3>Track Your App · trackyourapp.ca</h3></div>
        <div class="stats">
          <div><p class="n">{fmt(ty['commits'])}</p><p class="l">commits</p></div>
          <div><p class="n">{ty['prs']}</p><p class="l">pull requests</p></div>
          <div><p class="n">{ty['releases']}</p><p class="l">releases</p></div>
          <div><p class="n">7</p><p class="l">locales</p></div>
        </div>
        <ul>
          <li>Turns the community's <b>IRCC PR Master Tracker</b> spreadsheet into a filterable tracker with stage-by-stage timings.</li>
          <li><b>Next.js 16</b> on Cloudflare Workers, <b>D1</b> mirrored from the Google Sheet hourly, Auth.js with Google and Apple.</li>
          <li>CRS calculator, Draw Watch alerts, processing times, seven-language guides, plus a native <b>SwiftUI</b> iOS app.</li>
        </ul>
        <p class="foot">latest {ty['release'].replace('trackyourapp-', '')} · last push {short_date(ty['pushed'])}</p>
      </div>
      <div class="card">
        <p class="eyebrow">Shipping rhythm</p>
        <div class="card-header"><span class="card-dot ink"></span><h3>Releases per repo</h3></div>
        {rel_rows}
        <p class="foot">{TOTAL_REL} tagged releases · {len(R) - len(rel_sorted)} repos ship without tags</p>
      </div>
      <div class="card">
        <p class="eyebrow">Under the hood</p>
        <div class="card-header"><span class="card-dot muted"></span><h3>Languages, by repos using them</h3></div>
        {lang_rows}
        <p class="foot">{len(no_code)} repos are docs only (Markdown)</p>
      </div>
    </div>
    <div class="cards two">
      <div class="card">
        <p class="eyebrow">Record pace</p>
        <div class="card-header"><span class="card-dot ink"></span><h3>How fast things got built</h3></div>
        <ul>
          <li><b>canadiantobe</b>: first build in 21 days: 440+ commits, 548 tests, 60 pages.</li>
          <li><b>trackyourapp</b>: {fmt(R.get('trackyourapp', EMPTY)['months'].get('2026-06', 0) + R.get('trackyourapp', EMPTY)['months'].get('2026-07', 0))} commits in June and July 2026 alone.</li>
          <li><b>ezzi-clarity-os</b>: {R.get('ezzi-clarity-os', EMPTY)['months'].get('2026-08', 0)} commits in August 2026 stood up the whole operating system.</li>
          <li><b>helpnearby</b>: first commit 30 Nov, launched 6 Dec, now at {R.get('helpnearby', EMPTY)['release']}.</li>
        </ul>
      </div>
      <div class="card">
        <p class="eyebrow">The family</p>
        <div class="card-header"><span class="card-dot link"></span><h3>Four sister sites, one owner</h3></div>
        <div class="family">
          <div><p class="d">trackyourapp.ca</p><p class="t">Free community tracker for immigration applicants</p></div>
          <div><p class="d">ezziclarity.ca</p><p class="t">Educational consulting for students and employers</p></div>
          <div><p class="d">canadiantobe.ca</p><p class="t">Canadian culture and belonging, with a sticker store</p></div>
          <div><p class="d">helpnearby.ca</p><p class="t">Everyday help near you, in English and French</p></div>
        </div>
        <p class="foot">Plus awonderfullife.ca, the personal essay blog, which stands on its own.</p>
      </div>
    </div>
  </section>

  <footer class="footer">
    <span>Source · GitHub REST API, {TODAY_STR} · rebuilt daily · default-branch commits · repo summaries from each README</span>
    <span>Diagram Design · editorial skin · __THEME_NAME__</span>
  </footer>
</div>
</body>
</html>
"""
LIGHT_TO_DARK = [
    ("#ffffff", "#393e53"), ("#fffffe", "#111111"), ("#ececec", "#393e53"),
    ("#f5f5f5", "@@PAPER@@"), ("#2d3142", "#f5f5f5"), ("@@PAPER@@", "#2d3142"),
    ("#4f5d75", "#bfc0c0"), ("#5a6580", "#949eb2"), ("#bf4520", "#f08a59"),
    ("rgba(191,69,32,0.08)", "rgba(240,138,89,0.10)"), ("#2e5aa8", "#739fdf"),
    ("rgba(46,90,168,0.60)", "rgba(115,159,223,0.60)"), ("rgba(79,93,117,0.40)", "rgba(191,192,192,0.40)"),
    ("rgba(45,49,66,", "rgba(245,245,245,"),
]
html = html.replace("__SCHEME__", THEME)
if THEME == "dark":
    for a, b in LIGHT_TO_DARK:
        html = html.replace(a, b)
    html = html.replace("portfolio-map-", "portfolio-map-dark-").replace("commit-heatmap-", "commit-heatmap-dark-")
    html = html.replace("__OTHER_HREF__", "index.html").replace("__OTHER_LABEL__", "☀ Light").replace("__THEME_NAME__", "dark")
else:
    html = html.replace("__OTHER_HREF__", "dark.html").replace("__OTHER_LABEL__", "☾ Dark").replace("__THEME_NAME__", "light")
open(OUT, "w").write(html)
print("wrote", OUT, "| total commits", TOTAL_C, "| months", MONTH_TOT, "| ramp", VMIN, VMAX, "| H1", H1, "H2", H2)
