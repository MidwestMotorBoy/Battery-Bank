# Seal test piece, print and test guide (2026-12-23)

The top 23 mm of the flat pack, shortened to 67 mm. The port openings, port lips, rim lip and five screw posts match the real design. It tests the seals only, not strength or heat.

## Files
- `seal_test_cup_and_lid.3mf`: the cup and the lid. Each is one object with two parts, "rigid" and "soft".
- `seal_test_ports.3mf`: three stand-in port blocks, marked with 1 dot (small), 2 dots (normal) and 3 dots (large).
- `stl/`: the same parts as separate STLs, in case the 3MF loads without its parts. Load the rigid and soft STL of a piece together and answer Yes when asked to load them as one object with multiple parts.

## Print
| Setting | Value |
|---|---|
| Nozzle, layer height | 0.4 mm, 0.2 mm |
| Rigid parts | PLA, 5 walls, 100 % fill, so water can't come through the walls |
| Soft parts | TPU, the softest your printer feeds well (about 75A to 85A) |
| Lid | As placed, inner face on the bed. A smooth plate matters, because that face is the sealing surface |
| Seam on the rim lip | At one corner, not on a straight side |
| Supports | None |

If the soft and rigid parts don't bond, print the soft STLs on their own and glue them in.

## Also needed
Five M2.5 x 8 screws, dry tissue and calipers. A thin smear of the Super Lube on the lips is worth trying second, after a dry run.

## Test
1. Measure the ring band on each stand-in, just below its tip. Targets: 10.05 x 4.27, 10.35 x 4.57 and 10.65 x 4.87 mm. Write down what you get.
2. Set the normal stand-in on its three pegs and tuck dry tissue beside it.
3. Put the lid on and do up the screws until the lid stops on the posts. The soft port lips should bend outward evenly around both rings.
4. Spray it from every side for 3 minutes with a hose from about 3 m.
5. Dry the outside before you open it. Note whether the tissue is wet, and where.
6. Repeat with the small and large stand-ins.

Small leaks and large passes: the lip holes need to be tighter. Large tears or folds the lip: they need to be looser. All three leak at the same place: look at the rim, a screw hole or the wall, not the ports.

You can also press the bare lid over the ports of a real board, to feel how it grips the real rubber rings.

The stand-in rings are hard plastic with print lines, so they are probably harder to seal than the connector's own rubber ring.
