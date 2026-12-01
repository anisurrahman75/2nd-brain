# Side Garden House Plan v2

Version 2 of [`../README.md`](../README.md) (v1 is unchanged): the master
bedroom and Bedroom 3 are 13' wide instead of 13'3", and Bedroom 2 is
11'9" × 12' instead of 11'9" × 13'. The freed space makes the drawing room
11'9" × 14', dining 8'3" wide, and both baths 6'6" × 4'6".

Single-storey plan for my house (no upper floor), with a full boundary wall.
Standing on the road and facing the house:

- the house's front and back walls are 33', and its side walls are 26'
- 22' open space in front, 13' side garden on the left (holds the steel
  stair), 2' at the back, 2' on the right
- (from inside the house looking at the road, the 13' garden is on my right)
- those gaps add up to a 48' × 50' plot; I said 50' × 60' overall, so confirm

![Ground floor plan](ground-floor-plan.svg)

## How it will look

![3D view from the road](house-view.svg)

## Requirements

- 3 bedrooms, one with an attached washroom and a balcony
- 2 washrooms in total
- Drawing and dining
- Outside stair made of steel (to the roof)

## Layout

Road at the bottom; left and right as seen from the road.

```text
                    BACK (boundary, 2' gap)
 ┌─────────┬──────────────┬─────────┬───────────┬─┐
 │  side   │  Bedroom 3   │ Kitchen │ Bedroom 2 │2│
 │ garden ▲├───────┬──────┤         │           │'│
 │   13'  ▲│Bath 1 │Bath 2│ DINING  ├───────────┤ │
 │  steel ▲├───────┴──────┤  open   ·  DRAWING  │ │
 │  stair ▲│  MASTER BED  │         │           │ │
 │ landing■└──────────────┴─────────┴──door─────┘ │
 │   car     BALCONY 11'6"×4'                porch │
 │ parking      front lawn  (22')            path  │
 └══ car gate ═══════════════════════════ gate ═══┘ ROAD
   ◄─ 13' ─►◄────────────── 33' ──────────────►◄2'►
```

## Room schedule

Sizes are wall centre to centre, width × depth. With 10" outer and 5" inner
brick walls, the clear size is about 6–8" smaller each way.

| Room              | Size          | Area (sft) |
| ----------------- | ------------- | ---------: |
| Drawing           | 11'9" × 14'   |      164.5 |
| Dining + family   | 8'3" × 19'    |     156.75 |
| Master bedroom    | 13' × 11'     |        143 |
| Bedroom 2         | 11'9" × 12'   |        141 |
| Bedroom 3         | 13' × 10'6"   |      136.5 |
| Kitchen           | 8'3" × 7'     |      57.75 |
| Bath 1 (attached) | 6'6" × 4'6"   |      29.25 |
| Bath 2 (common)   | 6'6" × 4'6"   |      29.25 |
| **House**         | 33' × 26'     |    **858** |

The balcony (11'6" × 4', 46 sft) projects into the front space.

## How it works

- Dining runs front to back through the middle. All bedrooms, the kitchen and
  the common bath open off it, so there is no corridor.
- No wall between drawing and dining: the front is one open area about
  19'9" × 13'. Bedrooms 2 and 3 stay quiet at the back.
- Wet areas face the 13' side strip. Bath 1 has a window onto it and both
  baths share one wall (one plumbing shaft). Bath 2 is inside and needs an
  exhaust fan with a duct to the side strip.
- Kitchen is at the back with the counter and window on the back wall.
- The 13' side garden holds the steel stair against the house wall and still
  leaves about 9' of garden, so Bedroom 3, Bath 1 and the master bedroom get
  light and air. The stair passes the Bath 1 and master windows: frosted glass
  in Bath 1, curtains or tinted glass in the master window.
- The 2' gaps at the back and right are for ventilation and wall maintenance
  only; use high ventilators there and an exhaust fan in the kitchen.
- The 22' front space holds the porch and path, a 9' × 17'6" car space with an
  11' gate, and a lawn in front of the balcony.

## Outside steel stair

| Item         | Spec                                                          |
| ------------ | ------------------------------------------------------------- |
| Position     | Side garden, against the house wall; climbs back → front      |
| Width        | 3'3"                                                          |
| Roof height  | 10'-0" (assumed)                                              |
| Risers       | 18 × 6⅔"                                                      |
| Treads       | 17 × 10" ≈ 14'2" run                                          |
| Top landing  | 3'3" × 3'6" at roof level; roof parapet at least 3'           |
| Stringers    | MS channel (e.g. 150 mm), RCC footing at base, bolted to slab |
| Treads       | MS chequered plate with angle frame                           |
| Railing      | 3' MS railing, red-oxide primer and enamel paint              |

## Open questions

- Gaps add up to 48' × 50', not the 50' × 60' I mentioned; confirm on site.
  Check local setback rules (RAJUK if in Dhaka).
- Dining is 8'3" wide. Baths are 4'6" deep, which is the practical minimum.
- A civil engineer must set the column grid and size the stair steel.

## Files

- `ground-floor-plan.svg` — the floor plan
- `house-view.svg` — 3D sketch of the finished house from the road
- `house-plan.html` — full page with plan, schedule and notes
- `house-plan.pdf` — 8-page A4 print version: plan, schedule and notes, 3D
  sketch, outside views, dollhouse, every room and both washrooms
- `house-3d.html` — interactive 3D model (three.js): outside views, dollhouse,
  and a camera inside every room; `generate-plan.py` writes its model data
- `generate-plan.py` — redraws the plan: `python3 duplex/v2/generate-plan.py`
  (writes the SVG and refreshes the plan inside the HTML page)
