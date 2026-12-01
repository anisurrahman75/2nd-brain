"""v3: free redesign. Only the entry side (the road) is fixed.

Owner's brief: 3 bed rooms; 2 baths (one attached to the master, one
common); kitchen; a balcony anywhere; drawing and dining as large as possible
and near-square; no long corridors or leftover strips. The plot boundary
stays 48' x 50'; the house size and shape are free inside it.

Idea for both options: a "great hall" in the middle of the house, split by
a wide arch into a square dining room (back) and a square drawing room
(front). Every bed room, bath and the kitchen opens straight off it.

Coordinates are house feet as seen from the road: x 0 = left wall,
y 0 = back wall, y = depth at the front wall. A room with an empty NAME and
size "@PARENT" is a wardrobe nook that belongs to that bed room.
"""

OPTIONS = [
    {
        "id": "option-a",
        "name": "Option A · Great hall, 38' × 28'",
        "site": {"left": 6, "right": 4, "back": 2, "front": 20, "w": 38, "d": 28,
                 "car": (36.4, 45.4), "car_gate": (35.4, 46.4), "gate": (23.5, 27.5), "porch": (22.3, 28.7)},
        "concept": "A 16' wide great hall runs through the middle: dining 16' × 13' at the back and drawing 16' × 15' at the front, "
                   "split by a 10' arch. Master bed room front left with the balcony; Bed Room 2 front right; Bed Room 3 and the kitchen at the back corners.",
        "rooms": [
            (0, 0, 11.5, 11.5, "bed", "BED ROOM 3", "11'6\" × 11'6\"", (5.0, 9.0)),
            (0, 11.5, 6.5, 16, "wet", "A. BATH", "6'6\" × 4'6\"", (4.3, 15.65, "n")),
            (6.5, 11.5, 11.5, 16, "bed", "", "@BED ROOM 1", None),
            (0, 16, 11.5, 28, "bed", "BED ROOM 1", "11'6\" × 12' + 5' × 4'6\" nook", (6.0, 18.4)),
            (11.5, 0, 27.5, 13, "liv", "DINING", "16' × 13'", (19.5, 11.5)),
            (11.5, 13, 27.5, 28, "liv", "DRAWING", "16' × 15'", (19.5, 15.3)),
            (27.5, 0, 38, 10, "svc", "KITCHEN", "10'6\" × 10'", (32.6, 5.9)),
            (27.5, 10, 33.5, 14.5, "wet", "C. BATH", "6' × 4'6\"", (29.9, 12.9, "n")),
            (33.5, 10, 38, 14.5, "bed", "", "@BED ROOM 2", None),
            (27.5, 14.5, 38, 28, "bed", "BED ROOM 2", "10'6\" × 13'6\" + 4'6\" × 4'6\" nook", (32.5, 25.6)),
        ],
        "master": "BED ROOM 1",
        "balcony": (0, 28, 11.5, 32, "BED ROOM 1"),
        "doors": [
            ("vb", 7.5, 10.5, 11.5, -1),                             # bed room 3 from dining
            ("v", 12, 14.8, 11.5, -1),                               # bed room 1 (master) from dining, via its wardrobe nook
            ("v", 12, 14.5, 6.5, -1),                                # A. bath from bed room 1
            ("v", 5, 8, 27.5, 1),                                    # kitchen from dining
            ("v", 10.5, 13, 27.5, 1),                                # C. bath from the hall
            ("v", 15, 18, 27.5, 1),                                  # bed room 2 from the hall
            ("ho", 17.5, 19.5, 28, -1), ("hbo", 19.5, 21.5, 28, -1),     # double main door
        ],
        "opens": [("h", 6.5, 11.5, 16, "bed"), ("h", 33.5, 38, 14.5, "bed")],
        "gaps": [("h", 14.5, 24.5, 13)],                           # 10' arch between dining and drawing
        "front_open": None,
        "slider": (6.5, 10.5),
        "win_h": [(3, 8.5, 0), (16, 23, 0), (30, 35, 0), (1, 5, 28), (13, 16.5, 28), (22.5, 26.5, 28), (30, 35, 28)],
        "win_v": [(3, 8, 0), (12, 14.5, 0), (21.5, 25.5, 0), (3, 7.5, 38), (11, 13.5, 38), (18.5, 23.5, 38)],
        "furniture": [
            ("bed", 0.6, 0.3, 6.1, 6.8, "N"), ("lamp", 6.3, 0.3, 8.0, 2.0), ("wardrobe", 9.6, 0.4, 11.3, 5.8, 3, "W"),
            ("wc", 0.2, 11.7, 1.8, 13.9, "W"), ("shower", 0.2, 14.1, 2.0, 15.8), ("basin", 2.4, 11.65, 3.8, 12.45),
            ("wardrobe", 6.7, 14.2, 9.0, 15.9, 2, "N"),
            ("bed", 0.3, 20.0, 7.0, 25.5, "W"), ("lamp", 0.3, 18.1, 2.0, 19.8),
            ("dining", 17.8, 3.5, 21.2, 8.5), ("cabinet", 11.7, 1.0, 13.3, 5.0),
            ("sofa", 11.7, 16.5, 13.6, 23.5, "W", 3), ("sofa", 25.6, 20.0, 27.4, 25.0, "E", 2), ("coffee", 17.0, 18.5, 21.5, 22.0),
            ("counter", 29.5, 0.2, 37.8, 2.0), ("stove_h", 30.3, 0.35, 33.3, 1.85), ("sink", 34.0, 0.35, 37.3, 1.85),
            ("counter", 36.0, 2.0, 37.8, 7.5), ("fridge", 27.7, 0.2, 29.4, 2.1),
            ("wc", 31.6, 10.2, 33.3, 12.4, "E"), ("shower", 31.5, 12.7, 33.3, 14.3), ("basin", 28.0, 13.6, 29.6, 14.4),
            ("wardrobe", 33.7, 10.2, 37.8, 11.9, 3, "S"),
            ("bed", 31.8, 18.5, 37.7, 24.0, "E"), ("lamp", 36.0, 16.6, 37.7, 18.3),
        ],
        "good": ["Largest living space: dining 16' × 13' and drawing 16' × 15', with 448 sft of hall in total.",
                 "No corridor anywhere; every room opens straight off the hall.",
                 "Master bed room with the balcony over the lawn and its attached bath; the common bath is on the other side.",
                 "Kitchen in its own corner with two windows, next to dining."],
        "watch": ["Bed Room 2 opens off the drawing room, so guests can see its door.",
                  "C. Bath has no outside wall, so it needs a ducted exhaust fan.",
                  "Bigger house: 1,064 sft (about 24% more than the 858 sft plans)."],
    },
    {
        "id": "option-b",
        "name": "Option B · Compact great hall, 34' × 27'",
        "site": {"left": 12, "right": 2, "back": 2, "front": 21, "w": 34, "d": 27,
                 "car": (1.8, 10.8), "car_gate": (0.8, 11.8), "gate": (27.5, 31.5), "porch": (26.3, 32.7)},
        "concept": "The same idea at a smaller size: a 13' wide hall with dining 13' × 12'6\" at the back and drawing 13' × 14'6\" at the front. "
                   "Master front left with the balcony; Bed Room 2 front right; Bed Room 3 and the kitchen at the back corners.",
        "rooms": [
            (0, 0, 11, 11, "bed", "BED ROOM 3", "11' × 11'", (4.8, 8.9)),
            (0, 11, 6, 15.5, "wet", "A. BATH", "6' × 4'6\"", (3.9, 15.15, "n")),
            (6, 11, 11, 15.5, "bed", "", "@BED ROOM 1", None),
            (0, 15.5, 11, 27, "bed", "BED ROOM 1", "11' × 11'6\" + 5' × 4'6\" nook", (5.8, 17.9)),
            (11, 0, 24, 12.5, "liv", "DINING", "13' × 12'6\"", (17.5, 11.0)),
            (11, 12.5, 24, 27, "liv", "DRAWING", "13' × 14'6\"", (17.5, 14.8)),
            (24, 0, 34, 9, "svc", "KITCHEN", "10' × 9'", (29.6, 5.6)),
            (24, 9, 29.5, 13.5, "wet", "C. BATH", "5'6\" × 4'6\"", (26.2, 12.9, "n")),
            (29.5, 9, 34, 13.5, "bed", "", "@BED ROOM 2", None),
            (24, 13.5, 34, 27, "bed", "BED ROOM 2", "10' × 13'6\" + 4'6\" × 4'6\" nook", (28.6, 24.6)),
        ],
        "master": "BED ROOM 1",
        "balcony": (0, 27, 11, 31, "BED ROOM 1"),
        "doors": [
            ("vb", 7.2, 10.2, 11, -1),                               # bed room 3 from dining
            ("v", 11.5, 14.3, 11, -1),                               # bed room 1 (master) from dining, via its wardrobe nook
            ("v", 11.5, 14, 6, -1),                                  # A. bath from bed room 1
            ("v", 4.5, 7.5, 24, 1),                                  # kitchen from dining
            ("v", 9.5, 12, 24, 1),                                   # C. bath from dining
            ("v", 14, 17, 24, 1),                                    # bed room 2 from the hall
            ("ho", 15.5, 17.5, 27, -1), ("hbo", 17.5, 19.5, 27, -1),     # double main door
        ],
        "opens": [("h", 6, 11, 15.5, "bed"), ("h", 29.5, 34, 13.5, "bed")],
        "gaps": [("h", 13.5, 21.5, 12.5)],                         # 8' arch between dining and drawing
        "front_open": None,
        "slider": (6.0, 10.0),
        "win_h": [(3, 8, 0), (14.5, 20.5, 0), (27, 31.5, 0), (1, 5, 27), (12.5, 14.8, 27), (21, 23.3, 27), (27, 31, 27)],
        "win_v": [(3, 7.5, 0), (12, 14.5, 0), (20.5, 24.5, 0), (2.5, 6.5, 34), (10, 12.5, 34), (17.5, 22.5, 34)],
        "furniture": [
            ("bed", 0.6, 0.3, 6.1, 6.8, "N"), ("lamp", 6.3, 0.3, 8.0, 2.0), ("wardrobe", 9.2, 0.4, 10.8, 5.6, 3, "W"),
            ("wc", 0.2, 11.2, 1.8, 13.4, "W"), ("shower", 0.2, 13.6, 2.0, 15.3), ("basin", 2.2, 11.15, 3.5, 11.95),
            ("wardrobe", 6.2, 13.7, 8.6, 15.4, 2, "N"),
            ("bed", 0.3, 19.5, 7.0, 25.0, "W"), ("lamp", 0.3, 17.6, 2.0, 19.3),
            ("dining", 15.8, 3.0, 19.2, 8.0),
            ("sofa", 11.2, 16.0, 13.1, 22.5, "W", 3), ("sofa", 22.1, 19.0, 23.9, 23.5, "E", 2), ("coffee", 15.5, 17.5, 19.5, 21.0),
            ("counter", 25.6, 0.2, 33.8, 2.0), ("stove_h", 26.3, 0.35, 29.3, 1.85), ("sink", 30.0, 0.35, 33.3, 1.85),
            ("counter", 32.0, 2.0, 33.8, 6.5), ("fridge", 24.2, 0.2, 25.6, 2.1),
            ("wc", 27.7, 9.2, 29.3, 11.4, "E"), ("shower", 27.6, 11.7, 29.3, 13.3), ("basin", 24.4, 12.6, 26.0, 13.4),
            ("wardrobe", 29.7, 9.2, 33.8, 10.9, 3, "S"),
            ("bed", 28.0, 17.5, 33.8, 23.0, "E"), ("lamp", 32.1, 15.6, 33.8, 17.3),
        ],
        "good": ["Hall of 351 sft: dining 13' × 12'6\" and drawing 13' × 14'6\", both near-square.",
                 "No corridor; every room opens off the hall.",
                 "Master bed room with the balcony and attached bath; the common bath is on the other side.",
                 "Same 918 sft size class as before, with a much bigger living area."],
        "watch": ["Bed Room 2 opens off the drawing room.",
                  "C. Bath has no outside wall, so it needs a ducted exhaust fan.",
                  "Bed Room 3 is 11' × 11', the smallest bed room."],
    },
]


