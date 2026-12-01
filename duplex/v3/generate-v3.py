"""Draw the v3 options in options.py and build the comparison page.

Reuses (read only) the drawing primitives from ../v2-rotated/generate-plan.py
and the room/door/furniture drawing code from ../drafts/generate-drafts.py,
with a site plan that adapts to each option's house size.

Run: python3 duplex/v3/generate-v3.py
Writes option-a.svg, option-b.svg and index.html next to this file.
"""
import os
import re
import sys

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
from options import OPTIONS  # noqa: E402

base_src = open(os.path.join(here, "..", "v2-rotated", "generate-plan.py")).read()
page_src = open(os.path.join(here, "..", "v2-rotated", "house-plan.html")).read()
drafts_src = open(os.path.join(here, "..", "drafts", "generate-drafts.py")).read()

def cut(src, a, b):
    return src[src.index(a):src.index(b)]

PRIMS = cut(base_src, "LEFT, RIGHT, BACK, FRONT", "# ---- plot and open spaces")
FURN = cut(base_src, "# ---- furniture symbols", "# Bed Room 2 (back left)") + cut(base_src, "def stove_h", "# kitchen (next to Bed Room 1)")
DRAW = re.search(r"DRAW = r'''(.*?)'''", drafts_src, re.S).group(1)

def ft(v):
    f = int(v); i = round((v - f) * 12)
    return f"{f}'" if i == 0 else f"{f}'{i}\""

SITE = r'''
Y0 = BACK + HD
rect(0, 0, PW, PD, "yard")
line(0, 0, PW, 0, "bound"); line(0, 0, 0, PD, "bound"); line(PW, 0, PW, PD, "bound")
xs = 0
for a_, b_ in sorted([ST["car_gate"], ST["gate"]]):
    line(xs, PD, a_, PD, "bound"); xs = b_
line(xs, PD, PW, PD, "bound")
text(sum(ST["car_gate"]) / 2, PD - 0.5, "car gate", "dim"); text(sum(ST["gate"]) / 2, PD - 0.5, "gate", "tiny")
rect(0.6, Y0 + 1, PW - 0.6, PD - 0.6, "garden", 'rx="4"')
c0, c1 = ST["car"]
rect(c0, PD - 18.0, c1, PD - 0.5, "park", 'rx="4"')
text((c0 + c1) / 2, PD - 9.5, "CAR", "lbl"); text((c0 + c1) / 2, PD - 8.2, "PARKING", "lbl")
g0, g1 = ST["gate"]; p0, p1 = ST["porch"]
rect(g0, Y0 + 3, g1, PD, "porch")
rect(p0, Y0, p1, Y0 + 3, "porch"); text((p0 + p1) / 2, Y0 + 2, "Porch", "sm")
for k in range(3):
    line(p0 + 0.3, Y0 + 0.9 + k * 0.7, p1 - 0.3, Y0 + 0.9 + k * 0.7, "furn")
lx = (g1 + c0) / 2 if c0 > g1 else (g1 + PW) / 2
text(lx, PD - 9.5, "FRONT LAWN", "lbl")
text(LEFT + HW / 2, 1.4 if BACK >= 2 else 0.8, f"{BACK:g}' gap", "tiny")
if RIGHT <= 4:
    text(PW - RIGHT / 2, BACK + HD / 2, f"{RIGHT:g}' gap", "tiny", rot=-90)
if LEFT <= 4:
    text(LEFT / 2, BACK + HD / 2, f"{LEFT:g}' gap", "tiny", rot=-90)
if LEFT >= 5 or RIGHT >= 5:
    if LEFT >= 5:
        sx0, sx1 = LEFT - 3.4, LEFT - 0.15
    else:
        sx0, sx1 = LEFT + HW + 0.15, LEFT + HW + 3.4
    top = Y0 - 3.7; run, n = 14.2, 17
    for i in range(n):
        yy = top - run + i * run / n
        rect(sx0, yy, sx1, yy + run / n, "stair")
    rect(sx0, top, sx1, Y0, "stair")
    line((sx0 + sx1) / 2, top - run + 0.5, (sx0 + sx1) / 2, Y0 - 0.6, "arrow", 'marker-end="url(#ah)"')
    if LEFT >= 5 and LEFT - 3.8 > 1.5:
        rect(0.8, BACK + 1, LEFT - 3.8, Y0 - 1, "garden", 'rx="4"')
    if LEFT < 5 and RIGHT - 3.8 > 1.5:
        rect(sx1 + 0.4, BACK + 1, PW - 0.8, Y0 - 1, "garden", 'rx="4"')
    text((sx0 + sx1) / 2, BACK + HD / 2, "STEEL STAIR to roof", "tiny", rot=-90)
'''

