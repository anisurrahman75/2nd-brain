"""Draw the single-storey plan as an SVG.

Boundary wall all round. Seen from the road: 13' side garden on the left of
the house (holds the steel stair), 2' on the right, 2' at the back, 22' open
space in front. House is 33' wide (front/back walls) x 26' deep (side walls),
so the plot works out at 48' x 50'.

Rooms are defined in house feet as seen from the road: x 0 = the house's
left wall (side-garden side), y 0 = back wall. The layout is the owner's
reference plan (23'3" x 32'1") turned 90 degrees to the left and stretched to
33' x 26': its left side (Bed Room 3, Kitchen, Drawing, entry steps) faces
the road, its right side (Bed Room 2, toilets, Bed Room 1) is at the back.

Run: python3 duplex/v2/generate-plan.py
Writes ground-floor-plan.svg (standalone) and refreshes the plan inside
house-plan.html.
"""
import os
import re

LEFT, RIGHT, BACK, FRONT = 13, 2, 2, 22   # free space around the house
HW, HD = 33, 26                  # house width, house depth
PW, PD = LEFT + HW + RIGHT, BACK + HD + FRONT   # 48' x 50'
HX0, HY0 = LEFT, BACK            # house corner in plot coords
S, OX, OY = 14, 90, 70           # px per foot, margins

o = []
def X(v): return OX + v * S
def Y(v): return OY + v * S
def P(lx, ly):
    """house feet (x from the left wall, y from the back wall) -> plot feet."""
    return HX0 + lx, HY0 + ly

# ---- primitives in plot feet -----------------------------------------
def rect(x0, y0, x1, y1, cls, extra=""):
    o.append(f'<rect class="{cls}" x="{X(min(x0, x1)):.1f}" y="{Y(min(y0, y1)):.1f}" '
             f'width="{abs(x1-x0)*S:.1f}" height="{abs(y1-y0)*S:.1f}" {extra}/>')
def text(x, y, s, cls, anchor="middle", rot=0):
    t = f' transform="rotate({rot} {X(x):.1f} {Y(y):.1f})"' if rot else ""
    o.append(f'<text class="{cls}" x="{X(x):.1f}" y="{Y(y):.1f}" text-anchor="{anchor}"{t}>{s}</text>')
def line(x0, y0, x1, y1, cls, extra=""):
    o.append(f'<line class="{cls}" x1="{X(x0):.1f}" y1="{Y(y0):.1f}" x2="{X(x1):.1f}" y2="{Y(y1):.1f}" {extra}/>')

# ---- primitives in house-local feet -----------------------------------
def lrect(x0, y0, x1, y1, cls, extra=""):
    a, b = P(x0, y0); c, d = P(x1, y1); rect(a, b, c, d, cls, extra)
def ltext(x, y, s, cls, anchor="middle"):
    a, b = P(x, y); text(a, b, s, cls, anchor)
def lline(x0, y0, x1, y1, cls):
    a, b = P(x0, y0); c, d = P(x1, y1); line(a, b, c, d, cls)
def swing(hinge, tip, jamb):
    """Quarter arc around the hinge from the open leaf tip to the far jamb."""
    (hx, hy), (tx, ty), (jx, jy) = (P(*hinge), P(*tip), P(*jamb))
    r = ((tx - hx) ** 2 + (ty - hy) ** 2) ** 0.5
    cross = (tx - hx) * (jy - hy) - (ty - hy) * (jx - hx)
    o.append(f'<path class="swing" d="M{X(tx):.1f} {Y(ty):.1f} A{r*S:.1f} {r*S:.1f} 0 0 '
             f'{1 if cross > 0 else 0} {X(jx):.1f} {Y(jy):.1f}"/>')
def gap_h(a, b, yv, outer=False):
    h = 0.6 if outer else 0.38; lrect(a, yv - h / 2, b, yv + h / 2, "gap")
def gap_v(a, b, xv, outer=False):
    h = 0.6 if outer else 0.38; lrect(xv - h / 2, a, xv + h / 2, b, "gap")
OPEN = []   # openings in plot feet, for the 3D model
def rec(kind, axis, a, b, line_, hinge=None, tip=None):
    if axis == "h":
        (x0, y), (x1, _) = P(a, line_), P(b, line_)
        o_ = {"kind": kind, "axis": "h", "line": y, "a": min(x0, x1), "b": max(x0, x1)}
    else:
        (x, y0), (_, y1) = P(line_, a), P(line_, b)
        o_ = {"kind": kind, "axis": "v", "line": x, "a": min(y0, y1), "b": max(y0, y1)}
    if hinge:
        o_["hinge"], o_["tip"] = P(*hinge), P(*tip)
    OPEN.append(o_)
def door_h(a, b, yv, d, outer=False):
    rec("door", "h", a, b, yv, (a, yv), (a, yv + d * (b - a)))
    gap_h(a, b, yv, outer); w = b - a
    lline(a, yv, a, yv + d * w, "door"); swing((a, yv), (a, yv + d * w), (b, yv))
def door_hb(a, b, yv, d, outer=False):
    """Like door_h but hinged at x=b (for the second leaf of a double door)."""
    rec("door", "h", a, b, yv, (b, yv), (b, yv + d * (b - a)))
    gap_h(a, b, yv, outer); w = b - a
    lline(b, yv, b, yv + d * w, "door"); swing((b, yv), (b, yv + d * w), (a, yv))
def door_vb(a, b, xv, d):
    """Like door_v but hinged at y=b."""
    rec("door", "v", a, b, xv, (xv, b), (xv + d * (b - a), b))
    gap_v(a, b, xv); w = b - a
    lline(xv, b, xv + d * w, b, "door"); swing((xv, b), (xv + d * w, b), (xv, a))
