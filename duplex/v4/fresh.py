"""v4: the "verandah house", fitted to a fixed 33' x 26' footprint.

Brief: house 33' x 26'; entrance from the road; 3 bed rooms; 2 baths (one
attached to the master, one common, kept apart); kitchen; a balcony;
drawing and dining as large and square as possible; no corridors.
Plot boundary 48' x 50' (13' side garden with the steel stair, 2' gaps at
the back and right, 22' front).

Idea: a recessed verandah in the front with two doors: a guest door into
the drawing room and a family door into the dining room. Dining is the hub:
the kitchen, the common bath and all three bed rooms open off it. The common
bath sits beside the kitchen at the back (window on the back wall, shared
plumbing), behind an open wash-basin niche off dining; the attached bath is
at the end of the master's wardrobe strip, so the two baths are apart.

Coordinates: house feet as seen from the road; x 0 = left wall, y 0 = back
wall, y 26 = front wall. "outline" is the outer wall (the verandah notch is
outside it). A room with an empty NAME and size "@PARENT" is a wardrobe nook
of that bed room. The earlier 40' x 28' version is in fresh_large_40x28.py.
"""

FRESH_UNMIRRORED = {
    "id": "verandah-house",
    "name": "Verandah house, 33' × 26'",
    "site": {"left": 13, "right": 2, "back": 2, "front": 22, "w": 33, "d": 26,
             "car": (1.8, 10.8), "car_gate": (0.8, 11.8), "gate": (27.75, 31.75), "porch": None},
    "rooms": [
        (0, 0, 11, 11.5, "bed", "BED ROOM 3", "11' × 11'6\"", (5.0, 9.2)),
        (0, 11.5, 11, 26, "liv", "DRAWING", "11' × 14'6\"", (5.5, 14.6)),
        (11, 0, 18, 8.5, "svc", "KITCHEN", "7' × 8'6\"", (14.8, 5.2, "s")),
        (18, 0, 22, 6, "wet", "C. BATH", "4' × 6'", (20.1, 3.0)),
        (18, 6, 22, 8.5, "liv", "", "@DINING", None),
        (11, 8.5, 22, 26, "liv", "DINING", "11' × 17'6\" + wash niche", (16.5, 12.6)),
        (22, 0, 33, 11.5, "bed", "BED ROOM 2", "11' × 11'6\"", (27.5, 9.0)),
        (22, 11.5, 27, 15.5, "bed", "", "@BED ROOM 1", None),
        (27, 11.5, 33, 15.5, "wet", "A. BATH", "6' × 4'", (30.1, 12.3)),
        (22, 15.5, 33, 26, "bed", "BED ROOM 1", "11' × 10'6\" + 5' × 4' wardrobe nook", (24.4, 22.0, "s")),
    ],
    "master": "BED ROOM 1",
    "balcony": (22, 26, 33, 30, "BED ROOM 1"),
    "doors": [
        ("vb", 8.5, 11.5, 11, -1),                             # bed room 3 from dining (full 3')
        ("h", 11.1, 13.6, 8.5, -1),                              # kitchen from dining: in the corner by bed room 3, away from the toilet niche
        ("h", 18.1, 20.6, 6, -1),                                # C. bath from the wash niche: against the side wall
        ("vb", 8.5, 11.5, 22, 1),                                # bed room 2 from dining (full 3')
        ("v", 11.5, 14.5, 22, 1),                                # bed room 1 (master) from dining, at the Bed Room 2 end: into the wardrobe nook, opens flat against the Bed Room 2 wall
        ("h", 27.1, 29.6, 15.5, -1),                             # A. bath from bed room 1: against the side wall, no dead space behind
        ("ho", 3.75, 5.75, 26, -1), ("hbo", 5.75, 7.75, 26, -1),     # main door: porch -> drawing
    ],
    "standards": [
        ("Wardrobe", "2' deep × 7' high; 2-door 4' wide, 3-door 5'–6' wide. Bed Rooms 2 and 3: 3-door 5'6\"; master nook: 2-door 4'."),
        ("Showcase", "Glass display cabinet, 3 sections, 6' wide × 1'6\" deep × 7' high, in dining on the left wall beside the dining table."),
        ("TV unit", "Low cabinet 5' wide × 1'6\" deep × 1'8\" high with a 55\" TV, on the drawing room's back wall facing the sofas."),
        ("Shoe cabinet", "Wall-hung or floor cabinet 3' wide × 1'2\" deep × 3'6\" high, just inside the main door (about 12–15 pairs)."),
        ("Beds", "Double bed 5' × 6'6\" (king 6' × 6'6\" fits the master); a bedside table 1'6\" square."),
        ("Dining table", "6-seat, 3' × 5'6\", with 2'6\"–3' around it for the chairs."),
        ("Doors", "Main 4' × 7' double; bed rooms 3' × 7'; baths and kitchen 2'6\" × 7'."),
        ("Kitchen", "One slab on the back wall, 6'6\" × 2' deep, 2'8\"–2'10\" high: gas stove (2-burner) and sink only; overhead cabinets 1'2\" deep."),
        ("Toilets", "C. Bath: Bangladeshi squat pan (1'6\" × 2'), set flush with the floor, with a hand shower beside it. A. Bath: low commode, seat about 1'3\" high."),
    ],
    "door_tags": ["D7", ("D6", -1.3, 0), "D5", "D4", "D2", "D3", "D1", None],   # (tag, dx, dy) nudges a tag in the final plan
    "door_schedule": [
        ("D1", "Main door", "Porch", "Drawing", "4' double", "Front right, in line with the gate and walkway; opens inward. A 3' wall shoe cabinet sits right beside it, inside."),
        ("D2", "Bed Room 1 (master)", "Dining", "Bed Room 1", "3'", "At the Bed Room 2 end of the wall: you step into the wardrobe nook and the open door lies flat against the Bed Room 2 wall. The wardrobe stands on the bath wall, clear of the swing."),
        ("D3", "A. Bath (attached)", "Bed Room 1", "A. Bath", "2'6\"", "Inside the master only. Hinged against the bath's side wall, so it opens flat with no dead space behind; the basin is on the outer wall."),
        ("D4", "Bed Room 2", "Dining", "Bed Room 2", "3' (full)", "In the corner by the room's front wall, so it opens flat against the wall."),
        ("D5", "C. Bath (common)", "Wash niche", "C. Bath", "2'6\"", "Tucked inside the wash niche and hinged against the side wall, so it opens flat."),
        ("D6", "Kitchen", "Dining", "Kitchen", "2'6\"", "placed in the corner by Bed Room 3 (away from the toilet niche) so it opens flat against the wall."),
        ("D7", "Bed Room 3", "Dining", "Bed Room 3", "3' (full)", "In the corner by the room's front wall; a 1' wall separates it from the 7' arch to the drawing room."),
        ("—", "Arch", "Drawing", "Dining", "7' open", "No door: the family walks from the drawing room into dining."),
        ("—", "Balcony", "Bed Room 1", "Balcony", "3'6\" sliding", "Sliding glass door at the master's front wall."),
    ],
    "door_rules": [
        "Each door sits about 4\"–6\" from a corner, hinged on the corner side, so it opens flat against a wall and leaves no dead space behind it. The master door now follows the rule too: it sits in the corner by Bed Room 2 and opens into the wardrobe nook.",
        "No door hits another door or any furniture, and nothing you need (wardrobe, basin, counter) is hidden behind an open door.",
        "Toilet doors are not seen from the main door or the drawing room, and the kitchen door is kept apart from the toilet door.",
        "Bed room doors open on the corner away from the bed, so the bed is not on view from dining.",
        "Standard widths: main door 4' double, bed rooms 3', baths and kitchen 2'6\".",
    ],
    "opens": [("h", 18, 22, 8.5, "liv"), ("h", 22, 27, 15.5, "bed")],
    "gaps": [("v", 12.5, 19.5, 11)],                         # 7' arch drawing <-> dining
    "front_open": None,
    "slider": (23.0, 26.5),
    "win_h": [(3, 8, 0), (12.8, 16.8, 0), (19.2, 21.0, 0), (25, 30, 0), (8.6, 10.6, 26), (13.5, 20.5, 26), (28.5, 32.0, 26)],
    "win_v": [(2, 7, 0), (15, 20.5, 0), (3, 8, 33), (12, 14.5, 33), (16.5, 20.5, 33), (22.5, 24.5, 33)],
    "furniture": [
        ("bed", 0.6, 0.3, 5.6, 6.8, "N"), ("lamp", 6.3, 0.3, 7.8, 1.8), ("wardrobe", 8.8, 0.3, 10.8, 5.8, 3, "W"),
        ("shoes", 0.4, 24.6, 3.4, 25.75),
        ("tv", 3.0, 11.7, 8.0, 13.2),
        ("sofa", 0.2, 14.0, 2.1, 20.5, "W", 3), ("coffee", 3.9, 16.6, 7.5, 19.8), ("sofa", 8.9, 20.3, 10.8, 24.8, "E", 2),
        ("cabinet", 20.3, 14.8, 21.8, 18.3), ("showcase", 20.4, 18.55, 21.9, 24.55),
        ("counter", 11.2, 0.2, 17.7, 2.2), ("stove_h", 11.6, 0.45, 13.9, 1.95), ("sink", 14.9, 0.45, 16.9, 1.95),
        ("pan", 18.25, 0.2, 19.75, 2.2, "N"), ("shower", 20.2, 0.2, 21.8, 2.4), ("basin", 21.1, 6.3, 21.9, 7.9),
        ("dining", 14.25, 18.8, 17.25, 24.3),
        ("bed", 27.8, 0.3, 32.8, 6.8, "N"), ("lamp", 26.0, 0.3, 27.5, 1.8), ("wardrobe", 22.2, 0.3, 24.2, 5.8, 3, "E"),
        ("wardrobe", 25.0, 11.5, 27.0, 15.5, 2, "W"),
        ("wc", 31.4, 11.6, 32.8, 13.4, "E"), ("shower", 27.2, 11.6, 28.8, 13.0), ("basin", 32.0, 13.8, 32.8, 15.3),
        ("bed", 26.3, 20.0, 32.8, 25.0, "E"), ("lamp", 31.3, 17.8, 32.8, 19.3),
    ],
    "why": [
        ("Fits 33' × 26'", "The rooms fill the whole 33' × 26' footprint; the porch and its canopy sit outside the house wall."),
        ("Big living space", "Drawing 11' × 14'6\" and dining 11' × 17'6\": about 352 sft together, with one straight wall between them, the most this footprint can give. The dining table sits at the front by the big window; the back of the room stays open."),
        ("No corridor", "Dining is the hub: the kitchen, the common bath and all three bed rooms open straight off it."),
        ("Main door at the front right", "The main door opens straight into the drawing room from a covered porch with steps outside the house. The family walks through the arch into dining. No bed room door faces the guests."),
        ("Common bath beside the kitchen", "At the back, with its own window on the back wall and plumbing shared with the kitchen. An open wash-basin niche in front of it faces dining."),
        ("Baths apart", "The attached bath sits at the end of the master's wardrobe strip, between Bed Room 1 and Bed Room 2, with a frosted side window; the common bath is at the back by the kitchen."),
        ("Master suite", "Bed Room 1 (front left) is a full 11' × 10'6\" room. You enter through its dressing nook, past the 4' wardrobe and the attached bath door, so the bed is not on view from dining. Own balcony."),
        ("Shoes", "A 3' shoe cabinet stands just inside the main door, against the drawing-room front wall, so shoes come off as you step in."),
        ("Showcase and TV", "The 6' glass showcase stands in dining beside the table; the drawing room's back wall holds a 5' TV unit facing the sofas."),
    ],
    "watch": [
        "The kitchen is 7' × 8'6\" with a single slab (stove and sink only), so the rest of the floor stays open.",
        "The attached bath's side window faces the steel stair; use frosted glass.",
    ],

}


