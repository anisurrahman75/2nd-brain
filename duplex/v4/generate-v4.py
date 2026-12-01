"""Draw the v4 fresh design (fresh.py) and build its page.

Reuses (read only) the drawing primitives from ../v2-rotated/generate-plan.py
and the room/door/furniture drawing code from ../drafts/generate-drafts.py,
with a site plan that adapts to each option's house size.

Run: python3 duplex/v4/generate-v4.py
Writes floor-plan.svg (Option A), option-b.svg (Option B) and index.html next to this file.
"""
import os
import re
import sys

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
from fresh import FRESH  # noqa: E402
from codex_option import CODEX  # noqa: E402
OPTIONS = [FRESH, CODEX]

base_src = open(os.path.join(here, "..", "v2-rotated", "generate-plan.py")).read()
page_src = open(os.path.join(here, "..", "v2-rotated", "house-plan.html")).read()
drafts_src = open(os.path.join(here, "..", "drafts", "generate-drafts.py")).read()

def cut(src, a, b):
    return src[src.index(a):src.index(b)]

PRIMS = cut(base_src, "LEFT, RIGHT, BACK, FRONT", "# ---- plot and open spaces")
FURN = cut(base_src, "# ---- furniture symbols", "# Bed Room 2 (back left)") + cut(base_src, "def stove_h", "# kitchen (next to Bed Room 1)")
DRAW = re.search(r"DRAW = r'''(.*?)'''", drafts_src, re.S).group(1)
DRAW = DRAW.replace("nosize = bool(pos) and len(pos) > 2", 'nosize = bool(pos) and len(pos) > 2 and pos[2] == "n"\n    small = bool(pos) and len(pos) > 2 and pos[2] == "s"', 1)
DRAW = DRAW.replace('ltext(cx, cy, n_.strip(), "lbl")', 'ltext(cx, cy, n_.strip(), "sm" if small else "lbl")', 1)
DRAW = DRAW.replace('ltext(cx, cy + 1.2, d.split(" + ")[0], "dim")', 'ltext(cx, cy + (0.85 if small else 1.2), d.split(" + ")[0], "tiny" if small else "dim")', 1)
assert 'small = ' in DRAW and '"sm" if small' in DRAW and '"tiny" if small' in DRAW
DRAW = DRAW.replace("""o.append(f'<rect class="outer" x="{X(a)}" y="{Y(b)}" width="{HW*S}" height="{HD*S}"/>')""",
                    """draw_outer()""", 1)
DRAW = DRAW.replace("""for axis, a_, b_, line_ in D.get("gaps", []):
    (gap_h if axis == "h" else gap_v)(a_, b_, line_)""", """for axis, a_, b_, line_, *gx in D.get("gaps", []):
    (gap_h if axis == "h" else gap_v)(a_, b_, line_, bool(gx))""", 1)