def door_v(a, b, xv, d):
    rec("door", "v", a, b, xv, (xv, a), (xv + d * (b - a), a))
    gap_v(a, b, xv); w = b - a
    lline(xv, a, xv + d * w, a, "door"); swing((xv, a), (xv + d * w, a), (xv, b))
def win_h(a, b, yv):
    rec("window", "h", a, b, yv)
    gap_h(a, b, yv, True)
    for dy in (-0.2, 0.2): lline(a, yv + dy, b, yv + dy, "win")
def win_v(a, b, xv):
    rec("window", "v", a, b, xv)
    gap_v(a, b, xv, True)
    for dx in (-0.2, 0.2): lline(xv + dx, a, xv + dx, b, "win")

# ---- plot and open spaces ---------------------------------------------
rect(0, 0, PW, PD, "yard")
line(0, 0, PW, 0, "bound"); line(0, 0, 0, PD, "bound"); line(PW, 0, PW, PD, "bound")
line(0, PD, 0.8, PD, "bound"); line(11.8, PD, 26.5, PD, "bound"); line(30.5, PD, PW, PD, "bound")
text(6.3, PD - 0.5, "car gate 11'", "dim"); text(28.5, PD - 0.5, "gate", "tiny")

Y0 = BACK + HD                                           # front wall line
rect(1.8, Y0 + 4, 10.8, Y0 + 21.5, "park", 'rx="4"')
text(6.3, Y0 + 12.5, "CAR", "lbl"); text(6.3, Y0 + 13.8, "PARKING", "lbl"); text(6.3, Y0 + 15.1, "9' × 17'6\"", "dim")
rect(13.5, Y0 + 5, 38.6, Y0 + 21.5, "garden", 'rx="4"')
rect(26.5, Y0 + 3, 30.5, PD, "porch")                    # walkway gate -> porch
rect(24.6, Y0, 32.4, Y0 + 3, "porch"); text(28.5, Y0 + 2, "Porch", "sm")
text(34.6, Y0 + 14, "FRONT LAWN", "lbl"); text(34.6, Y0 + 15.3, f"{FRONT}' open space", "dim")
rect(1.8, BACK + 1, 8.8, Y0 + 1, "garden", 'rx="4"')
text(5.3, BACK + 6, "SIDE", "lbl"); text(5.3, BACK + 7.3, "GARDEN", "lbl"); text(5.3, BACK + 8.6, "13' strip", "dim")
text(26, 1.4, "2' gap", "tiny")
text(PW - 1, BACK + 12.5, "2' gap", "tiny", rot=-90)

# steel stair in the side garden, against the house wall, rising back -> front
sx0, sx1 = LEFT - 3.4, LEFT - 0.15
top = Y0 - 3.7                       # top landing (roof level) at the front corner
run, n = 14.2, 17
for i in range(n):
    yy = top - run + i * run / n
    rect(sx0, yy, sx1, yy + run / n, "stair")
rect(sx0, top, sx1, Y0, "stair")
line((sx0 + sx1) / 2, top - run + 0.5, (sx0 + sx1) / 2, Y0 - 0.6, "arrow", 'marker-end="url(#ah)"')
text(5.3, BACK + 15, "STEEL STAIR", "lbl2"); text(5.3, BACK + 16.2, "3'3\" wide, 18 risers", "tiny")
text(5.3, BACK + 17.3, "up to roof ▶", "tiny")
text((sx0 + sx1) / 2, Y0 - 1.4, "landing", "tiny")

# ---- rooms (house feet, x from the left wall, y from the back wall) ------
rooms = [
    (0, 0, 12, 13, "bed", "BED ROOM 2", "12' × 13'", (6.5, 8.6)),
    (12, 0, 16.5, 8, "wet", "C. TOILET", "4'6\" × 8'", (14.2, 4.2)),
    (16.5, 0, 21, 8, "wet", "A. TOILET", "4'6\" × 8'", (18.75, 4.2)),
    (21, 0, 33, 11.5, "bed", "BED ROOM 1", "12' × 11'6\"", (27.4, 7.9)),
    (0, 13, 12, 26, "bed", "BED ROOM 3", "12' × 13'", (6.5, 17.6)),
    (12, 8, 21, 19, "liv", "DINING", "9' × 11'", (14.6, 17.0)),
    (21, 11.5, 26, 19, "liv", "", "", (0, 0)),
    (26, 11.5, 33, 19, "svc", "KITCHEN", "7' × 7'6\"", (29.0, 15.9)),
    (12, 19, 19, 26, "liv", "ENTRY", "7' × 7'", (15.0, 20.5)),
    (19, 19, 33, 26, "liv", "DRAWING", "14' × 7'", (28.8, 22.1)),
]
for x0, y0, x1, y1, c, *_ in rooms:
    lrect(x0, y0, x1, y1, c + " wall")
BAL = (0, HD, 11.5, HD + 4)
lrect(*BAL, "balc wall")                                      # balcony off Bed Room 3
ltext(5.75, HD + 2.4, "BALCONY 11'6\" × 4'", "sm")

# ---- furniture symbols (2D, in the style of the reference plan) ----------
def fr(x0, y0, x1, y1, rx=2):
    lrect(x0, y0, x1, y1, "furn", f'rx="{rx}"')
def circ(x, y, r):
    a, b = P(x, y); o.append(f'<circle class="furn" cx="{X(a):.1f}" cy="{Y(b):.1f}" r="{r*S:.1f}"/>')
def ell(x, y, rx, ry):
    a, b = P(x, y); o.append(f'<ellipse class="furn" cx="{X(a):.1f}" cy="{Y(b):.1f}" rx="{rx*S:.1f}" ry="{ry*S:.1f}"/>')
def fl(x0, y0, x1, y1):
    lline(x0, y0, x1, y1, "furn")