# ---- the owner asked to swap left and right: mirror the house (the plot stays as it is) -----
import copy


def _mirror(src):
    d = copy.deepcopy(src)
    W = d["site"]["w"]
    flip = {"E": "W", "W": "E", "N": "N", "S": "S"}
    d["rooms"] = [(W - x1, y0, W - x0, y1, c, n_, sz, (W - pos[0],) + tuple(pos[1:]) if pos else None)
                  for x0, y0, x1, y1, c, n_, sz, pos in d["rooms"]]
    bx0, by0, bx1, by1, broom = d["balcony"]
    d["balcony"] = (W - bx1, by0, W - bx0, by1, broom)
    if d.get("outline"):
        d["outline"] = [(W - x, y) for x, y in d["outline"]][::-1]
    doors = []
    for kind, a, b, line_, dd in d["doors"]:
        if kind in ("v", "vb"):
            doors.append((kind, a, b, W - line_, -dd))
        else:
            doors.append(({"h": "hb", "hb": "h", "ho": "hbo", "hbo": "ho"}[kind], W - b, W - a, line_, dd))
    d["doors"] = doors
    d["opens"] = [(ax, W - b, W - a, l, *r) if ax == "h" else (ax, a, b, W - l, *r) for ax, a, b, l, *r in d["opens"]]
    d["gaps"] = [(ax, W - b, W - a, l, *r) if ax == "h" else (ax, a, b, W - l, *r) for ax, a, b, l, *r in d["gaps"]]
    s0, s1 = d["slider"]
    d["slider"] = (W - s1, W - s0)
    d["win_h"] = [(W - b, W - a, v) for a, b, v in d["win_h"]]
    d["win_v"] = [(a, b, W - v) for a, b, v in d["win_v"]]
    d["furniture"] = [(t, W - x1, y0, W - x0, y1, *[flip.get(v, v) if isinstance(v, str) else v for v in rest])
                      for t, x0, y0, x1, y1, *rest in d["furniture"]]
    main = [dr for dr in d["doors"] if dr[0] in ("ho", "hbo")]
    centre = (min(dr[1] for dr in main) + max(dr[2] for dr in main)) / 2 + d["site"]["left"]
    d["site"] = dict(d["site"], gate=(centre - 2, centre + 2), porch=(centre - 3.5, centre + 3.5))
    d["why"] = [(h, t.replace("front right", "front left").replace("front-right corner", "front-left corner")) for h, t in d["why"]]
    return d


FRESH = _mirror(FRESH_UNMIRRORED)
FRESH["name"] = "33' × 26' family house (main door front right)"