# ---- more designs: every bed room opens from the dining side -------------------------------
import copy


def _variant(src, new_id, name, concept, dining, drawing, arch, bed2_door, good, watch):
    d = copy.deepcopy(src)
    d["id"], d["name"], d["concept"] = new_id, name, concept
    rooms = []
    for r in d["rooms"]:
        if r[5] == "DINING":
            r = dining
        elif r[5] == "DRAWING":
            r = drawing
        rooms.append(r)
    d["rooms"] = rooms
    d["gaps"] = [arch]
    d["doors"] = [bed2_door if (dr[0] == "v" and dr[3] == bed2_door[3] and dr[1] >= 14) else dr for dr in d["doors"]]
    d["good"], d["watch"] = good, watch
    return d


def _mirror(src, new_id, name, concept, site):
    """Flip a design left to right (as seen from the road)."""
    d = copy.deepcopy(src)
    W = d["site"]["w"]
    flip = {"E": "W", "W": "E", "N": "N", "S": "S"}
    d["id"], d["name"], d["concept"], d["site"] = new_id, name, concept, site
    rooms = []
    for x0, y0, x1, y1, c, n_, sz, pos in d["rooms"]:
        if pos:
            pos = (W - pos[0],) + tuple(pos[1:])
        rooms.append((W - x1, y0, W - x0, y1, c, n_, sz, pos))
    d["rooms"] = rooms
    bx0, by0, bx1, by1, broom = d["balcony"]
    d["balcony"] = (W - bx1, by0, W - bx0, by1, broom)
    doors = []
    for kind, a, b, line_, dd in d["doors"]:
        if kind in ("v", "vb"):
            doors.append((kind, a, b, W - line_, -dd))
        else:
            swap = {"h": "hb", "hb": "h", "ho": "hbo", "hbo": "ho"}[kind]
            doors.append((swap, W - b, W - a, line_, dd))
    d["doors"] = doors
    d["opens"] = [(ax, W - b, W - a, l, *rest) if ax == "h" else (ax, a, b, W - l, *rest) for ax, a, b, l, *rest in d["opens"]]
    d["gaps"] = [(ax, W - b, W - a, l) if ax == "h" else (ax, a, b, W - l) for ax, a, b, l in d["gaps"]]
    s0, s1 = d["slider"]
    d["slider"] = (W - s1, W - s0)
    d["win_h"] = [(W - b, W - a, v) for a, b, v in d["win_h"]]
    d["win_v"] = [(a, b, W - v) for a, b, v in d["win_v"]]
    furn = []
    for item in d["furniture"]:
        t, x0, y0, x1, y1, *rest = item
        rest = [flip.get(v, v) if isinstance(v, str) else v for v in rest]
        furn.append((t, W - x1, y0, W - x0, y1, *rest))
    d["furniture"] = furn
    return d


