# Seal test box, print and test guide (2026-12-22)

The flat pack at full depth, cut down from 101 to 67 mm wide. It holds a real P0 board where the final box will, with no cells. The port openings, port lips, rim lip and five lid screw posts match the real design. It tests the seals only, not strength or heat.

## Files
- `seal_test_box.3mf`: the cup, the lid and the board carrier. The cup and the lid are each one object with two parts, "rigid" and "soft".
- `stl/`: the same parts as separate STLs, in case the 3MF loads without its parts. Load the rigid and soft STL of a piece together and answer Yes when asked to load them as one object with multiple parts.

## Print
| Setting | Value |
|---|---|
| Nozzle, layer height | 0.4 mm, 0.2 mm |
| Rigid parts | PETG, dried first. It bonds to TPU better than PLA does, and it's what the real box would use. PLA also works for a first fit check |
| Watertight settings for the rigid parts | 5 walls, 100 % fill, nozzle 5 to 10 °C above the preset, flow 5 % above the preset, slow outer wall |
| Soft parts | TPU, the softest your printer feeds well (about 75A to 85A) |
| Lid | As placed, inner face on the bed. A smooth plate matters, because that face is the sealing surface |
| Carrier | Standing up as placed, with a 5 mm brim |
| Seam on the rim lip | At one corner, not on a straight side |
| Supports | None |

If the soft and rigid parts don't bond, print the soft STLs on their own and glue them in.

## Also needed
Four M2 x 8 screws, five M2.5 x 8 screws, dry tissue and calipers. Try it dry first. If it leaks, try again with a thin smear of the Super Lube on the lips.

## Test
Use a spare board, not one you are still running tests on. Nothing may be connected to it: no cells, no cables, no supply.

1. Measure the rubber ring on both ports of each board you have. The drawing says 10.35 x 4.57 mm, give or take 0.30 mm. Pick the board with the smallest rings and the one with the largest.
2. Screw the board to the four posts of the carrier, ports up. Tuck dry tissue behind the board.
3. Slide it into the cup until the carrier stands on the floor. The ports are on the side with only two lid screws.
4. Press the lid over the ports and do up the five screws until the lid stops on the posts. The soft port lips should bend outward evenly around both rings.
5. Spray it from every side for 3 minutes with a hose from about 3 m.
6. Dry the outside before you open it. Note whether the tissue or the board is wet, and where.
7. Repeat with the second board.

If a board gets wet, let it dry completely before you power it.

A leak at the smaller rings only means the lip holes need to be tighter. A torn or folded lip at the larger rings means they need to be looser. If it leaks with both boards at the same place, look at the rim, a screw or the wall.