assert "draw_outer()" in DRAW and "bool(gx)" in DRAW
DRAW = DRAW.replace('for item in D["furniture"]:', '''def shoes(x0, y0, x1, y1):
    fr(x0, y0, x1, y1, 0)
    for k in range(1, 3):
        fl(x0 + (x1 - x0) * k / 3, y0, x0 + (x1 - x0) * k / 3, y1)
    ltext((x0 + x1) / 2, y0 - 0.25, "shoe rack", "tiny")
FN["shoes"] = shoes
def showcase(x0, y0, x1, y1):
    fr(x0, y0, x1, y1, 0)
    w, h = x1 - x0, y1 - y0
    if w >= h:
        for k in (0.3, 0.7):
            fl(x0 + w * k, y0, x0 + w * k, y1)
        lline(x0 + 0.15, y0 + 0.35, x1 - 0.15, y0 + 0.35, "win")
        ltext((x0 + x1) / 2, y1 - 0.2, "showcase", "tiny")
    else:                                   # standing against a side wall: glass faces the room
        for k in (0.3, 0.7):
            fl(x0, y0 + h * k, x1, y0 + h * k)
        gx = x1 - 0.35 if x0 < 16.5 else x0 + 0.35
        lline(gx, y0 + 0.15, gx, y1 - 0.15, "win")
        ltext((x0 + x1) / 2 + 0.1, y1 + 0.45, "showcase", "tiny")
FN["showcase"] = showcase
def tv(x0, y0, x1, y1):
    """Low TV cabinet with the TV on top, screen against the wall side (y0)."""
    fr(x0, y0, x1, y1, 0)
    fr(x0 + 0.5, y0 + 0.1, x1 - 0.5, y0 + 0.35, 0)
    ltext((x0 + x1) / 2, y1 - 0.2, "TV unit", "tiny")
FN["tv"] = tv
FN["sink_v"] = sink_v
def pan(x0, y0, x1, y1, wall="N"):
    """Bangladeshi squat pan: tiled step, long bowl, two foot rests (the bowl end faces `wall`)."""
    fr(x0, y0, x1, y1, 2)
    cx, w, h = (x0 + x1) / 2, x1 - x0, y1 - y0
    if wall == "N":
        ell(cx, y0 + h * 0.4, w * 0.24, h * 0.3); fr(x0 + w * 0.12, y1 - h * 0.3, cx - w * 0.12, y1 - h * 0.08, 1); fr(cx + w * 0.12, y1 - h * 0.3, x1 - w * 0.12, y1 - h * 0.08, 1)
    else:
        ell(cx, y1 - h * 0.4, w * 0.24, h * 0.3); fr(x0 + w * 0.12, y0 + h * 0.08, cx - w * 0.12, y0 + h * 0.3, 1); fr(cx + w * 0.12, y0 + h * 0.08, x1 - w * 0.12, y0 + h * 0.3, 1)
    ltext(cx, y1 + 0.35, "pan", "tiny")
FN["pan"] = pan
def glazing():
    for a_, b_, y_ in D.get("glass", []):
        gap_h(a_, b_, y_)
        lline(a_, y_ - 0.12, b_, y_ - 0.12, "win"); lline(a_, y_ + 0.12, b_, y_ + 0.12, "win")
        ltext((a_ + b_) / 2, y_ - 0.45, "half wall + glass", "tiny")
for item in D["furniture"]:''', 1)
assert "FN[\"shoes\"]" in DRAW
TAGS = r'''
doors_ = D["doors"]; tags_ = D.get("door_tags", [])
for i_, (dr, tg) in enumerate(zip(doors_, tags_)):
    if not tg:
        continue
    kind, a_, b_, line_, d_ = dr
    ox_, oy_ = 0, 0
    if isinstance(tg, tuple):
        tg, ox_, oy_ = tg
    if i_ + 1 < len(doors_) and doors_[i_ + 1][3] == line_ and abs(doors_[i_ + 1][1] - b_) < 0.01 and not tags_[i_ + 1]:
        b_ = doors_[i_ + 1][2]                                  # double door: tag the whole opening
    if kind in ("v", "vb"):
        tx, ty = line_ - d_ * 1.0, (a_ + b_) / 2
    else:
        tx, ty = (a_ + b_) / 2, line_ - d_ * 1.0
    cx_, cy_ = P(tx + ox_, ty + oy_)
    o.append(f'<circle cx="{X(cx_):.1f}" cy="{Y(cy_):.1f}" r="{0.62 * S:.1f}" fill="#ffffff" stroke="#1f5fa8" stroke-width="1.2"/>'
             f'<text x="{X(cx_):.1f}" y="{Y(cy_) + 3.2:.1f}" text-anchor="middle" style="font:700 8.5px Arial,sans-serif;fill:#1f5fa8">{tg}</text>')
'''
OUTER = r'''
def draw_outer():
    if DRAFT.get("outline"):
        pts = " ".join(f"{X(P(px, py)[0]):.1f},{Y(P(px, py)[1]):.1f}" for px, py in DRAFT["outline"])
        o.append(f'<polygon class="outer" points="{pts}"/>')
    else:
        a, b = P(0, 0)
        o.append(f'<rect class="outer" x="{X(a)}" y="{Y(b)}" width="{HW*S}" height="{HD*S}"/>')
'''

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
g0, g1 = ST["gate"]
if ST["porch"]:
    p0, p1 = ST["porch"]
    rect(g0, Y0 + 3, g1, PD, "porch")
    rect(p0, Y0, p1, Y0 + 3, "porch"); text((p0 + p1) / 2, Y0 + 2, "Porch", "sm")
    for k in range(3):
        line(p0 + 0.3, Y0 + 0.9 + k * 0.7, p1 - 0.3, Y0 + 0.9 + k * 0.7, "furn")