def bed(x0, y0, x1, y1, head):
    """Double bed: frame, two pillows at the head, folded sheet line."""
    fr(x0, y0, x1, y1, 1)
    if head in ("N", "S"):
        hy = y0 if head == "N" else y1; sgn = 1 if head == "N" else -1
        m = (x0 + x1) / 2
        for a_, b_ in [(x0 + 0.35, m - 0.2), (m + 0.2, x1 - 0.35)]:
            fr(a_, min(hy + sgn * 0.3, hy + sgn * 1.5), b_, max(hy + sgn * 0.3, hy + sgn * 1.5), 4)
        fl(x0, hy + sgn * 1.9, x1, hy + sgn * 1.9)
        fl(x0, hy + sgn * (y1 - y0) * 0.72, x1, hy + sgn * (y1 - y0) * 0.72)
    else:
        hx = x0 if head == "W" else x1; sgn = 1 if head == "W" else -1
        m = (y0 + y1) / 2
        for a_, b_ in [(y0 + 0.35, m - 0.2), (m + 0.2, y1 - 0.35)]:
            fr(min(hx + sgn * 0.3, hx + sgn * 1.5), a_, max(hx + sgn * 0.3, hx + sgn * 1.5), b_, 4)
        fl(hx + sgn * 1.9, y0, hx + sgn * 1.9, y1)
        fl(hx + sgn * (x1 - x0) * 0.72, y0, hx + sgn * (x1 - x0) * 0.72, y1)
def lamp(x0, y0, x1, y1):
    fr(x0, y0, x1, y1, 1); cx, cy, r = (x0 + x1) / 2, (y0 + y1) / 2, min(x1 - x0, y1 - y0) * 0.32
    circ(cx, cy, r); fl(cx - r, cy, cx + r, cy); fl(cx, cy - r, cx, cy + r)
def wardrobe(x0, y0, x1, y1, n, face):
    fr(x0, y0, x1, y1, 0)
    if face in ("E", "W"):
        for k in range(1, n): fl(x0, y0 + (y1 - y0) * k / n, x1, y0 + (y1 - y0) * k / n)
        kx = x1 - 0.35 if face == "E" else x0 + 0.35
        for k in range(n): circ(kx, y0 + (y1 - y0) * (k + 0.5) / n, 0.12)
    else:
        for k in range(1, n): fl(x0 + (x1 - x0) * k / n, y0, x0 + (x1 - x0) * k / n, y1)
        ky = y1 - 0.35 if face == "S" else y0 + 0.35
        for k in range(n): circ(x0 + (x1 - x0) * (k + 0.5) / n, ky, 0.12)
def sofa(x0, y0, x1, y1, back, seats):
    fr(x0, y0, x1, y1, 4)
    if back in ("E", "W"):
        bx = x1 - 0.6 if back == "E" else x0 + 0.6
        fl(bx, y0 + 0.5, bx, y1 - 0.5)
        for k in range(seats + 1):
            yy = y0 + 0.5 + (y1 - y0 - 1) * k / seats; fl(min(bx, x0 if back == "E" else x1), yy, max(bx, x0 if back == "E" else x1), yy)
    else:
        by = y1 - 0.6 if back == "S" else y0 + 0.6
        fl(x0 + 0.5, by, x1 - 0.5, by)
        for k in range(seats + 1):
            xx = x0 + 0.5 + (x1 - x0 - 1) * k / seats; fl(xx, min(by, y0 if back == "S" else y1), xx, max(by, y0 if back == "S" else y1))
def coffee(x0, y0, x1, y1):
    fr(x0, y0, x1, y1, 0); fr(x0 + 0.25, y0 + 0.25, x1 - 0.25, y1 - 0.25, 0)
    for cx, cy in [(x0 + 0.55, y0 + 0.55), (x1 - 0.55, y0 + 0.55), (x0 + 0.55, y1 - 0.55), (x1 - 0.55, y1 - 0.55)]: circ(cx, cy, 0.1)
def dining_set(x0, y0, x1, y1):
    fr(x0, y0, x1, y1, 4)
    for k in range(2):
        yy = y0 + (y1 - y0) * (k * 2 + 1) / 4
        fr(x0 - 1.2, yy - 0.7, x0 - 0.15, yy + 0.7, 5); fr(x1 + 0.15, yy - 0.7, x1 + 1.2, yy + 0.7, 5)
    for xx in [(x0 + x1) / 2]:
        fr(xx - 0.7, y0 - 1.2, xx + 0.7, y0 - 0.15, 5); fr(xx - 0.7, y1 + 0.15, xx + 0.7, y1 + 1.2, 5)
def stove(x0, y0, x1, y1):
    fr(x0, y0, x1, y1, 1); m = (y0 + y1) / 2; cx = (x0 + x1) / 2; r = (x1 - x0) * 0.28
    circ(cx, (y0 + m) / 2, r); circ(cx, (m + y1) / 2, r); circ(cx, (y0 + m) / 2, r * 0.4); circ(cx, (m + y1) / 2, r * 0.4)
def sink(x0, y0, x1, y1):
    fr(x0, y0, x1, y1, 1); m = (x0 + x1) / 2
    fr(x0 + 0.2, y0 + 0.2, m - 0.1, y1 - 0.2, 2); fl(m + 0.1, y0 + 0.3, x1 - 0.2, y0 + 0.3)
    for k in range(1, 5): fl(m + 0.1 + k * 0.25, y0 + 0.45, m + 0.1 + k * 0.25, y1 - 0.2)
    circ((x0 + m) / 2, (y0 + y1) / 2, 0.1)