DIMS = r'''
def dimh(a, b, yv, s):
    line(a, yv, b, yv, "dl", 'marker-start="url(#tk)" marker-end="url(#tk)"')
    text((a + b) / 2, yv - 0.5, s, "dimb")
def dimv(a, b, xv, s, side=-1):
    line(xv, a, xv, b, "dl", 'marker-start="url(#tk)" marker-end="url(#tk)"')
    cx, cy = X(xv) + side * 9, (Y(a) + Y(b)) / 2
    o.append(f'<text class="dimb" x="{cx:.1f}" y="{cy:.1f}" text-anchor="middle" '
             f'transform="rotate({-90 if side < 0 else 90} {cx:.1f} {cy:.1f})">{s}</text>')
dimh(0, LEFT, -1.8, FT(LEFT))
dimh(LEFT, LEFT + HW, -1.8, FT(HW) + " house")
dimh(LEFT + HW, PW, -1.8, FT(RIGHT))
dimv(0, BACK, -4.5, FT(BACK))
dimv(BACK, BACK + HD, -1.8, FT(HD) + " house")
dimv(BACK + HD, PD, -1.8, FT(FRONT) + " front")
dimv(0, PD, PW + 1.8, FT(PD) + " plot", side=1)
dimh(0, PW, PD + 2.2, FT(PW) + " plot (boundary wall)")
text(PW / 2, PD + 4.4, "▲ ROAD / FRONT", "lbl")
defs = ('<defs><marker id="ah" viewBox="0 0 10 10" refX="6" refY="5" markerWidth="7" markerHeight="7" '
        'orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" class="ahf"/></marker>'
        '<marker id="tk" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="8" markerHeight="8" '
        'orient="auto"><path d="M5 0V10" class="tkf"/></marker></defs>')
W_, H_ = X(PW) + 60, Y(PD + 5.8)
inline = (f'<svg class="plan" viewBox="0 0 {W_:.0f} {H_:.0f}" xmlns="http://www.w3.org/2000/svg" role="img" '
          f'aria-label="{DRAFT["name"]}: floor plan">' + defs + "".join(o) + "</svg>")
'''

css = re.search(r"/\* svg \*/(.*?)</style>", page_src, re.S).group(1)
light = (":root,svg{--paper:#fff;--ink:#1d2733;--muted:#5d6b7a;--accent:#1f5fa8;--wall:#1d2733;"
         "--bed:#e6eefa;--liv:#fbf1df;--wet:#dff3f1;--svc:#f6e6e6;--yard:#edf5e8;--garden:#d7ebcd;"
         "--park:#e4e7eb;--stair:#d9dde3;--balc:#efe8f7;--f-display:Archivo,Arial,sans-serif;"
         "--f-body:Arial,sans-serif;--f-mono:monospace}")

svgs = {}
for d in OPTIONS:
    st = d["site"]
    prims = PRIMS.replace("LEFT, RIGHT, BACK, FRONT = 13, 2, 2, 22", f'LEFT, RIGHT, BACK, FRONT = {st["left"]}, {st["right"]}, {st["back"]}, {st["front"]}', 1)
    prims = prims.replace("HW, HD = 33, 26", f'HW, HD = {st["w"]}, {st["d"]}', 1)
    ns = {"DRAFT": d, "ST": st, "FT": ft}
    exec(prims + SITE + FURN + DRAW + DIMS, ns)
    assert ns["PW"] == 48 and ns["PD"] == 50, (d["id"], ns["PW"], ns["PD"])
    inline = ns["inline"]
    svgs[d["id"]] = inline
    standalone = inline.replace(ns["defs"], f'<style>{light}{css}</style><rect width="100%" height="100%" fill="#fff"/>' + ns["defs"], 1)
    open(os.path.join(here, f'{d["id"]}.svg'), "w").write(standalone)
    total = sum((x1 - x0) * (y1 - y0) for x0, y0, x1, y1, *_ in d["rooms"])
    assert abs(total - st["w"] * st["d"]) < 0.01, (d["id"], total)
    print(f'{d["id"]}: house {st["w"]}\' x {st["d"]}\' = {total:g} sft, rooms tile it exactly')