else:
    rect(g0, Y0, g1, PD, "porch")
if DRAFT.get("verandah"):
    vx0, vy0, vx1, vy1 = DRAFT["verandah"]
    lrect(vx0, vy0, vx1, vy1, "porch")
    for px_ in (vx0 + 0.15, vx1 - 0.75):
        lrect(px_, vy1 - 0.75, px_ + 0.6, vy1 - 0.15, "outer")
    for k in range(2):
        lline(vx0 + 0.8, vy1 - 0.35 - k * 0.6, vx1 - 0.8, vy1 - 0.35 - k * 0.6, "furn")
    if vx1 - vx0 >= 8:
        ny = vy0 + min(3.4, (vy1 - vy0) * 0.5)
        ltext((vx0 + vx1) / 2, ny, "VERANDAH", "lbl"); ltext((vx0 + vx1) / 2, ny + 1.1, FT(vx1 - vx0) + " × " + FT(vy1 - vy0), "dim")
    else:
        ltext((vx0 + vx1) / 2, vy0 + 2.4, "PORCH", "sm"); ltext((vx0 + vx1) / 2, vy0 + 3.2, FT(vx1 - vx0) + " × " + FT(vy1 - vy0), "tiny")
lx = (g1 + c0) / 2 if c0 > g1 else ((c1 + g0) / 2 if g0 - c1 > 14 else (g1 + PW) / 2)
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
    exec(prims + OUTER + SITE + FURN + DRAW + "\nglazing()\n" + TAGS + DIMS, ns)
    assert ns["PW"] == 48 and ns["PD"] == 50, (d["id"], ns["PW"], ns["PD"])
    inline = ns["inline"]
    svgs[d["id"]] = inline
    standalone = inline.replace(ns["defs"], f'<style>{light}{css}</style><rect width="100%" height="100%" fill="#fff"/>' + ns["defs"], 1)
    open(os.path.join(here, "floor-plan.svg" if d is FRESH else d["id"] + ".svg"), "w").write(standalone)
    total = sum((x1 - x0) * (y1 - y0) for x0, y0, x1, y1, *_ in d["rooms"])
    vx0, vy0, vx1, vy1 = d.get("verandah", (0, 0, 0, 0))
    built = st["w"] * st["d"] - (vx1 - vx0) * (vy1 - vy0)
    assert abs(total - built) < 0.01, (d["id"], total, built)
    print(f'{d["id"]}: {st["w"]}\' x {st["d"]}\' = {built:g} sft built; rooms tile it exactly')