def wc(x0, y0, x1, y1, wall):
    """WC with the cistern against `wall` (N/S/E/W)."""
    if wall == "W":
        fr(x0, y0, x0 + 0.6, y1, 2); ell(x0 + 0.6 + (x1 - x0 - 0.6) / 2, (y0 + y1) / 2, (x1 - x0 - 0.6) / 2, (y1 - y0) * 0.34)
    elif wall == "E":
        fr(x1 - 0.6, y0, x1, y1, 2); ell(x0 + (x1 - x0 - 0.6) / 2, (y0 + y1) / 2, (x1 - x0 - 0.6) / 2, (y1 - y0) * 0.34)
    elif wall == "N":
        fr(x0, y0, x1, y0 + 0.6, 2); ell((x0 + x1) / 2, y0 + 0.6 + (y1 - y0 - 0.6) / 2, (x1 - x0) * 0.34, (y1 - y0 - 0.6) / 2)
    else:
        fr(x0, y1 - 0.6, x1, y1, 2); ell((x0 + x1) / 2, y0 + (y1 - y0 - 0.6) / 2, (x1 - x0) * 0.34, (y1 - y0 - 0.6) / 2)
def basin(x0, y0, x1, y1):
    fr(x0, y0, x1, y1, 2); ell((x0 + x1) / 2, (y0 + y1) / 2 + 0.05, (x1 - x0) * 0.32, (y1 - y0) * 0.28)

# Bed Room 2 (back left): bed head on the left wall, lamp table, 3-door wardrobe
bed(0.4, 0.6, 7.3, 6.0, "W"); lamp(0.4, 6.0, 2.2, 7.8); wardrobe(2.5, 10.4, 7.6, 12.7, 3, "N")
# Bed Room 3 (front left)
bed(0.4, 20.1, 7.3, 25.5, "W"); lamp(0.4, 18.2, 2.2, 20.0); wardrobe(2.5, 13.3, 7.6, 15.6, 3, "S")
# Bed Room 1 (back right, 12' x 11'6"): bed head on the right wall
bed(25.7, 0.6, 32.6, 6.0, "E"); lamp(30.9, 6.0, 32.6, 7.8); wardrobe(25.6, 9.3, 30.7, 11.3, 3, "N")
# toilets: WC on the back wall, basin by the door
wc(13.4, 0.3, 15.2, 2.9, "N"); basin(15.1, 5.5, 16.4, 7.6)
wc(18.0, 0.3, 19.6, 2.9, "N"); basin(17.0, 5.5, 18.3, 7.6)
# dining: six-chair table
dining_set(15.7, 9.7, 18.6, 15.2)
def stove_h(x0, y0, x1, y1):
    """Two-burner stove laid along x."""
    fr(x0, y0, x1, y1, 1); m = (x0 + x1) / 2; cy = (y0 + y1) / 2; r = (y1 - y0) * 0.28
    for cx in ((x0 + m) / 2, (m + x1) / 2): circ(cx, cy, r); circ(cx, cy, r * 0.4)
def sink_v(x0, y0, x1, y1):
    """Sink with drainboard laid along y."""
    fr(x0, y0, x1, y1, 1); m = (y0 + y1) / 2
    fr(x0 + 0.2, y0 + 0.2, x1 - 0.2, m - 0.1, 2); circ((x0 + x1) / 2, (y0 + m) / 2, 0.1)
    for k in range(1, 5): fl(x0 + 0.3, m + 0.1 + k * 0.3, x1 - 0.3, m + 0.1 + k * 0.3)
# kitchen (next to Bed Room 1): stove on the side wall under the window, sink along the drawing-room wall
fr(31.1, 11.7, 32.9, 18.9, 0); stove(31.25, 12.6, 32.75, 15.8)
fr(27.4, 17.1, 31.1, 18.9, 0); sink(27.7, 17.25, 30.8, 18.75)
# drawing (front right): 3-seat sofa on the front wall, centre table, 2-seat sofa on the side wall
sofa(20.5, 23.9, 26.5, 25.8, "S", 3); coffee(21.4, 20.4, 25.6, 22.9); sofa(31.0, 20.0, 32.9, 24.0, "E", 2)
# entry in the middle of the front: steps up from the walkway
for k in range(4):
    fl(12.1, 22.4 + k * 0.9, 18.9, 22.4 + k * 0.9)
ltext(15.5, 25.6, "steps ▲", "tiny")

for x0, y0, x1, y1, c, n_, d, (cx, cy) in rooms:
    if not n_:
        continue
    if c == "wet":
        ltext(cx, cy, n_, "sm"); ltext(cx, cy + 0.85, d, "tiny")
    else:
        ltext(cx, cy, n_, "lbl"); ltext(cx, cy + 1.2, d, "dim")
ltext(27.4, 6.8, "(master)", "tiny")

a, b = P(0, 0)
o.append(f'<rect class="outer" x="{X(a)}" y="{Y(b)}" width="{HW*S}" height="{HD*S}"/>')

# ---- openings (house feet) -----------------------------------------------
def open_v(a, b, xv):   # no wall
    lrect(xv - 0.3, a + 0.2, xv + 0.3, b - 0.2, "liv"); rec("open", "v", a, b, xv)
def open_h(a, b, yv):
    lrect(a + 0.2, yv - 0.3, b - 0.2, yv + 0.3, "liv"); rec("open", "h", a, b, yv)
