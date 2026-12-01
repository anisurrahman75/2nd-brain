"""Draw the three draft layouts in drafts.py and build the comparison page.

Reuses the plot, door/window and furniture drawing code from
../v2-rotated/generate-plan.py (read only; it is not changed).

Run: python3 duplex/drafts/generate-drafts.py
Writes draft-1.svg, draft-2.svg, draft-3.svg and index.html next to this file.
"""
import os
import re
import sys

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
from drafts import DRAFTS  # noqa: E402

v2 = open(os.path.join(here, "..", "v2-rotated", "generate-plan.py")).read()
v2page = open(os.path.join(here, "..", "v2-rotated", "house-plan.html")).read()

def cut(a, b):
    return v2[v2.index(a):v2.index(b)]

BASE = cut("LEFT, RIGHT, BACK, FRONT", "# ---- rooms (house feet")          # plot, primitives, doors, site
BASE = BASE.replace('text(34.6, Y0 + 14, "FRONT LAWN"', 'text(LAWN_X, Y0 + 14, "FRONT LAWN"')
BASE = BASE.replace('text(34.6, Y0 + 15.3, f"{FRONT}\' open space"', 'text(LAWN_X, Y0 + 15.3, f"{FRONT}\' open space"')
FURN = cut("# ---- furniture symbols", "# Bed Room 2 (back left)") + cut("def stove_h", "# kitchen (next to Bed Room 1)")
DIMS = cut("# ---- dimensions", "here = os.path.dirname")

DRAW = r'''
def shower(x0, y0, x1, y1):
    fr(x0, y0, x1, y1, 0); fl(x0, y0, x1, y1); circ(x1 - 0.35, y0 + 0.35, 0.15)
def fridge(x0, y0, x1, y1):
    fr(x0, y0, x1, y1, 1); ltext((x0 + x1) / 2, (y0 + y1) / 2 + 0.25, "F", "tiny")
def cabinet(x0, y0, x1, y1):
    fr(x0, y0, x1, y1, 0); fl(x0, y0, x1, y1)
def open_line(axis, a, b, line_, cls="liv"):
    if axis == "h":
        lrect(a + 0.2, line_ - 0.3, b - 0.2, line_ + 0.3, cls)
    else:
        lrect(line_ - 0.3, a + 0.2, line_ + 0.3, b - 0.2, cls)
    rec("open", axis, a, b, line_)

D = DRAFT
for x0, y0, x1, y1, c, *_ in D["rooms"]:
    lrect(x0, y0, x1, y1, c + " wall")
bx0, by0, bx1, by1, broom = D["balcony"]
lrect(bx0, by0, bx1, by1, "balc wall"); ltext((bx0 + bx1) / 2, by0 + 2.4, f"BALCONY {bx1 - bx0:g}' × 4'".replace("11.5'", "11'6\""), "sm")

FN = {"bed": bed, "lamp": lamp, "wardrobe": wardrobe, "sofa": sofa, "coffee": coffee, "dining": dining_set,
      "stove": stove, "stove_h": stove_h, "sink": sink, "wc": wc, "basin": basin, "shower": shower,
      "fridge": fridge, "cabinet": cabinet, "counter": lambda *r: fr(*r, 0)}
for item in D["furniture"]:
    FN[item[0]](*item[1:])

for x0, y0, x1, y1, c, n_, d, pos in D["rooms"]:
    if not n_:
        continue          # wardrobe nook of a bed room: no label of its own
    cx, cy = pos[:2] if pos else ((x0 + x1) / 2, (y0 + y1) / 2)
    nosize = bool(pos) and len(pos) > 2
    if c == "wet" or n_.strip() in ("DRESS", "STORE"):
        ltext(cx, cy, n_.strip(), "sm")
        if not nosize:
            ltext(cx, cy + 0.85, d, "tiny")
    else:
        ltext(cx, cy, n_.strip(), "lbl")
        if not nosize:
            ltext(cx, cy + 1.2, d.split(" + ")[0], "dim")
    if n_ == D["master"]:
        ltext(cx, cy - 1.2, "(master)", "tiny")

a, b = P(0, 0)
o.append(f'<rect class="outer" x="{X(a)}" y="{Y(b)}" width="{HW*S}" height="{HD*S}"/>')

for op in D.get("opens", []):
    open_line(*op)
for axis, a_, b_, line_ in D.get("gaps", []):
    (gap_h if axis == "h" else gap_v)(a_, b_, line_); rec("opening", axis, a_, b_, line_)
for kind, a_, b_, line_, d_ in D["doors"]:
    if kind == "h": door_h(a_, b_, line_, d_)
    elif kind == "ho": door_h(a_, b_, line_, d_, True)
    elif kind == "hb": door_hb(a_, b_, line_, d_)
    elif kind == "hbo": door_hb(a_, b_, line_, d_, True)
    elif kind == "v": door_v(a_, b_, line_, d_)
    else: door_vb(a_, b_, line_, d_)
if D.get("front_open"):
    f0, f1 = D["front_open"]
    lrect(f0, HD - 0.3, f1, HD + 0.3, "liv"); rec("open", "h", f0, f1, HD)
    for k in range(4):
        fl(f0, 22.6 + k * 0.85, f1, 22.6 + k * 0.85)
    ltext((f0 + f1) / 2, 25.6, "steps ▲", "tiny")
if D.get("porch_steps"):
    for k in range(3):
        fl(11.8, HD + 0.8 + k * 0.7, 19.2, HD + 0.8 + k * 0.7)
s0, s1 = D["slider"]
gap_h(s0, s1, HD, True); lline(s0, HD, s1, HD, "win"); rec("sliding", "h", s0, s1, HD)
for a_, b_, v_ in D["win_h"]:
    win_h(a_, b_, v_)
for a_, b_, v_ in D["win_v"]:
    win_v(a_, b_, v_)
'''