_A, _B = OPTIONS[0], OPTIONS[1]
_C = _variant(
    _A, "option-c", "Option C · Great hall, bed rooms off dining, 38' × 28'",
    "Option A with the arch moved forward so all three bed rooms open from the dining side. Dining 16' × 17'6\" "
    "is the family room; drawing 16' × 10'6\" at the front is for guests, with no bed room doors in it.",
    (11.5, 0, 27.5, 17.5, "liv", "DINING", "16' × 17'6\"", (19.5, 16.2)),
    (11.5, 17.5, 27.5, 28, "liv", "DRAWING", "16' × 10'6\"", (19.5, 19.6)),
    ("h", 14.5, 24.5, 17.5),
    ("v", 14.6, 17.4, 27.5, 1),
    ["All three bed rooms, both baths and the kitchen open from the dining side; the drawing room stays private for guests.",
     "Big family dining (16' × 17'6\", 280 sft) with room for an 8-seat table and a TV corner.",
     "Master bed room with the balcony and attached bath; the common bath is on the other side.",
     "No corridor anywhere."],
    ["The drawing room is a 16' × 10'6\" rectangle, wider than it is deep.",
     "C. Bath has no outside wall, so it needs a ducted exhaust fan.",
     "1,064 sft, the larger size."])
_D = _variant(
    _B, "option-d", "Option D · Compact hall, bed rooms off dining, 34' × 27'",
    "Option B with the arch moved forward so all three bed rooms open from the dining side. Dining 13' × 16'6\"; "
    "drawing 13' × 10'6\" at the front for guests.",
    (11, 0, 24, 16.5, "liv", "DINING", "13' × 16'6\"", (17.5, 15.2)),
    (11, 16.5, 24, 27, "liv", "DRAWING", "13' × 10'6\"", (17.5, 18.6)),
    ("h", 13.5, 21.5, 16.5),
    ("v", 13.7, 16.4, 24, 1),
    ["All three bed rooms, both baths and the kitchen open from the dining side; no bed room door faces the guests.",
     "Dining 13' × 16'6\" (214 sft) and drawing 13' × 10'6\": 351 sft of hall in a 918 sft house.",
     "Master bed room with the balcony and attached bath; the common bath is on the other side."],
    ["Drawing room is 13' × 10'6\": a good guest room, but smaller than the dining.",
     "C. Bath has no outside wall, so it needs a ducted exhaust fan.",
     "Bed Room 3 is 11' × 11', the smallest bed room."])