style = re.search(r"<style>.*?</style>", page_src, re.S).group(0)
fonts = re.search(r'<link rel="stylesheet"[^>]*>', page_src).group(0)
style = style.replace("</style>", """
@page{size:A4;margin:10mm}
@media print{
  .draft{break-before:page}
  tr,li,svg.plan,.dside h3{break-inside:avoid}
  .dside h3{break-after:avoid}
  a{color:inherit;text-decoration:none}
}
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

def block(d, intro):
    st = d["site"]
    vx0, vy0, vx1, vy1 = d.get("verandah", (0, 0, 0, 0))
    built = st["w"] * st["d"] - (vx1 - vx0) * (vy1 - vy0)
    why = "".join(f"<li><b>{h}.</b> {t}</li>" for h, t in d["why"])
    doors_tbl = ('<div class="tbl"><table><thead><tr><th>Tag</th><th>Door</th><th>From → into</th><th>Width</th></tr></thead><tbody>'
                 + "".join(f'<tr><td><b>{t}</b></td><td>{n}<br><span style="color:var(--muted);font-size:12.5px">{note}</span></td>'
                           f'<td>{f} → {to}</td><td class="sz">{w}</td></tr>' for t, n, f, to, w, note in d.get("door_schedule", []))
                 + '</tbody></table></div>')
    sched = schedule(d).replace(f'<td class="n">{st["w"] * st["d"]:g}</td>', f'<td class="n">{built:g}</td>')
    rules = "".join(f"<li>{r}</li>" for r in d.get("door_rules", []))
    stds = "".join(f"<tr><td><b>{k}</b></td><td>{v}</td></tr>" for k, v in d.get("standards", []))
    return f'''<section class="draft" id="{d["id"]}">
  <h2>{d["name"]}</h2>
  <p class="concept">{intro}</p>
  <div class="sheet">{svgs[d["id"]]}</div>
  <div class="dgrid" style="margin-top:12px">
    <section class="dside"><h3>Why this layout</h3><ul class="notes">{why}</ul>
      <div><h3>Watch</h3><ul>{"".join(f"<li>{w}</li>" for w in d["watch"])}</ul></div></section>
    <section class="dside"><h3>Room schedule</h3>{sched}
      <h3 style="margin-top:10px">Doors</h3>{f'<ul class="notes" style="font-size:13.5px">{rules}</ul>' if rules else ''}{doors_tbl}
      {f'<h3 style="margin-top:10px">Bangladeshi standard sizes used</h3><div class="tbl"><table><tbody>{stds}</tbody></table></div>' if stds else ''}</section>
  </div>
</section>'''

A, B = FRESH, CODEX
def row(label, f):
    return f"<tr><td>{label}</td><td>{f(A)}</td><td>{f(B)}</td></tr>"
size = lambda d, n: next(r[6] for r in d["rooms"] if r[5] == n).split(" + ")[0]
cmp_rows = "".join([
    row("Drawing", lambda d: f'{size(d, "DRAWING")} ({area_of(d, "DRAWING"):g} sft)'),
    row("Dining", lambda d: f'{size(d, "DINING")} ({area_of(d, "DINING"):g} sft)'),
    row("Kitchen", lambda d: f'{size(d, "KITCHEN")} ({area_of(d, "KITCHEN"):g} sft)'),
    row("Master (Bed Room 1)", lambda d: f'{area_of(d, "BED ROOM 1"):g} sft'),
    row("Bed Room 2", lambda d: f'{area_of(d, "BED ROOM 2"):g} sft'),
    row("Bed Room 3", lambda d: f'{area_of(d, "BED ROOM 3"):g} sft'),
    row("Kitchen front", lambda d: "wall with door" if d is A else "half wall + fixed glass, door"),
    row("Master door", lambda d: "corner by Bed Room 2, into the wardrobe nook" if d is A else "middle of the dining wall"),
    row("Showcase / TV", lambda d: "showcase in dining, TV in drawing" if d is A else "showcase in drawing"),
])
page = f'''<title>33 × 26 Family House v4</title>
<meta name="claude:viewport-fit-sides" content="cover">
{fonts}
{style}
<div class="wrap">
<header>
  <div><h1>33 × 26 Family House · v4</h1>
  <p class="sub">Option A is the current design. Option B is the same plan with Codex's wider kitchen, shown below for comparison. Both keep the fixed rules: main door at the front right, master with balcony and attached bath at the front left, both baths on outside walls, common bath beside the kitchen.</p></div>
  <div class="stamp"><span>Plot</span><b>48' × 50', boundary wall</b><span>House</span><b>33' × 26' = 858 sft</b><span>Rooms</span><b>3 bed · 2 bath · kitchen · balcony</b><span>Options</span><b>A (current) · B (wider kitchen)</b></div>
</header>
<section style="padding-block:6px 10px"><h2>A vs B</h2>
<div class="tbl"><table class="cmp"><thead><tr><th></th><th>Option A (current)</th><th>Option B (wider kitchen)</th></tr></thead><tbody>{cmp_rows}</tbody></table></div></section>
{block(A, "The current design: big drawing room with a 7' arch into a long dining hub, kitchen and common bath at the back, master at the front left. Full 3' bed room doors, 5' × 6'6\" beds, a kitchen with only a gas stove and sink, the showcase in dining and a TV unit in the drawing room. <a href=\"https://claude.ai/artifact/6SfHyzs7kZeuFywbzSS2Qz\">Walk through Option A in 3D</a>.")}
{block(B, "Codex's wider-kitchen alternative (drawn from an earlier version of Option A): the kitchen grows sideways to 9' × 7'9\" by taking 1' from Bed Rooms 2 and 3, with a solid half wall and fixed glass toward dining. The drawing room stays 11'6\" wide, and no narrow pocket is created.")}
<p class="sub" style="font-size:13px">Sizes are wall centre to centre; clear sizes are about 6–8" smaller. A wardrobe nook or wash niche counts towards its room.</p>
</div>'''
open(os.path.join(here, "index.html"), "w").write(page)
print("wrote index.html")
