# House Plan v2-rotated (reference plan turned 90°)

An alternative to version 1, kept for reference (it was "v2" before the current [`../v2/`](../v2/README.md)).

v2 uses the reference plan I chose (23'3" × 32'1": two bedrooms across the
top, kitchen / dining / two toilets in the middle, drawing, entry stair and
Bed Room 1 at the bottom). It is turned 90° to the left and stretched to my
33' × 26' house. Every room keeps its neighbours, doors, windows and
furniture. The plot, the steel stair in the 13' side garden and the balcony
carry over from v1.

![v2 floor plan](ground-floor-plan.svg)

## Layout

Road at the bottom; left and right as seen from the road.

```text
                         BACK (2' gap)
 ┌────────────┬──────┬──────┬─────────────┐
 │ Bed Room 2 │  C.  │  A.  │ Bed Room 1  │
 │  12 × 13   │Toilet│Toilet│ 12 × 11'6"  │
 │            ├──────┴──────┼────┬────────┤
 │            │ Dining      │    │Kitchen │
 ├────────────┤ 9 × 11      │    │7 × 7'6"│
 │ Bed Room 3 ├───────┬─────┴────┴────────┤
 │  12 × 13   │ Entry │ Drawing  14 × 7   │
 │            │ steps │                   │
 └────────────┴───────┴───────────────────┘
   BALCONY      porch
 ══════════════ gate ══════ ROAD ══════════
```

## Room schedule

Wall centre to centre, width × depth.

| Room                           | Size        | Area (sft) |
| ------------------------------ | ----------- | ---------: |
| Bed Room 1 (master)            | 12' × 11'6" |        138 |
| Bed Room 2                     | 12' × 13'   |        156 |
| Bed Room 3                     | 12' × 13'   |        156 |
| Dining (with 5' × 7'6" alcove) | 9' × 11'    |      136.5 |
| Drawing                        | 14' × 7'    |         98 |
| Kitchen                        | 7' × 7'6"   |       52.5 |
| Entry with steps               | 7' × 7'     |         49 |
| A. Toilet (attached)           | 4'6" × 8'   |         36 |
| C. Toilet (common)             | 4'6" × 8'   |         36 |
| **House**                      | 33' × 26'   |    **858** |

## Notes

- Changes after the first v2: kitchen moved next to Bed Room 1, the entry
  steps (the photo's stair) moved to the middle of the front with the porch,
  walkway and gate, and Bed Room 1 is 12' × 11'6".
- The toilets sit on the back wall with only a 2' gap: use high ventilators
  and exhaust fans.
- The balcony is off Bed Room 3 because Bed Room 1 is at the back.

## Files

- `ground-floor-plan.svg` — floor plan
- `house-view.svg` — 3D sketch from the road
- `house-plan.html` — plan page with schedule and notes
- `house-3d.html` — interactive 3D tour
- `house-plan.pdf` — 8-page A4 print version
- `generate-plan.py` — redraws all of the above: `python3 duplex/v2/generate-plan.py`