def _swap(d, old, new):
    d["furniture"] = [new if f == old else f for f in d["furniture"]]


# drawing rooms in C and D are shallower: keep their furniture in front of the arch
_swap(_C, ("sofa", 11.7, 16.5, 13.6, 23.5, "W", 3), ("sofa", 11.7, 19.0, 13.6, 25.5, "W", 3))
_swap(_C, ("coffee", 17.0, 18.5, 21.5, 22.0), ("coffee", 17.0, 20.6, 21.5, 23.6))
_swap(_D, ("sofa", 11.2, 16.0, 13.1, 22.5, "W", 3), ("sofa", 11.2, 17.6, 13.1, 24.1, "W", 3))
_swap(_D, ("coffee", 15.5, 17.5, 19.5, 21.0), ("coffee", 15.5, 20.3, 19.5, 23.2))
_C["rooms"] = [r if r[5] != "DINING" else r[:7] + ((19.5, 15.4),) for r in _C["rooms"]]
_C["rooms"] = [r if r[5] != "DRAWING" else r[:7] + ((19.5, 19.1),) for r in _C["rooms"]]
_D["rooms"] = [r if r[5] != "DINING" else r[:7] + ((17.5, 14.4),) for r in _D["rooms"]]
_D["rooms"] = [r if r[5] != "DRAWING" else r[:7] + ((17.5, 18.4),) for r in _D["rooms"]]

_E = _mirror(
    _C, "option-e", "Option E · Option C flipped, master at the front right, 38' × 28'",
    "Option C turned left to right: master bed room with the balcony at the front right, car parking and gate on the left, "
    "steel stair in a garden strip on the right. All bed rooms still open from the dining side.",
    {"left": 2, "right": 8, "back": 2, "front": 20, "w": 38, "d": 28,
     "car": (1.8, 10.8), "car_gate": (0.8, 11.8), "gate": (20.5, 24.5), "porch": (19.3, 25.7)})
_E["good"] = ["Same big family dining (16' × 17'6\") and guest drawing room as Option C.",
              "Master bed room at the front right, with the balcony over the lawn on the sunny side if the road faces south.",
              "Car parking sits on the left, away from the balcony."]
_E["watch"] = ["Only 2' on the left side, so Bed Room 2's side window looks onto the boundary wall.",
               "C. Bath has no outside wall, so it needs a ducted exhaust fan."]
OPTIONS += [_C, _D, _E]
