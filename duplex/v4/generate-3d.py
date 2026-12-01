"""Build the 3D tour (house-3d.html) for Option A of v4 from fresh.py.

Turns the final 2D plan data (rooms, doors, windows, arch, furniture) into the
model the three.js viewer in house-3d.html reads, so the 3D view always
matches the floor plan.

Run: python3 duplex/v4/generate-3d.py
"""
import json
import os
import re
import sys

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
from fresh import FRESH as D  # noqa: E402

st = D["site"]
LEFT, BACK, W, H_ = st["left"], st["back"], st["w"], st["d"]
PW, PD = LEFT + W + st["right"], BACK + H_ + st["front"]
Y0 = BACK + H_


def pt(x, y):
    return [LEFT + x, BACK + y]


def prect(x0, y0, x1, y1):
    return [LEFT + min(x0, x1), BACK + min(y0, y1), LEFT + max(x0, x1), BACK + max(y0, y1)]


def opening(kind, axis, a, b, line_, hinge=None, tip=None):
    if axis == "h":
        o = {"kind": kind, "axis": "h", "line": BACK + line_, "a": LEFT + a, "b": LEFT + b}
    else:
        o = {"kind": kind, "axis": "v", "line": LEFT + line_, "a": BACK + a, "b": BACK + b}
    if hinge:
        o["hinge"], o["tip"] = pt(*hinge), pt(*tip)
    return o


openings = []
for kind, a, b, line_, d in D["doors"]:
    w = b - a
    if kind in ("v", "vb"):
        hy = a if kind == "v" else b
        openings.append(opening("door", "v", a, b, line_, (line_, hy), (line_ + d * w, hy)))
    else:
        hx = a if kind in ("h", "ho") else b
        openings.append(opening("door", "h", a, b, line_, (hx, line_), (hx, line_ + d * w)))
for a, b, v in D["win_h"]:
    openings.append(opening("window", "h", a, b, v))
for a, b, v in D["win_v"]:
    openings.append(opening("window", "v", a, b, v))
for ax, a, b, line_, *_ in D.get("gaps", []):
    openings.append(opening("arch", ax, a, b, line_))
for ax, a, b, line_, *_ in D.get("opens", []):
    openings.append(opening("open", ax, a, b, line_))
s0, s1 = D["slider"]
openings.append(opening("sliding", "h", s0, s1, H_))

TYPE = {"bed": "bed", "lamp": "nightstand", "wardrobe": "wardrobe", "sofa": "sofa", "coffee": "coffee",
        "dining": "table6", "counter": "plaincounter", "stove": "hobtop", "stove_h": "hobtop",
        "sink": "sinktop", "sink_v": "sinktop", "fridge": "fridge", "wc": "wc", "pan": "pan", "basin": "basin",
        "shower": "shower", "cabinet": "sideboard", "showcase": "showcase", "tv": "tvunit", "shoes": "shoerack"}
furniture = [{"type": TYPE[f[0]], "rect": prect(*f[1:5])} for f in D["furniture"] if f[0] in TYPE]

model = {
    "plot": [PW, PD], "house": [LEFT, BACK, LEFT + W, BACK + H_], "H": 10,
    "rooms": [{"name": n_.strip().title() if n_ else "", "type": c, "size": sz.split(" + ")[0] if n_ else "",
               "rect": prect(x0, y0, x1, y1)} for x0, y0, x1, y1, c, n_, sz, _ in D["rooms"]],
    "balcony": prect(*D["balcony"][:4]),
    "openings": openings,
    "furniture": furniture,
    "porch": [st["porch"][0], Y0, st["porch"][1], Y0 + 3],
    "walk": [st["gate"][0], Y0 + 3, st["gate"][1], PD],
    "car": [st["car"][0], PD - 18.0, st["car"][1], PD - 0.5],
    "lawn": [LEFT - 1.5, Y0 + 1, PW - 0.6, PD - 0.6],
    "sideGarden": [0.8, BACK + 1, LEFT - 3.8, Y0 - 1],
    "gates": [list(st["car_gate"]), list(st["gate"])],
    "stair": {"x0": LEFT - 3.4, "x1": LEFT - 0.15, "top": Y0 - 3.7, "run": 14.2, "treads": 17, "landingEnd": Y0},
}

path = os.path.join(here, "house-3d.html")
page = open(path).read()
page = re.sub(r"/\*MODEL\*/.*?/\*END-MODEL\*/", lambda m: "/*MODEL*/" + json.dumps(model) + "/*END-MODEL*/", page, count=1, flags=re.S)
open(path, "w").write(page)
print(f"wrote 3D model: {len(model['rooms'])} rooms, {len(openings)} openings, {len(furniture)} furniture items")