style = re.search(r"<style>.*?</style>", page_src, re.S).group(0)
fonts = re.search(r'<link rel="stylesheet"[^>]*>', page_src).group(0)
style = style.replace("</style>", """
.draft{display:grid;gap:14px;padding-block:26px;border-top:2px solid var(--ink)}
.draft h2{font-size:24px;margin:0}
.draft .concept{margin:0;color:var(--muted);max-width:80ch}
.dgrid{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:24px;align-items:start}
@media (max-width:900px){.dgrid{grid-template-columns:1fr}}
.dside{display:grid;gap:16px;min-width:0}
.dside h3{font-size:12px;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);margin:0 0 6px}
.dside ul{margin:0;padding-left:18px;display:grid;gap:4px;font-size:14px}
.cmp td,.cmp th{white-space:nowrap}
.brief{display:grid;gap:4px;font-size:14px;color:var(--muted);max-width:90ch}
.brief b{color:var(--ink)}
</style>""", 1)

def area_of(d, name):
    tot = 0
    for x0, y0, x1, y1, c, n_, sz, _ in d["rooms"]:
        if n_ == name or sz == "@" + name:
            tot += (x1 - x0) * (y1 - y0)
    return tot

def size_of(d, name):
    return next(r[6] for r in d["rooms"] if r[5] == name)

def schedule(d):
    rows = []
    for x0, y0, x1, y1, c, n_, sz, _ in d["rooms"]:
        if not n_:
            continue
        label = n_.title().replace("A. Bath", "A. Bath (attached)").replace("C. Bath", "C. Bath (common)")
        if n_ == d["master"]:
            label += " (master) + balcony"
        rows.append(f'<tr><td>{label}</td><td class="sz">{sz}</td><td class="n">{area_of(d, n_):g}</td></tr>')
    st = d["site"]
    return ('<div class="tbl"><table><thead><tr><th>Room</th><th>Size (c/c)</th><th style="text-align:right">sft</th></tr></thead><tbody>'
            + "".join(rows) + f'</tbody><tfoot><tr><td>House</td><td class="sz">{st["w"]}\' × {st["d"]}\'</td>'
            f'<td class="n">{st["w"] * st["d"]:g}</td></tr></tfoot></table></div>')

cards, rows = [], []
for d in OPTIONS:
    st = d["site"]
    hall = area_of(d, "DINING") + area_of(d, "DRAWING")
    rows.append(f'<tr><td>{d["name"].split(" · ")[0]}</td><td class="sz">{st["w"]}\' × {st["d"]}\'</td><td class="n">{st["w"] * st["d"]:g}</td>'
                f'<td class="sz">{size_of(d, "DINING")}</td><td class="sz">{size_of(d, "DRAWING")}</td><td class="n">{hall:g}</td>'
                f'<td class="n">{area_of(d, d["master"]):g}</td></tr>')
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

page = f'''<title>Great Hall House</title>
<meta name="claude:viewport-fit-sides" content="cover">
{fonts}
{style}
<div class="wrap">
<header>
  <div><h1>Great Hall House · v3</h1>
  <p class="sub">A free redesign with the entrance from the road. The drawing and dining rooms are as large as possible, with no corridors. Options C, D and E put every bed room door on the dining side.</p></div>
  <div class="stamp"><span>Plot</span><b>48' × 50', boundary wall</b><span>Entrance</span><b>From the road (front)</b><span>Rooms</span><b>3 bed · 2 bath · kitchen</b><span>Balcony</span><b>Master bed room</b><span>Options</span><b>A–E</b></div>
</header>
<div class="brief">
<span><b>Brief:</b> 3 bed rooms; 2 baths, one attached to the master and one common; a kitchen; a balcony. Drawing and dining as large as possible, close to square, with no long corridors. Only the entrance side is fixed.</span>
<span><b>Idea:</b> a great hall in the middle of the house, split by a wide arch into a square dining room at the back and a square drawing room at the front. Every bed room, both baths and the kitchen open straight off it.</span>
</div>
<section style="padding-block:20px 6px"><h2>Compare</h2>
<div class="tbl"><table class="cmp"><thead><tr><th>Option</th><th>House</th><th style="text-align:right">sft</th><th>Dining</th><th>Drawing</th><th style="text-align:right">Hall sft</th><th style="text-align:right">Master sft</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table></div></section>
{"".join(cards)}
<p class="sub" style="font-size:13px">Sizes are wall centre to centre; with 10" outer and 5" inner brick walls, clear sizes are about 6–8" smaller. A wardrobe nook counts towards its bed room. Pick an option and I'll build its full plan page, 3D tour and PDF.</p>
</div>'''
open(os.path.join(here, "index.html"), "w").write(page)
print("wrote index.html")