open_v(11.5, 19, 21)                 # dining open to its alcove
open_h(19, 26, 19)                   # dining open to the drawing room
door_v(13.3, 16.3, 12, -1)           # dining -> Bed Room 3 (hinged at the back end)
door_vb(9.7, 12.7, 12, -1)           # dining -> Bed Room 2 (hinged at the front end)
door_h(12.4, 14.9, 8, -1)            # dining -> C. Toilet
door_h(21.7, 24.6, 11.5, -1)         # dining alcove -> Bed Room 1
door_vb(5.0, 7.6, 21, -1)            # Bed Room 1 -> A. Toilet
door_v(12.4, 14.9, 26, 1)            # dining alcove -> kitchen
door_v(19.4, 20.85, 19, -1); door_vb(20.85, 22.3, 19, -1)   # double main door, entry -> drawing
lrect(12.2, HD - 0.3, 19 - 0.2, HD + 0.3, "liv"); rec("open", "h", 12, 19, HD)   # entry open to the front
gap_h(4.3, 8.4, HD, True); lline(4.3, HD, 8.4, HD, "win"); rec("sliding", "h", 4.3, 8.4, HD)   # Bed Room 3 -> balcony
for a_, b_, v in [(4.3, 8.4, 0), (13.4, 15.2, 0), (18.0, 19.5, 0), (24.9, 29.0, 0), (21.5, 25.5, HD)]:
    win_h(a_, b_, v)
for a_, b_, v in [(4.4, 8.9, 0), (17.2, 21.6, 0), (3.5, 8.0, 33), (13.2, 16.2, 33), (21.0, 24.0, 33)]:
    win_v(a_, b_, v)


# ---- dimensions ---------------------------------------------------------
def dimh(a, b, yv, s):
    line(a, yv, b, yv, "dl", 'marker-start="url(#tk)" marker-end="url(#tk)"')
    text((a + b) / 2, yv - 0.5, s, "dimb")
def dimv(a, b, xv, s, side=-1):
    line(xv, a, xv, b, "dl", 'marker-start="url(#tk)" marker-end="url(#tk)"')
    cx, cy = X(xv) + side * 9, (Y(a) + Y(b)) / 2
    o.append(f'<text class="dimb" x="{cx:.1f}" y="{cy:.1f}" text-anchor="middle" '
             f'transform="rotate({-90 if side < 0 else 90} {cx:.1f} {cy:.1f})">{s}</text>')
dimh(0, LEFT, -1.8, "13'")
dimh(LEFT, LEFT + HW, -1.8, "33'-0\" house")
dimh(LEFT + HW, PW, -1.8, "2'")
dimv(0, BACK, -4.5, "2'")
dimv(BACK, BACK + HD, -1.8, f"{HD}'-0\" house")
dimv(BACK + HD, PD, -1.8, f"{FRONT}'-0\" front")
dimv(0, PD, PW + 1.8, f"{PD}'-0\" plot depth", side=1)
dimh(0, PW, PD + 2.2, f"{PW}'-0\" plot width (boundary wall all round)")
text(PW / 2, PD + 4.4, "▲ ROAD / FRONT", "lbl")

defs = ('<defs><marker id="ah" viewBox="0 0 10 10" refX="6" refY="5" markerWidth="7" markerHeight="7" '
        'orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" class="ahf"/></marker>'
        '<marker id="tk" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="8" markerHeight="8" '
        'orient="auto"><path d="M5 0V10" class="tkf"/></marker></defs>')
W, H = X(PW) + 60, Y(PD + 5.8)
inline = (f'<svg class="plan" viewBox="0 0 {W:.0f} {H:.0f}" xmlns="http://www.w3.org/2000/svg" role="img" '
          f'aria-label="Single-storey plan: 33 by 26 foot house, 13 foot side garden with steel stair, 22 foot front">'
          + defs + "".join(o) + "</svg>")

here = os.path.dirname(os.path.abspath(__file__))
page_path = os.path.join(here, "house-plan.html")
page = open(page_path).read()
css = re.search(r"/\* svg \*/(.*?)</style>", page, re.S).group(1)
light = (":root,svg{--paper:#fff;--ink:#1d2733;--muted:#5d6b7a;--accent:#1f5fa8;--wall:#1d2733;"
         "--bed:#e6eefa;--liv:#fbf1df;--wet:#dff3f1;--svc:#f6e6e6;--yard:#edf5e8;--garden:#d7ebcd;"
         "--park:#e4e7eb;--stair:#d9dde3;--balc:#efe8f7;--f-display:Archivo,Arial,sans-serif;"
         "--f-body:Arial,sans-serif;--f-mono:monospace}")
standalone = inline.replace(defs, f'<style>{light}{css}</style><rect width="100%" height="100%" fill="#fff"/>' + defs, 1)
open(os.path.join(here, "ground-floor-plan.svg"), "w").write(standalone)
open(page_path, "w").write(re.sub(r'<svg class="plan".*?</svg>', lambda m: inline, page, count=1, flags=re.S))
print("wrote ground-floor-plan.svg and updated house-plan.html")


# =========================================================================
# 3D view (isometric, seen from the road at the front-left corner)
# =========================================================================
import math

K = 11                                    # px per foot in the view
AX, AY = 0.80, 0.30                       # screen step for +1 ft along the road (x)
BX, BY = -0.80, 0.30                      # screen step for +1 ft away from the road (d)
VX0 = PD * -BX * K + 40                   # screen x of the plot's front-left corner
VY0 = (PW * AY + PD * BY) * K + 20 * K    # screen y of that corner (room for height)
v = []

def pt(x, y, z):
    d = PD - y
    return VX0 + (x * AX + d * BX) * K, VY0 - (x * AY + d * BY) * K - z * K
def poly(pts, fill, stroke="#2c333b", sw=0.8, extra=""):
    s_ = " ".join(f"{a:.1f},{b:.1f}" for a, b in (pt(*p) for p in pts))
    v.append(f'<polygon points="{s_}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round" {extra}/>')
def seg(p0, p1, stroke, sw=1.0):
    (a, b), (c, d) = pt(*p0), pt(*p1)
    v.append(f'<line x1="{a:.1f}" y1="{b:.1f}" x2="{c:.1f}" y2="{d:.1f}" stroke="{stroke}" stroke-width="{sw}" stroke-linecap="round"/>')
