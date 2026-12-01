"""Option B: Option A with a wider kitchen (Codex's "option 1") and a
semi-open kitchen front (solid half wall with fixed glass above).

Everything else is Option A. The kitchen grows sideways to 9' x 7'9" by
taking 1' from Bed Rooms 2 and 3; the bed room doors still open straight
off a 13'-wide open part of dining, so no narrow pocket is created. The
drawing room and the master are unchanged. Coordinates are final (not
mirrored): x 0 = left wall as seen from the road, y 0 = back wall,
y 26 = front wall. A room with an empty NAME and size "@PARENT" belongs to
that room (no wall between them).
"""

CODEX = {
    "id": "option-b",
    "name": "Option B · Wider kitchen (Codex)",
    "site": {"left": 13, "right": 2, "back": 2, "front": 22, "w": 33, "d": 26,
             "car": (1.8, 10.8), "car_gate": (0.8, 11.8), "gate": (38.25, 42.25), "porch": (36.75, 43.75)},
    "rooms": [
        (0, 0, 10, 11.5, "bed", "BED ROOM 2", "10' × 11'6\"", (4.0, 9.6)),
        (10, 0, 14, 6, "wet", "C. BATH", "4' × 6'", (11.9, 3.2, "n")),
        (10, 6, 14, 7.75, "liv", "", "@DINING", None),
        (14, 0, 23, 7.75, "svc", "KITCHEN", "9' × 7'9\"", (18.5, 4.4, "s")),
        (23, 0, 33, 11.5, "bed", "BED ROOM 3", "10' × 11'6\"", (29.0, 9.0)),
        (10, 7.75, 23, 11.5, "liv", "", "@DINING", None),
        (11, 11.5, 21.5, 26, "liv", "DINING", "10'6\" × 14'6\" + 13' × 3'9\" + basin recess", (16.3, 14.0)),
        (21.5, 11.5, 33, 26, "liv", "DRAWING", "11'6\" × 14'6\"", (27.0, 14.6)),
        (0, 11.5, 6, 15.5, "wet", "A. BATH", "6' × 4'", (2.9, 12.3)),
        (6, 11.5, 11, 15.5, "bed", "", "@BED ROOM 1", None),
        (0, 15.5, 11, 26, "bed", "BED ROOM 1", "11' × 10'6\" + 5' × 4' wardrobe nook", (9.0, 22.0, "s")),
    ],
    "master": "BED ROOM 1",
    "balcony": (0, 26, 11, 30, "BED ROOM 1"),
    "doors": [
        ("vb", 7.875, 10.875, 23, 1),                            # bed room 3 from dining
        ("hb", 19.875, 22.375, 7.75, -1),                        # kitchen from dining
        ("hb", 10.875, 13.375, 6, -1),                           # common bath from the basin recess
        ("vb", 7.875, 10.875, 10, -1),                           # bed room 2 from dining
        ("vb", 16.6, 19.6, 11, -1),                              # master from dining
        ("hb", 3.4, 5.9, 15.5, -1),                              # attached bath from the master
        ("hbo", 27.25, 29.25, 26, -1), ("ho", 25.25, 27.25, 26, -1),   # main double door
    ],
    "door_tags": [("D7", 0.9, 0), ("D6", -1.6, 0), "D5", "D4", "D2", "D3", "D1", None],
    "door_schedule": [
        ("D1", "Main door", "Porch", "Drawing", "4' double", "Same as Option A, with the shoe cabinet beside it inside."),
        ("D2", "Bed Room 1 (master)", "Dining", "Bed Room 1", "3'", "Same as Option A."),
        ("D3", "A. Bath (attached)", "Bed Room 1", "A. Bath", "2'6\"", "Same as Option A."),
        ("D4", "Bed Room 2", "Dining", "Bed Room 2", "3'", "Opens straight off the 13'-wide part of dining, not off a pocket."),
        ("D5", "C. Bath (common)", "Basin recess", "C. Bath", "2'6\"", "Inside the shallow basin recess, hinged against the side wall."),
        ("D6", "Kitchen", "Dining", "Kitchen", "2'6\"", "Corner by Bed Room 3; the first 2'6\" of the kitchen's right wall is kept free for the open leaf."),
        ("D7", "Bed Room 3", "Dining", "Bed Room 3", "3'", "Opens straight off the 13'-wide part of dining."),
        ("—", "Arch", "Drawing", "Dining", "7' open", "Same as Option A."),
        ("—", "Half wall + glass", "Kitchen", "Dining", "4'9\" wide", "Solid counter-height wall with fixed glass above: the cook sees dining, smells stay in."),
    ],
    "opens": [("h", 10, 14, 7.75, "liv"), ("h", 11, 21.5, 11.5, "liv"), ("h", 6, 11, 15.5, "bed")],
    "gaps": [("v", 12.5, 19.5, 21.5)],
    "glass": [(14.5, 19.25, 7.75)],
    "front_open": None,
    "slider": (6.5, 10.0),
    "win_h": [(25.5, 30.5, 0), (15.5, 19.5, 0), (10.8, 12.4, 0), (3, 7.5, 0),
              (22.4, 24.4, 26), (12.5, 19.5, 26), (1.0, 4.5, 26)],
    "win_v": [(2, 7, 33), (15, 20.5, 33), (3, 8, 0), (12, 14.5, 0), (16.5, 20.5, 0), (22.5, 24.5, 0)],
    "furniture": [
        ("bed", 0.6, 0.3, 5.6, 6.8, "N"), ("lamp", 5.8, 0.3, 7.3, 1.8), ("wardrobe", 7.8, 0.3, 9.8, 5.8, 3, "W"),
        ("bed", 27.8, 0.3, 32.8, 6.8, "N"), ("lamp", 26.0, 0.3, 27.5, 1.8), ("wardrobe", 23.2, 0.3, 25.2, 5.8, 3, "E"),
        ("pan", 12.25, 0.2, 13.75, 2.2, "N"), ("shower", 10.2, 0.2, 11.8, 2.4), ("basin", 10.1, 6.15, 10.9, 7.6),
        ("counter", 14.2, 0.2, 22.8, 2.0), ("stove_h", 18.5, 0.35, 21.5, 1.85),
        ("counter", 14.2, 2.0, 16.0, 5.5), ("sink_v", 14.3, 2.3, 15.9, 5.2), ("fridge", 21.1, 2.2, 22.8, 4.0),
        ("cabinet", 11.2, 12.0, 12.7, 15.5), ("dining", 14.75, 18.8, 17.75, 24.3),
        ("wc", 0.2, 11.6, 1.6, 13.4, "W"), ("shower", 4.2, 11.6, 5.8, 13.0), ("basin", 0.2, 13.8, 1.0, 15.3),
        ("wardrobe", 6.5, 11.6, 10.5, 13.6, 2, "S"),
        ("bed", 0.2, 20.0, 6.7, 25.0, "W"), ("lamp", 0.2, 17.8, 1.7, 19.3),
        ("showcase", 24.25, 11.7, 30.25, 13.2),
        ("sofa", 30.9, 14.0, 32.8, 20.5, "E", 3), ("coffee", 25.2, 16.6, 28.8, 19.8), ("sofa", 21.7, 20.3, 23.6, 24.8, "W", 2),
        ("shoes", 29.6, 24.6, 32.6, 25.75),
    ],
    "why": [
        ("Bigger kitchen, no narrow space", "Kitchen grows sideways to 9' × 7'9\" (70 sft, +14.5 sft). Bed room doors still open straight off dining, so there is no pocket or corridor."),
        ("Better kitchen layout", "L counter: sink on the wall shared with the common bath (short plumbing), stove on the back wall, full-size fridge beside it, not opposite the stove."),
        ("Semi-open front", "A solid half wall with fixed glass above lets the cook see dining; the hinged door keeps cooking smells in."),
        ("Big drawing room, same master", "Drawing 11'6\" × 14'6\"; the master stays 135 sft and is now clearly the largest bed room."),
        ("Bigger dining", "Dining grows to 201 sft, with a 13'-wide open area in front of the kitchen and the bed room doors."),
    ],
    "watch": [
        "Bed Rooms 2 and 3 each lose 1' of width: both become 10' × 11'6\" (115 sft), still room for a 5' bed and a 2' wardrobe.",
        "The dining walls get small 1' and 1'6\" steps where the wide back part meets the front part.",
        "Fit a hood ducted outdoors and keep the kitchen window openable for Bangladeshi frying.",
    ],
}
