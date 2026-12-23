# E. Short-circuit study and the mount I would accept

**Verdict: take the steel out.** The three worst faults bypass both FETs and fuse. Two of them have nothing to do with the screws, so a new mount alone won't fix them.

Gaps are measured on the board file and `flat2.py`, nominal size. All 15 faults: `FMEA.csv`. Picture: `worst_spots.png` (copper thickness exaggerated).

## What protects what
- Order: cells, F102 fuse (15 A), FETs, PACK_P. The shunt sits between pack minus and GND.
- **Nothing** stops a short from a can, strip or bare cell joint to another can or to GND.
- CELL_P to GND: only F102, whose [break rating is 50 A](https://www.lcsc.com/product-detail/C42463217.html).
- PACK_P to GND: the gauge trips in about 135 µs, but only once it is programmed.
- PACK_P to a middle can: skips the shunt, so the gauge's short trip is blind.
- **Current (estimate):** about 260 A hard short at 14 mΩ per cell, up to 440 A at 8 mΩ. With 20 mΩ of contact: 117 A (one cell) to 205 A (four).
- Cans: cell 1 is 0 V, cell 2 is 4.2 V, cell 3 is 8.4 V, cell 4 is 12.6 V.

## Present design, worst first
| # | Fault | Gap now | Stopped by |
|---|---|---|---|
| 1 | Middle can → nut → screw head → GND | 0.17 mm + wrap, then solder mask | Nothing |
| 2 | Strip on a + end → its own can edge | Wrap, plus a ring if fitted | Nothing |
| 3 | Can to neighbour can | 0.50 mm, but each can can move 0.30 mm | Nothing |
| 4 | 4P wire in the wrong hole | 3.3 mm hole to hole | Nothing; thin wire burns |
| 5 | Back capacitors, USB shells, solder tails → middle cans | 0.93, 1.75, 2.17 mm less tail | Nothing for GND |
| 6 | Loose metal on the open strips | No cover | Nothing |
| 7 | Head bridges PACK_P and GND, one fault | Solder mask only | Gauge |

- **Row 1** is worst at y 8.6, z 68: 4.0 mm² of GND under the head, two cells.
- **Row 2:** the older build notes ask for insulating rings on the + ends. I found no mention in the flat pack folder.
- **Row 5:** one older drop run had mid-board sagging 0.6 mm toward the cells.

## Acceptance rules for any mount
1. No metal in the mount. If metal stays: no path from copper to can even with one part broken or missing.
2. Any metal to a can: at least 1.0 mm at worst tolerance, or 0.5 mm of solid plastic. (my judgement)
3. Unfused pairs: two separate layers of different materials. Solder mask doesn't count. Cell wrap counts only where nothing presses on it. [NASA JSC-20793 5.1.3(i)](https://standards.nasa.gov/sites/default/files/standards/JSC/D/0/jsc-20793_revd.pdf) wants adjacent layers unlike.
4. One failure never makes a short. (same source, 4.1.1b)
5. In the worst drop: at least 0.3 mm left between any back part or joint and a can. Solder tails 1.0 mm at most. (my judgement)
6. Neighbouring cans: at least 0.2 mm solid sheet, full length.
7. Wires fixed, not pinched, not rubbing on terminals or edges (5.1.3h).
8. Stress on mount plastic at most half of yield. No clamp force needed after 5 years.
9. Safe with the gauge blank or dead.
10. **Checks:** count parts in and out; loupe every wrap; check wires against the hole map before soldering; drop a dummy pack, then shake, open and recheck.

## Concept: loose nylon pillars, caught by the cup
**How:** The board lies on today's holder pads. A PA12 pillar (4.4 mm wide, 3.55 mm tall) stands on the front at each slot. Its 2.4 x 2.0 mm nib fits the slot; a thinner 1.7 x 1.6 mm end sits loose in the holder. The cup wall is 0.25 mm in front, so nothing can come out. Two small pads on the cup wall serve the lower pair.

- **Metal:** none. A broken pillar is only plastic, so the mount can't cause a short.
- **CAD check:** no clashes; slides in; 0.63 mm to cells, 0.19 mm to R313 at worst shift.
- **Loads (estimates, 330 N; PA12 yield about 48 MPa):**

| Direction | Path | Stress |
|---|---|---|
| Front | 4 pillars, 10.5 mm² each | 8 MPa, 16 if only two carry |
| Back | Holder pads | Under 5 MPa |
| ±y | Holder shoulders, about 13 mm² | 26 MPa, over rule 8; make them longer |
| +z | Lid | Low |
| -z | Bottom shelf, 49 mm² | 7 MPa |

- **Height:** the lid sets it. A 1 mm soft strip on a lowered shelf takes the ±0.5 mm (not modelled).
- **Assembly:** board on, tape, solder wires, drop in pillars, slide into cup. Removable, except for wires and gel.
- **Buy:** nothing. **Weight:** under 0.5 g. **Print:** pillars solid.
- **Weak point:** the board can rattle 0.25 mm. A thin TPU cap on each pillar would stop that.
- **Scores:** safety 9, strength 7, assembly 8, tolerance 8, rework 8.

**Runner-up:** the same, with nylon M2 screws as a bench hold only.

## Cheap extra layers (do these with any mount)
1. 0.25 mm fish paper between neighbouring cans, three strips.
2. Fish paper rings on all four + ends. Write them into the steps.
3. 0.25 mm fish paper on the two middle cans, outside the gel area.
4. Kapton over the strips after welding, both ends.
5. Trim, then two Kapton layers over the back joints at the bottom edge.
6. Sleeve the TS2 pair where it passes PACK+ (0.32 mm apart).
7. Wire colours and a printed hole map.
