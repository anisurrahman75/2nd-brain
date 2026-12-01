"""v4 large (40' x 28') verandah house, kept for reference; the active design is fresh.py (33' x 26').

Brief: entrance from the road; 3 bed rooms; 2 baths (one attached to the
master, one common, kept apart); kitchen; a balcony; drawing and dining as
large and square as possible; no corridors. Plot boundary 48' x 50'.

Idea: the middle of the front steps back to make a covered verandah. A guest
door opens from it into the drawing room and a family door into the
dining room. Dining is the square family hub: the kitchen, the common bath
and all three bed room doors open off it.

Coordinates: house feet as seen from the road; x 0 = left wall, y 0 = back
wall, y 28 = front wall. "outline" is the outer wall as a polygon (the
verandah notch is outside it). A room with an empty NAME and size "@PARENT"
is a wardrobe nook of that bed room.
"""

FRESH = {
    "id": "verandah-house",
    "name": "Verandah house",
    "site": {"left": 6, "right": 2, "back": 2, "front": 20, "w": 40, "d": 28,
             "car": (1.8, 10.8), "car_gate": (0.8, 11.8), "gate": (24.5, 28.5), "porch": None},
    "outline": [(0, 0), (40, 0), (40, 28), (27, 28), (27, 22), (14, 22), (14, 28), (0, 28)],
    "verandah": (14, 22, 27, 28),
    "rooms": [
        (0, 0, 14, 12, "bed", "BED ROOM 3", "14' × 12'", (6.5, 9.0)),
        (0, 12, 14, 28, "liv", "DRAWING", "14' × 16'", (7.0, 13.6)),
        (14, 0, 23, 7, "svc", "KITCHEN", "9' × 7'", (18.6, 4.0)),
        (23, 0, 27, 7, "wet", "C. BATH", "4' × 7'", (25.0, 3.4, "n")),
        (14, 7, 27, 22, "liv", "DINING", "13' × 15'", (17.0, 9.4)),
        (27, 0, 40, 11, "bed", "BED ROOM 2", "13' × 11'", (32.6, 8.6)),
        (27, 11, 33, 15.5, "bed", "", "@BED ROOM 1", None),
        (33, 11, 40, 15.5, "wet", "A. BATH", "7' × 4'6\"", (36.2, 15.1, "n")),
        (27, 15.5, 40, 28, "bed", "BED ROOM 1", "13' × 12'6\" + 6' × 4'6\" nook", (30.2, 21.0)),
    ],
    "master": "BED ROOM 1",
    "balcony": (27, 28, 40, 32, "BED ROOM 1"),
    "doors": [
        ("vb", 8, 11, 14, -1),                                   # bed room 3 from dining
        ("h", 15, 17.5, 7, -1),                                  # kitchen from dining
        ("h", 23.6, 26.1, 7, -1),                                # C. bath from dining
        ("vb", 7.5, 10.5, 27, 1),                                # bed room 2 from dining
        ("v", 11.5, 14.5, 27, 1),                                # bed room 1 (master) from dining, via its wardrobe nook
        ("vb", 11.5, 14, 33, 1),                                 # A. bath from bed room 1
        ("ho", 18.5, 20.5, 22, -1), ("hbo", 20.5, 22.5, 22, -1),     # family door: verandah -> dining
        ("vb", 23.5, 26.5, 14, -1),                              # guest door: verandah -> drawing
    ],
    "opens": [("h", 27, 33, 15.5, "bed")],
    "gaps": [("v", 13.5, 20.5, 14)],                           # 7' arch drawing <-> dining
    "front_open": None,
    "slider": (28.5, 32.5),
    "win_h": [(3, 8, 0), (17, 21, 0), (23.4, 25.0, 0), (31, 36, 0), (3.5, 9.5, 28), (34.5, 38.5, 28),
              (14.6, 17.6, 22), (23.4, 26.4, 22)],
    "win_v": [(2, 7, 0), (15, 21, 0), (3, 8, 40), (12, 14, 40), (18.5, 23.5, 40)],
    "furniture": [
        ("bed", 0.6, 0.3, 6.1, 6.8, "N"), ("lamp", 6.3, 0.3, 8.0, 2.0), ("wardrobe", 12.0, 0.4, 13.8, 6.0, 3, "W"),
        ("sofa", 0.2, 14.5, 2.1, 21.0, "W", 3), ("sofa", 3.0, 26.1, 9.0, 27.9, "S", 3), ("coffee", 4.5, 17.0, 8.5, 21.5),
        ("lamp", 0.2, 21.4, 1.8, 23.0),
        ("counter", 14.2, 0.2, 22.8, 2.0), ("stove_h", 15.0, 0.35, 18.0, 1.85), ("sink", 19.0, 0.35, 22.3, 1.85),
        ("fridge", 21.1, 5.0, 22.8, 6.8),
        ("shower", 23.2, 0.2, 24.8, 2.4), ("wc", 25.0, 0.2, 26.8, 2.4, "N"), ("basin", 25.9, 4.2, 26.8, 5.8),
        ("dining", 20.0, 11.0, 23.4, 17.0), ("cabinet", 25.2, 18.0, 26.8, 21.0),
        ("bed", 33.3, 0.3, 38.8, 6.8, "N"), ("lamp", 31.5, 0.3, 33.1, 2.0), ("wardrobe", 27.2, 0.4, 29.0, 6.0, 3, "E"),
        ("wardrobe", 30.5, 11.2, 32.8, 12.9, 2, "S"),
        ("wc", 38.2, 11.2, 39.8, 13.4, "E"), ("shower", 38.0, 13.6, 39.8, 15.3), ("basin", 34.2, 11.15, 35.8, 11.95),
        ("bed", 33.5, 19.5, 39.8, 25.0, "E"), ("lamp", 38.1, 17.6, 39.8, 19.3),
    ],
    "why": [
        ("Biggest living space", "Drawing 14' × 16' plus dining 13' × 15' is 419 sft, more than any earlier plan, and both are close to square."),
        ("No corridor", "Dining is the hub. The kitchen, the common bath and all three bed rooms open straight off it."),
        ("Guests and family apart", "The verandah has two doors: guests go into the drawing room, the family goes into dining. No bed room door faces the guests."),
        ("A real verandah", "A covered 13' × 6' sit-out between the drawing room and the master: shade, a dry place for shoes, and a calm front."),
        ("Baths apart, both with windows", "The common bath is at the back, off dining. The attached bath sits between the master and Bed Room 2, on the right wall."),
        ("Master suite", "Bed Room 1 (front right) has a wardrobe nook, the attached bath and its own balcony over the lawn."),
    ],
    "watch": [
        "The house is 1,042 sft built (40' × 28' minus the verandah); bigger than the 858 sft plans.",
        "Only 2' on the right, so the master and Bed Room 2 side windows face the boundary wall.",
        "The kitchen is 9' × 7'. It can grow into dining if you prefer an open kitchen with a counter.",
    ],
}