css = re.search(r"/\* svg \*/(.*?)</style>", v2page, re.S).group(1)
light = (":root,svg{--paper:#fff;--ink:#1d2733;--muted:#5d6b7a;--accent:#1f5fa8;--wall:#1d2733;"
         "--bed:#e6eefa;--liv:#fbf1df;--wet:#dff3f1;--svc:#f6e6e6;--yard:#edf5e8;--garden:#d7ebcd;"
         "--park:#e4e7eb;--stair:#d9dde3;--balc:#efe8f7;--f-display:Archivo,Arial,sans-serif;"
         "--f-body:Arial,sans-serif;--f-mono:monospace}")

svgs = {}
for d in DRAFTS:
    lawn_x = 20.0 if d["balcony"][0] > 15 else 34.6
    ns = {"DRAFT": d, "LAWN_X": lawn_x}
    exec(BASE + FURN + DRAW + DIMS, ns)
    inline = ns["inline"].replace('class="plan"', f'class="plan" id="{d["id"]}-svg"', 1)
    inline = inline.replace('aria-label="Single-storey plan', f'aria-label="{d["name"]}: single-storey plan', 1)
    svgs[d["id"]] = inline
    standalone = inline.replace(ns["defs"], f'<style>{light}{css}</style><rect width="100%" height="100%" fill="#fff"/>' + ns["defs"], 1)
    open(os.path.join(here, f'{d["id"]}.svg'), "w").write(standalone)
    total = sum((x1 - x0) * (y1 - y0) for x0, y0, x1, y1, *_ in d["rooms"])
    print(f'{d["id"]}: rooms add up to {total:g} sft')

# ---- comparison page ----------------------------------------------------------
style = re.search(r"<style>.*?</style>", v2page, re.S).group(0)
fonts = re.search(r'<link rel="stylesheet"[^>]*>', v2page).group(0)
style = style.replace("</style>", """
.draft{display:grid;gap:14px;padding-block:26px;border-top:2px solid var(--ink)}
.draft h2{font-size:24px;margin:0}
.draft .concept{margin:0;color:var(--muted);max-width:75ch}
.dgrid{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:24px;align-items:start}
@media (max-width:900px){.dgrid{grid-template-columns:1fr}}
.dside{display:grid;gap:16px;min-width:0}
.dside h3{font-size:12px;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);margin:0 0 6px}
.dside ul{margin:0;padding-left:18px;display:grid;gap:4px;font-size:14px}
.cmp td,.cmp th{white-space:nowrap}
.fixed{display:flex;flex-wrap:wrap;gap:6px 18px;font-size:13.5px;color:var(--muted)}
.fixed b{color:var(--ink);font-weight:600}
</style>""", 1)