def box(x0, x1, y0, y1, z0, z1, top, front, left, sw=0.8):
    """Draw the three faces the viewer sees: top, road-facing front, left."""
    poly([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], top, sw=sw)
    poly([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], front, sw=sw)
    poly([(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)], left, sw=sw)
def front_rect(x0, x1, y, z0, z1, fill, sw=0.8):
    poly([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], fill, sw=sw)
def left_rect(x, y0, y1, z0, z1, fill, sw=0.8):
    poly([(x, y0, z0), (x, y1, z0), (x, y1, z1), (x, y0, z1)], fill, sw=sw)
def tree(x, y, h=9, r=3.2):
    seg((x, y, 0), (x, y, h - 1.5), "#6b4f35", 2.4)
    a, b = pt(x, y, h)
    v.append(f'<circle cx="{a:.1f}" cy="{b:.1f}" r="{r*K:.1f}" fill="#5f9a52" stroke="#3f6e37" stroke-width="1"/>')
    v.append(f'<circle cx="{a-r*K*0.35:.1f}" cy="{b-r*K*0.3:.1f}" r="{r*K*0.45:.1f}" fill="#78b267"/>')
def shrub(x, y, r=1.3):
    a, b = pt(x, y, 0.6)
    v.append(f'<ellipse cx="{a:.1f}" cy="{b:.1f}" rx="{r*K:.1f}" ry="{r*K*0.6:.1f}" fill="#6aa35b" stroke="#477a3d" stroke-width="0.8"/>')
def label(x, y, z, s_, dx, dy):
    a, b = pt(x, y, z)
    v.append(f'<line x1="{a:.1f}" y1="{b:.1f}" x2="{a+dx:.1f}" y2="{b+dy:.1f}" stroke="#22303c" stroke-width="0.9"/>'
             f'<circle cx="{a:.1f}" cy="{b:.1f}" r="2.2" fill="#22303c"/>'
             f'<text x="{a+dx:.1f}" y="{b+dy+(14 if dy > 0 else -5):.1f}" text-anchor="middle" class="vlbl">{s_}</text>')

WALL_TOP, WALL_F, WALL_L = "#f3efe6", "#ece4d4", "#d9cfbb"   # house walls
GLASS, FRAME, STEEL = "#8fb6d3", "#5b4a3a", "#3a4049"
BW_T, BW_F, BW_L = "#d8d2c6", "#c9c1b2", "#b4ab9a"            # boundary wall
H, PAR = 10, 3                       # roof height, parapet
HX1, HY1 = LEFT + HW, BACK + HD      # house right x, front y

# ground, paving
poly([(0, 0, 0), (PW, 0, 0), (PW, PD, 0), (0, PD, 0)], "#a9cf8f", sw=1)
poly([(0.8, Y0, 0), (11.8, Y0, 0), (11.8, PD, 0), (0.8, PD, 0)], "#c9c6bf", sw=0.6)       # driveway
poly([(26.5, Y0 + 3, 0), (30.5, Y0 + 3, 0), (30.5, PD, 0), (26.5, PD, 0)], "#d6d1c6", sw=0.6)  # walkway
for i in range(1, 8):
    yy = Y0 + 3 + i * (PD - Y0 - 3) / 8
    seg((26.5, yy, 0.02), (30.5, yy, 0.02), "#b9b2a4", 0.6)

# far boundary walls (back and right)
box(0, PW, 0, 0.6, 0, 4, BW_T, BW_F, BW_L)
box(PW - 0.6, PW, 0, PD, 0, 4, BW_T, BW_F, BW_L)
tree(PW - 0.8 - 2.5, BACK - 0.5, h=12, r=3.6)

# house body: plinth, walls, roof slab band, parapet
box(LEFT, HX1, BACK, HY1, 0, 1.5, "#cbbfa8", "#b9ab90", "#a8997d")
box(LEFT, HX1, BACK, HY1, 1.5, H, WALL_TOP, WALL_F, WALL_L)
box(LEFT - 0.3, HX1 + 0.3, BACK - 0.3, HY1 + 0.3, H, H + 0.7, "#e8e2d6", "#b8ad99", "#a39881")
box(LEFT - 0.3, HX1 + 0.3, BACK - 0.3, HY1 + 0.3, H + 0.7, H + PAR, "#f7f4ee", "#e6ddcc", "#d3c8b2")
poly([(LEFT + 0.4, BACK + 0.4, H + PAR), (HX1 - 0.4, BACK + 0.4, H + PAR),
      (HX1 - 0.4, HY1 - 0.4, H + PAR), (LEFT + 0.4, HY1 - 0.4, H + PAR)], "#bdb6a8", sw=0.6)   # roof floor
box(HX1 - 9, HX1 - 4, BACK + 2, BACK + 6, H + 0.7, H + 5.5, "#7d8b97", "#6a7884", "#5b6873")  # water tank
box(HX1 - 8, HX1 - 5, BACK + 2.5, BACK + 5.5, H + 5.5, H + 6.2, "#5b6873", "#4d5965", "#45505b")

# front facade (y = HY1)
def fwin(x0, x1, z0=3.5, z1=7.2):
    front_rect(x0 - 0.3, x1 + 0.3, HY1, z0 - 0.4, z1 + 0.3, FRAME)
    front_rect(x0, x1, HY1, z0, z1, GLASS)
    xm = (x0 + x1) / 2
    seg((xm, HY1, z0), (xm, HY1, z1), FRAME, 1.2)
    front_rect(x0 - 0.6, x1 + 0.6, HY1 + 0.0, z1 + 0.3, z1 + 0.7, "#cfc4ae")   # sunshade line
