# Drop benchmark: today's pack against the flat pack (2026-12-22)

Goal: a fair ranking of the two designs, and the weak spots of each. No result has been checked against a real drop yet, so the absolute numbers are only estimates.

## What stays the same in both models
- Solver: OpenCourant, full 3D explicit, on Logan's PC. Same version, material data, damping, contact settings, friction, mesh sizes and floor.
- Board: the current script-built board, with the same part models. The board file is not edited.
- Mass: each pack keeps its own real mass. Don't equalise it.
- Drop: 1 m onto a rigid floor, 4.43 m/s, run past the rebound peak.
- Peaks: the same filter for both, with the filter named next to each number.

## Geometry
- Today's pack: current master. Run 9 from 2026-11-11 is out of date, because the board, the USB-C bores, the cap posts and the board columns have changed since. Run it again.
- Flat pack: this commit. `python3 concepts/export_parts.py OUTDIR` writes every part at its assembled place.

## Runs
| Set | Runs |
|---|---|
| A. Both in MJF PA12 | Back face, board face, narrow side, port end, port-end corner. 5 drops x 2 packs |
| B. Flat pack in printed PETG | The worst two or three drops from A. 38 MPa tensile along the layers, less across them. State the value used |
| C. Finer mesh | One drop per pack, the one with the closest result |

Start with one drop per pack and check before the long batch:
1. Hourglass energy and added mass under about 5 %.
2. Total energy stays level, and the momentum change fits 4.43 m/s plus the rebound.
3. No initial overlap between parts, and the core rests where it should.

## What to compare
- Peak g of the cells and of the board
- Board strain, and strain near the USB-C ports
- Smallest gap from board parts to the wall and to the cells
- Force on each cell
- Plastic strain in the cup, lid, ribs and screw ears
- Force in each screw
- How far the lid lifts at the seal line, over time
- For the flat pack: sideways movement of the ports against the lid, and force on the two pins
- Bumper crush, and floor force

A difference smaller than the change seen in set C counts as a tie.

## Checking the model against reality
Drop a print with dummy cells of the right weight and a small accelerometer, from 0.3 m and then 1 m, onto the same faces. Compare peak g and pulse length with the model. Until that is done, use the numbers for ranking only.