def schedule(d):
    rows = []
    nook = {}
    for x0, y0, x1, y1, c, n_, sz, _ in d["rooms"]:
        if not n_:
            nook[sz[1:]] = nook.get(sz[1:], 0) + (x1 - x0) * (y1 - y0)
    for x0, y0, x1, y1, c, n_, sz, _ in d["rooms"]:
        if not n_:
            continue
        area = (x1 - x0) * (y1 - y0) + nook.get(n_, 0)
        label = n_.strip().title().replace("A. Toilet", "A. Toilet (attached)").replace("C. Toilet", "C. Toilet (common)")
        if n_ == d["master"]:
            label += " (master)"
        if n_ == d["balcony"][4]:
            label += " + balcony"
        rows.append(f'<tr><td>{label}</td><td class="sz">{sz}</td><td class="n">{area:g}</td></tr>')
    return ('<div class="tbl"><table><thead><tr><th>Room</th><th>Size (c/c)</th><th style="text-align:right">sft</th></tr></thead><tbody>'
            + "".join(rows) + '</tbody><tfoot><tr><td>House</td><td class="sz">33\' × 26\'</td><td class="n">858</td></tr></tfoot></table></div>')

def size_of(d, name):
    for r in d["rooms"]:
        if r[5] == name:
            return r[6]
    return "—"

cards = []
for d in DRAFTS:
    cards.append(f'''<section class="draft" id="{d["id"]}">
  <h2>{d["name"]}</h2>
  <p class="concept">{d["concept"]}</p>
  <div class="dgrid">
    <div class="sheet">{svgs[d["id"]]}</div>
    <div class="dside">
      {schedule(d)}
      <div><h3>Works well</h3><ul>{"".join(f"<li>{g}</li>" for g in d["good"])}</ul></div>
      <div><h3>Watch</h3><ul>{"".join(f"<li>{w}</li>" for w in d["watch"])}</ul></div>
    </div>
  </div>
</section>''')

rowsc = "".join(
    f'<tr><td>{d["name"].split(" · ")[0]}</td><td>{d["name"].split(" · ")[1]}</td>'
    f'<td class="sz">{size_of(d, d["master"])}</td>'
    f'<td class="sz">{size_of(d, "DRAWING")}</td><td class="sz">{size_of(d, "KITCHEN")}</td></tr>'
    for d in DRAFTS)

page = f'''<title>House Draft Layouts</title>
<meta name="claude:viewport-fit-sides" content="cover">
{fonts}
{style}
<div class="wrap">
<header>
  <div><h1>33 × 26 House · 3 Draft Layouts</h1>
  <p class="sub">Same plot, same 33' × 26' footprint, same main gate. Each draft has 3 bed rooms and 2 toilets. The master bed room has the balcony and the attached toilet.</p></div>
  <div class="stamp"><span>Plot</span><b>48' × 50', boundary wall</b><span>House</span><b>33' × 26' = 858 sft</b><span>Main gate</span><b>Middle of the front (fixed)</b><span>Side garden</span><b>13', steel stair</b></div>
</header>
<div class="fixed"><span><b>Fixed in all drafts:</b> footprint, main gate and walkway, porch, car parking, 13' side garden with the steel stair, 2' gaps at back and right.</span>
<span><b>Your rules:</b> the master bed room has the balcony and the attached toilet; one toilet sits between two rooms and the other is elsewhere; drawing and dining are near-square; no dressing room or store; no small rooms.</span>
<span><b>From the Codex review:</b> family route into dining, a shower in every toilet, a fridge position, and the balcony door clear of the bed.</span></div>
<section style="padding-block:20px 6px"><h2>At a glance</h2>
<div class="tbl"><table class="cmp"><thead><tr><th>Draft</th><th>Idea</th><th>Master (balcony + attached toilet)</th><th>Drawing</th><th>Kitchen</th></tr></thead>
<tbody>{rowsc}</tbody></table></div></section>
{"".join(cards)}
<p class="sub" style="font-size:13px">Sizes are wall centre to centre. With 10" outer and 5" inner brick walls, clear sizes are about 6–8" smaller. No dressing rooms or stores; every bed room is at least about 11' × 11', and a wardrobe nook counts towards its bed room. Pick a draft and I'll build its full plan page, 3D tour and PDF.</p>
</div>'''
open(os.path.join(here, "index.html"), "w").write(page)
print("wrote index.html")
