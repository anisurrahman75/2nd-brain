"""Three draft layouts for the 33' x 26' house (same plot, same main gate).

Each draft is plain data: rooms, balcony, doors, windows and furniture in
house feet as seen from the road (x 0 = left wall on the side-garden side,
y 0 = back wall, y 26 = front wall). generate-drafts.py draws them.

Fixed for every draft: 33' x 26' footprint, 13' side garden with the steel
stair, 2' gaps at the back and right, 22' front space, main gate and walkway
centred at house x 13.5-17.5, car parking at the front left.

Owner's rules: 3 bed rooms and 2 toilets; the master bed room has both the
balcony and the attached toilet; one toilet sits between two rooms and the
other is somewhere else; drawing and dining are near-square; no dressing
room or store; no small rooms.

A room tuple is (x0, y0, x1, y1, type, NAME, size, label position). A tuple
with an empty NAME and size "@PARENT" is a wardrobe nook that belongs to
that room (no wall between them; its area counts towards the room).
"""

DRAFTS = [
    {
        "id": "draft-1",
        "name": "Draft 1 · Central foyer",
        "concept": "Master bed room at the front left with the balcony. Its toilet sits between it and Bed Room 2. "
                   "The common toilet is across the house, off the dining room. Steps lead into a foyer, with dining behind it and the drawing room to the right.",
        "rooms": [
            (0, 0, 12, 11, "bed", "BED ROOM 2", "12' × 11'", (5.5, 8.8)),
            (0, 11, 6, 15.5, "wet", "A. TOILET", "6' × 4'6\"", (3.9, 15.15, "n")),
            (6, 11, 12, 15.5, "bed", "", "@BED ROOM 1", None),
            (0, 15.5, 12, 26, "bed", "BED ROOM 1", "12' × 10'6\" + 6' × 4'6\" nook", (6.5, 17.9)),
            (12, 0, 21, 7.5, "svc", "KITCHEN", "9' × 7'6\"", (16.5, 3.4)),
            (12, 7.5, 21, 19, "liv", "DINING", "9' × 11'6\"", (16.5, 17.6)),
            (12, 19, 21, 26, "liv", "FOYER", "9' × 7'", (15.5, 20.6)),
            (21, 0, 33, 11, "bed", "BED ROOM 3", "12' × 11' + 6' × 4'6\" nook", (27.5, 8.8)),
            (21, 11, 27, 15.5, "wet", "C. TOILET", "6' × 4'6\"", (23.4, 15.1, "n")),
            (27, 11, 33, 15.5, "bed", "", "@BED ROOM 3", None),
            (21, 15.5, 33, 26, "liv", "DRAWING", "12' × 10'6\"", (26.8, 16.9)),
        ],
        "master": "BED ROOM 1",
        "balcony": (0, 26, 11.5, 30, "BED ROOM 1"),
        "doors": [
            ("vb", 7.6, 10.4, 12, -1),                               # bed room 2 from dining
            ("vb", 11.6, 14.4, 12, -1),                              # bed room 1 (master) from dining, via its wardrobe nook
            ("v", 11.5, 14, 6, -1),                                  # A. toilet from bed room 1
            ("h", 13, 15.5, 7.5, -1),                                # kitchen from dining
            ("vb", 7.6, 10.6, 21, 1),                                # bed room 3 from dining
            ("v", 12, 14.5, 21, 1),                                  # C. toilet from dining
            ("v", 20.0, 21.75, 21, 1), ("vb", 21.75, 23.5, 21, 1),   # double door foyer -> drawing
        ],
        "opens": [("h", 6, 12, 15.5, "bed"), ("h", 27, 33, 11, "bed")],          # wardrobe nooks open to their rooms
        "gaps": [("h", 13.0, 20.0, 19)],                           # wide arch foyer -> dining
        "front_open": (12.5, 20.5),
        "slider": (7.5, 11.0),
        "win_h": [(3, 8, 0), (14, 19, 0), (24.5, 29.5, 0), (24, 30, 26)],
        "win_v": [(2, 7, 0), (12, 14.5, 0), (16, 18.5, 0), (3, 8, 33), (12, 14.5, 33), (18, 23, 33)],
        "furniture": [
            ("bed", 0.6, 0.3, 6.1, 6.8, "N"), ("lamp", 6.3, 0.3, 8.0, 2.0), ("wardrobe", 10.0, 0.4, 11.8, 6.0, 3, "W"),
            ("wc", 0.2, 11.2, 1.8, 13.4, "W"), ("shower", 0.2, 13.6, 2.0, 15.3), ("basin", 2.2, 11.15, 3.6, 11.95),
            ("wardrobe", 6.2, 11.2, 9.0, 12.9, 2, "S"),
            ("bed", 0.3, 19.8, 7.0, 25.3, "W"), ("lamp", 0.3, 17.9, 2.0, 19.6),
            ("counter", 12.2, 0.2, 20.8, 2.0), ("stove_h", 13.0, 0.35, 16.0, 1.85), ("sink", 17.0, 0.35, 20.3, 1.85),
            ("fridge", 19.1, 5.4, 20.8, 7.3),
            ("dining", 14.8, 10.5, 18.2, 15.5),
            ("cabinet", 19.1, 19.2, 20.8, 21.6),
            ("bed", 27.3, 0.3, 32.8, 6.8, "N"), ("lamp", 25.5, 0.3, 27.1, 2.0), ("wardrobe", 27.2, 13.6, 32.8, 15.3, 3, "N"),
            ("wc", 25.4, 11.2, 26.8, 13.4, "E"), ("shower", 25.4, 13.6, 26.8, 15.3), ("basin", 22.0, 11.1, 23.6, 11.9),
            ("sofa", 31.0, 17.0, 32.8, 23.5, "E", 3), ("sofa", 24.5, 24.0, 28.5, 25.8, "S", 2), ("coffee", 25.5, 18.5, 28.8, 21.8),
        ],
        "good": ["Master bed room (12' × 10'6\" plus a wardrobe nook): balcony, side-garden window, attached toilet.",
                 "A. Toilet sits between the master and Bed Room 2; C. Toilet is on the other side, off dining.",
                 "Near-square dining (9' × 11'6\") and drawing (12' × 10'6\"); no corridors.",
                 "Foyer behind the steps: wide arch to dining, double door to the drawing room."],
        "watch": ["C. Toilet has no outside wall, so it needs a ducted exhaust fan.",
                  "Kitchen and dining look onto the 2' back gap; use a cooker hood."],
    },
    {
        "id": "draft-2",
        "name": "Draft 2 · Master at the front right",
        "concept": "Master bed room at the front right with the balcony; its toilet sits between it and Bed Room 3. "
                   "The common toilet is on the left, between Bed Room 2 and the drawing room. Near-square drawing (12' × 10') and dining (9' × 11'6\").",
        "rooms": [
            (0, 0, 12, 11.5, "bed", "BED ROOM 2", "12' × 11'6\" + 6' × 4'6\" nook", (5.5, 9.2)),
            (0, 11.5, 6, 16, "bed", "", "@BED ROOM 2", None),
            (6, 11.5, 12, 16, "wet", "C. TOILET", "6' × 4'6\"", (9.9, 15.4, "n")),
            (0, 16, 12, 26, "liv", "DRAWING", "12' × 10'", (6.5, 17.4)),
            (12, 0, 21, 7.5, "svc", "KITCHEN", "9' × 7'6\"", (16.5, 3.4)),
            (12, 7.5, 21, 19, "liv", "DINING", "9' × 11'6\"", (16.5, 17.6)),
            (12, 19, 21, 26, "liv", "FOYER", "9' × 7'", (15.5, 20.6)),
            (21, 0, 33, 11, "bed", "BED ROOM 3", "12' × 11'", (27.5, 8.8)),
            (21, 11, 27, 15.5, "bed", "", "@BED ROOM 1", None),
            (27, 11, 33, 15.5, "wet", "A. TOILET", "6' × 4'6\"", (29.0, 15.1, "n")),
            (21, 15.5, 33, 26, "bed", "BED ROOM 1", "12' × 10'6\" + 6' × 4'6\" nook", (24.7, 21.2)),
        ],
        "master": "BED ROOM 1",
        "balcony": (21.5, 26, 33, 30, "BED ROOM 1"),
        "doors": [
            ("vb", 7.6, 10.4, 12, -1),                               # bed room 2 from dining
            ("v", 12, 14.5, 12, -1),                                 # C. toilet from dining
            ("h", 13, 15.5, 7.5, -1),                                # kitchen from dining
            ("vb", 7.6, 10.6, 21, 1),                                # bed room 3 from dining
            ("vb", 11.6, 14.4, 21, 1),                               # bed room 1 (master) from dining, via its wardrobe nook
            ("vb", 11.5, 14, 27, 1),                                 # A. toilet from bed room 1
            ("v", 20.0, 21.75, 12, -1), ("vb", 21.75, 23.5, 12, -1),   # double door foyer -> drawing
        ],
        "opens": [("h", 0, 6, 11.5, "bed"), ("h", 21, 27, 15.5, "bed")],         # wardrobe nooks open to their rooms
        "gaps": [("h", 13.0, 20.0, 19)],                           # wide arch foyer -> dining
        "front_open": (13.0, 20.0),
        "slider": (21.8, 25.0),
        "win_h": [(3, 8, 0), (14, 19, 0), (25, 30, 0), (3, 9, 26), (28.5, 31.8, 26)],
        "win_v": [(2, 7, 0), (12.5, 15, 0), (18, 23, 0), (3, 8, 33), (12, 14.5, 33), (18, 23, 33)],
        "furniture": [
            ("bed", 0.6, 0.3, 6.1, 6.8, "N"), ("lamp", 6.3, 0.3, 8.0, 2.0), ("wardrobe", 0.2, 14.2, 5.8, 15.8, 3, "N"),
            ("wc", 6.2, 11.7, 7.8, 13.9, "W"), ("shower", 6.2, 14.1, 8.0, 15.8), ("basin", 8.2, 11.6, 9.4, 12.4),
            ("sofa", 0.2, 17.5, 2.1, 24.0, "W", 3), ("sofa", 3.5, 24.0, 7.5, 25.8, "S", 2), ("coffee", 4.5, 19.0, 7.5, 22.5),
            ("counter", 12.2, 0.2, 20.8, 2.0), ("stove_h", 13.0, 0.35, 16.0, 1.85), ("sink", 17.0, 0.35, 20.3, 1.85),
            ("fridge", 19.1, 5.4, 20.8, 7.3),
            ("dining", 14.8, 10.5, 18.2, 15.5),
            ("cabinet", 19.1, 19.2, 20.8, 21.6),
            ("bed", 27.3, 0.3, 32.8, 6.8, "N"), ("lamp", 25.5, 0.3, 27.1, 2.0), ("wardrobe", 21.2, 0.4, 23.0, 5.5, 3, "E"),
            ("wardrobe", 23.5, 11.2, 26.8, 12.9, 2, "S"),
            ("wc", 31.2, 11.2, 32.8, 13.4, "E"), ("shower", 31.0, 13.6, 32.8, 15.3), ("basin", 28.6, 11.15, 30.2, 11.95),
            ("bed", 27.0, 19.5, 32.5, 25.8, "S"), ("lamp", 25.3, 24.1, 26.9, 25.8),
        ],
        "good": ["Master at the front right (12' × 10'6\" plus a wardrobe nook): balcony over the lawn, attached toilet.",
                 "A. Toilet sits between the master and Bed Room 3; C. Toilet is on the opposite side.",
                 "Near-square drawing room (12' × 10') by the side garden, and dining (9' × 11'6\") in the middle.",
                 "Foyer behind the steps: wide arch to dining, double door to the drawing room."],
        "watch": ["C. Toilet has no outside wall, so it needs a ducted exhaust fan.",
                  "Kitchen is at the back, facing the 2' gap; use a cooker hood."],
    },
    {
        "id": "draft-3",
        "name": "Draft 3 · Drawing and dining side by side",
        "concept": "Master bed room on the garden side, with its toilet between it and Bed Room 2. "
                   "Drawing (10' × 13') and dining (10' × 13') are two rectangles joined by a wide arch, and the main door opens straight off the porch. "
                   "The common toilet and a big kitchen are on the right.",
        "rooms": [
            (0, 0, 11.5, 11, "bed", "BED ROOM 2", "11'6\" × 11'", (5.0, 8.9)),
            (0, 11, 6.5, 15.5, "wet", "A. TOILET", "6'6\" × 4'6\"", (4.2, 15.15, "n")),
            (6.5, 11, 11.5, 15.5, "bed", "", "@BED ROOM 1", None),
            (0, 15.5, 11.5, 26, "bed", "BED ROOM 1", "11'6\" × 10'6\" + 5' × 4'6\" nook", (6.2, 17.7)),
            (11.5, 0, 21.5, 13, "liv", "DINING", "10' × 13'", (16.5, 11.6)),
            (11.5, 13, 21.5, 26, "liv", "DRAWING", "10' × 13'", (16.5, 15.0)),
            (21.5, 0, 33, 11.5, "bed", "BED ROOM 3", "11'6\" × 11'6\" + 5'6\" × 4'6\" nook", (27.4, 9.3)),
            (21.5, 11.5, 27.5, 16, "wet", "C. TOILET", "6' × 4'6\"", (23.55, 14.85, "n")),
            (27.5, 11.5, 33, 16, "bed", "", "@BED ROOM 3", None),
            (21.5, 16, 33, 26, "svc", "KITCHEN", "11'6\" × 10'", (26.3, 19.5)),
        ],
        "master": "BED ROOM 1",
        "balcony": (0, 26, 11.5, 30, "BED ROOM 1"),
        "doors": [
            ("vb", 7.6, 10.4, 11.5, -1),                             # bed room 2 from dining
            ("vb", 11.6, 14.4, 11.5, -1),                            # bed room 1 (master) from dining, via its wardrobe nook
            ("v", 11.5, 14, 6.5, -1),                                # A. toilet from bed room 1
            ("vb", 7.6, 10.6, 21.5, 1),                              # bed room 3 from dining
            ("v", 12, 14.5, 21.5, 1),                                # C. toilet from the dining / drawing
            ("v", 17, 20, 21.5, 1),                                  # kitchen from the drawing room
            ("ho", 13.5, 15.5, 26, -1), ("hbo", 15.5, 17.5, 26, -1),     # double main door off the porch
        ],
        "opens": [("h", 6.5, 11.5, 15.5, "bed"), ("h", 27.5, 33, 11.5, "bed")],  # wardrobe nooks open to their rooms
        "gaps": [("h", 13.0, 20.0, 13)],                           # wide arch dining <-> drawing
        "front_open": None,
        "porch_steps": True,
        "slider": (7.2, 10.8),
        "win_h": [(3, 8, 0), (14, 19, 0), (24, 29, 0), (24, 30, 26), (18.6, 20.8, 26)],
        "win_v": [(2.5, 7, 0), (12, 14.5, 0), (17, 21, 0), (3, 8, 33), (12.5, 14.5, 33), (18, 23, 33)],
        "furniture": [
            ("bed", 0.6, 0.3, 6.1, 6.8, "N"), ("lamp", 6.3, 0.3, 8.0, 2.0), ("wardrobe", 9.6, 0.4, 11.3, 5.5, 3, "W"),
            ("wc", 0.2, 11.2, 1.8, 13.4, "W"), ("shower", 0.2, 13.6, 2.0, 15.3), ("basin", 2.3, 11.15, 3.7, 11.95),
            ("wardrobe", 6.7, 11.2, 9.0, 12.9, 2, "S"),
            ("bed", 0.3, 19.3, 6.8, 24.8, "W"), ("lamp", 0.3, 17.4, 2.0, 19.1),
            ("dining", 15.0, 3.5, 18.0, 8.5),
            ("sofa", 11.9, 16.5, 13.8, 23.0, "W", 3), ("sofa", 19.6, 21.0, 21.4, 24.5, "E", 2), ("coffee", 15.2, 18.0, 18.2, 21.0),
            ("bed", 26.8, 0.3, 32.3, 6.8, "N"), ("lamp", 25.0, 0.3, 26.6, 2.0), ("wardrobe", 27.7, 13.9, 32.8, 15.8, 3, "N"),
            ("wc", 25.6, 11.7, 27.3, 13.9, "E"), ("shower", 25.6, 14.1, 27.3, 15.8), ("basin", 22.0, 15.0, 23.6, 15.85),
            ("counter", 31.1, 16.2, 32.8, 25.8), ("stove", 31.25, 19.0, 32.75, 22.2),
            ("counter", 24.5, 24.0, 31.1, 25.8), ("sink", 26.0, 24.15, 29.2, 25.65), ("fridge", 21.7, 21.5, 23.4, 23.4),
        ],
        "good": ["Master bed room on the garden side (11'6\" × 10'6\" plus a wardrobe nook): balcony, side window, attached toilet.",
                 "A. Toilet sits between the master and Bed Room 2; C. Toilet is on the opposite side.",
                 "Drawing and dining are two 10' × 13' rectangles joined by a wide arch.",
                 "Biggest kitchen (11'6\" × 10') with front and side windows."],
        "watch": ["The main door opens straight into the drawing room; there is no separate foyer.",
                  "The steel stair passes the Bed Room 1 and A. Toilet windows; use frosted or tinted glass."],
    },
]