fwin(LEFT + 21.5, LEFT + 25.5)
front_rect(LEFT + 12.1, LEFT + 18.9, HY1, 0, 8.2, "#6b6152")   # open entry (main door is inside)
for k in range(4):
    front_rect(LEFT + 12.1, LEFT + 18.9, HY1, k * 0.37, (k + 1) * 0.37, "#d8d0c0", sw=0.5)  # entry steps
front_rect(LEFT + 4.3, LEFT + 8.4, HY1, 1.5, 8.2, FRAME)     # sliding door, Bed Room 3 -> balcony
front_rect(LEFT + 4.6, LEFT + 8.1, HY1, 1.7, 7.9, GLASS)
seg((LEFT + 6.35, HY1, 1.7), (LEFT + 6.35, HY1, 7.9), FRAME, 1.2)
# left facade (x = LEFT)
def lwin(y0, y1, z0=3.5, z1=7.2, glass=GLASS):
    left_rect(LEFT, y0 - 0.3, y1 + 0.3, z0 - 0.4, z1 + 0.3, FRAME)
    left_rect(LEFT, y0, y1, z0, z1, glass)
lwin(BACK + 4.4, BACK + 8.9)                                 # Bed Room 2
lwin(BACK + 17.2, BACK + 21.6)                               # Bed Room 3, stair side

# porch and master balcony (sit-out with railing and canopy)
box(24.6, 32.4, HY1, Y0 + 3, 0, 1.2, "#e2dccf", "#cfc6b5", "#bdb3a0")
box(31.8, 32.4, HY1, Y0 + 2.6, 1.2, 8.2, "#d9d2c4", "#c6bda9", "#b2a891")     # porch column
box(24.3, 32.7, HY1, Y0 + 3.2, 8.2, 8.7, "#e9e3d7", "#c9bfab", "#b6ab95")     # porch canopy
by1 = HY1 + 4
box(LEFT, 24.5, HY1, by1, 0, 1.5, "#e2dccf", "#cfc6b5", "#bdb3a0")
box(LEFT - 0.2, 24.7, HY1, by1 + 0.3, 8.2, 8.7, "#e9e3d7", "#c9bfab", "#b6ab95")  # balcony canopy
for x in [LEFT + 0.2 + i * (24.3 - LEFT) / 10 for i in range(11)]:
    seg((x, by1, 1.5), (x, by1, 4.5), STEEL, 1.1)
for y in [HY1 + i * 1.0 for i in range(5)]:
    seg((LEFT + 0.2, y, 1.5), (LEFT + 0.2, y, 4.5), STEEL, 1.1)
seg((LEFT + 0.2, by1, 4.5), (24.3, by1, 4.5), STEEL, 2)
seg((LEFT + 0.2, HY1, 4.5), (LEFT + 0.2, by1, 4.5), STEEL, 2)

# steel stair in the side garden (rises back -> front against the house wall)
sxa, sxb = LEFT - 3.4, LEFT - 0.15
foot_y, topy = Y0 - 3.7 - 14.2, Y0 - 3.7
for px_, py_ in [(sxa, topy), (sxa, Y0), (sxb, Y0)]:
    seg((px_, py_, 0), (px_, py_, H), STEEL, 2.2)                      # landing posts
box(sxa, sxb, topy, Y0, H - 0.4, H, "#6b737d", "#4d555e", "#565e68")    # landing
for i in range(17):
    yy = foot_y + i * 14.2 / 17
    zz = (i + 1) * H / 18
    box(sxa, sxb, yy, yy + 0.75, zz - 0.15, zz, "#8a929c", "#5d656e", "#68707a", sw=0.5)
seg((sxa, foot_y, 0), (sxa, topy, H), STEEL, 2.6)                       # outer stringer
for i in range(0, 18, 3):
    yy = foot_y + i * 14.2 / 17; zz = i * H / 18
    seg((sxa, yy, zz), (sxa, yy, zz + 3), STEEL, 1.1)
seg((sxa, foot_y, 3), (sxa, topy, H + 3), STEEL, 2)                    # handrail
for yy in [topy, topy + 1.85, Y0]:
    seg((sxa, yy, H), (sxa, yy, H + 3), STEEL, 1.1)
seg((sxa, topy, H + 3), (sxa, Y0, H + 3), STEEL, 2)
seg((sxa, Y0, H + 3), (sxb, Y0, H + 3), STEEL, 2)

# garden, car
tree(3.5, BACK + 3, h=11, r=3.4)
for sx_, sy_ in [(2.5, 14), (2.5, 20), (15, Y0 + 7), (19, Y0 + 7), (24, Y0 + 7), (31, Y0 + 9), (36, Y0 + 9), (46, Y0 + 7)]:
    shrub(sx_, sy_)
box(2.3, 10.3, Y0 + 6, Y0 + 20.5, 0.6, 3.2, "#5a7896", "#47627d", "#3f566d")
box(3.0, 9.6, Y0 + 9.5, Y0 + 16.5, 3.2, 5.0, "#a9c4d8", "#8fb0c7", "#7d9fb7")
tree(PW - 3, PD - 4, h=10, r=3.0)

# near boundary walls (left and front) with gate pillars
box(0, 0.6, 0, PD, 0, 4, BW_T, BW_F, BW_L)
for x0, x1 in [(0, 0.8), (11.8, 26.5), (30.5, PW)]:
    box(x0, x1, PD - 0.6, PD, 0, 4, BW_T, BW_F, BW_L)
for xp in [11.8, 26.5, 30.5]:
    box(xp - 0.5, xp + 0.5, PD - 0.8, PD + 0.2, 0, 5, "#cfc6b6", "#bcb2a0", "#a99f8c")
for xg in [27.3, 28.1, 28.9, 29.7]:
    seg((xg, PD - 0.3, 0.3), (xg, PD - 0.3, 3.8), STEEL, 1.2)            # small gate grill
seg((26.5, PD - 0.3, 3.8), (30.5, PD - 0.3, 3.8), STEEL, 1.6)

label(sxa, topy - 7, H * 0.55, "Steel stair to roof", -80, -60)
label(20, by1, 4.5, "Balcony", 110, 30)
label(28.5, HY1, 6, "Entry + porch", 60, -90)
label(6.5, BACK + 2, 0.2, "Side garden 13'", -70, -30)
label(36, PD - 8, 0, f"Front lawn {FRONT}'", 40, 40)
label(6.3, Y0 + 13, 5, "Car parking", -70, 40)
label(HX1 - 6.5, BACK + 4, H + 6.2, "Water tank", 50, -30)

xs = [VX0 + PD * BX * K - 40, VX0 + PW * AX * K + 40]
VW, VH = xs[1] - xs[0] + 60, VY0 + 70
view = (f'<svg class="view" viewBox="{xs[0]-30:.0f} 0 {VW:.0f} {VH:.0f}" xmlns="http://www.w3.org/2000/svg" '
        f'role="img" aria-label="3D view of the house from the road">'
        '<defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#cfe3f3"/>'
        '<stop offset="1" stop-color="#f4f8fb"/></linearGradient></defs>'
        f'<rect x="{xs[0]-30:.0f}" y="0" width="{VW:.0f}" height="{VH:.0f}" fill="url(#sky)"/>'
        '<style>.vlbl{font:600 12px Arial,sans-serif;fill:#22303c}</style>'
        + "".join(v) + "</svg>")
open(os.path.join(here, "house-view.svg"), "w").write(view)
page = open(page_path).read()
if '<svg class="view"' in page:
    page = re.sub(r'<svg class="view".*?</svg>', lambda m: view, page, count=1, flags=re.S)
else:
    sec = ('<section class="view-sec">\n  <h2>How it will look</h2>\n  <div class="sheet">' + view +
           '</div>\n  <p class="sub" style="font-size:13px">Sketch view from the road at the front-left corner. '
           'Colours and finishes are only suggestions; proportions follow the plan above.</p>\n</section>\n')
    k = page.rindex("</div>")
    page = page[:k] + sec + page[k:]
    page = page.replace("</style>", ".view{width:100%;height:auto;display:block}\n.view-sec{margin-top:32px}\n</style>", 1)
open(page_path, "w").write(page)
print("wrote house-view.svg and added the view to house-plan.html")


# =========================================================================
# 3D model data for house-3d.html (plot feet: x along the road, y towards it)
# =========================================================================
import json

def prect(x0, y0, x1, y1):
    (a, b), (c, d) = P(x0, y0), P(x1, y1)
    return [min(a, c), min(b, d), max(a, c), max(b, d)]

FURN = [  # house feet (x from the left wall, y from the back wall)
    ("bed", 0.4, 0.6, 7.3, 6.0), ("nightstand", 0.4, 6.0, 2.2, 7.8), ("wardrobe", 2.5, 10.4, 7.6, 12.7),
    ("bed", 0.4, 20.1, 7.3, 25.5), ("nightstand", 0.4, 18.2, 2.2, 20.0), ("wardrobe", 2.5, 13.3, 7.6, 15.6),
    ("bed", 25.7, 0.6, 32.6, 6.0), ("nightstand", 30.9, 6.0, 32.6, 7.8), ("wardrobe", 25.6, 9.3, 30.7, 11.3),
    ("wc", 13.6, 0.3, 15.0, 2.0), ("basin", 15.1, 5.5, 16.4, 7.6),
    ("wc", 18.1, 0.3, 19.5, 2.0), ("basin", 17.0, 5.5, 18.3, 7.6),
    ("table6", 15.7, 9.7, 18.6, 15.2),
    ("hob", 31.1, 11.7, 32.9, 18.9), ("sinkc", 27.4, 17.1, 31.1, 18.9),
    ("sofa", 20.5, 23.9, 26.5, 25.8), ("coffee", 21.4, 20.4, 25.6, 22.9), ("sofa", 31.0, 20.0, 32.9, 24.0),
]
model = {
    "plot": [PW, PD], "house": [LEFT, BACK, LEFT + HW, BACK + HD], "H": 10,
    "rooms": [{"name": n_.title(), "type": c, "size": d, "rect": prect(x0, y0, x1, y1)}
              for x0, y0, x1, y1, c, n_, d, _ in rooms],
    "balcony": prect(*BAL),
    "openings": OPEN,
    "furniture": [{"type": t, "rect": prect(*r)} for t, *r in FURN],
    "porch": [24.6, Y0, 32.4, Y0 + 3], "walk": [26.5, Y0 + 3, 30.5, PD],
    "car": [1.8, Y0 + 4, 10.8, Y0 + 21.5], "lawn": [13.5, Y0 + 5, 38.6, Y0 + 21.5],
    "sideGarden": [1.8, BACK + 1, 8.8, Y0 + 1],
    "gates": [[0.8, 11.8], [26.5, 30.5]],
    "stair": {"x0": LEFT - 3.4, "x1": LEFT - 0.15, "top": Y0 - 3.7, "run": 14.2, "treads": 17, "landingEnd": Y0},
}
tpl_path = os.path.join(here, "house-3d.html")
if os.path.exists(tpl_path):
    t_ = open(tpl_path).read()
    t_ = re.sub(r"/\*MODEL\*/.*?/\*END-MODEL\*/", lambda m: "/*MODEL*/" + json.dumps(model) + "/*END-MODEL*/", t_, count=1, flags=re.S)
    open(tpl_path, "w").write(t_)
    print("updated model data in house-3d.html")
