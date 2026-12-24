# Seal test box, print and test guide (2026-12-22)

The flat pack at full depth, cut down from 104 to 72 mm wide. It holds a real P0 board where the final box will, with no cells. The port openings, port lips, port cover and double rim lip match the real design. So do the five lid screws, which are all outside the seal. It tests the seals only, not strength or heat.

## Files
- `seal_test_box.3mf`: the cup, the lid, the board carrier, the port cover, the soft feet and four locating pins (two are spares). The cup and the lid are each one object with two parts, "rigid" and "soft".
- `lid_other_sizes.3mf`: the same lid with the port holes 0.15 mm tighter and 0.15 mm looser per side. Print these only if the standard lid leaks or tears.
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
| Soft lips in the lid | Concentric fill, 100 %, elephant foot compensation on. The lip is only 3 layers thick, so gaps leak |
| Soft feet | TPU, flat as placed |
| Pins | Upright as placed, 100 % fill, with a brim. They should press into the carrier by thumb. If they don't, run a 4 mm drill through the holes by hand |
| Port cover | Prints upside down with its soft pad, as placed. Turn supports on for this piece only: under the two screw arms, inside the port window and under the lip at the front edge. All three are easy to reach |
| Seam on the two rim lips | At a corner, not on a straight side, and not the same corner for both |
| Supports | Only for the port cover, see above |

If the soft and rigid parts don't bond, print the soft STLs on their own and glue them in.

## Also needed
Nine M2 x 8 screws (four for the board, five for the lid; M2 x 10 also fit the lid), five 5 mm washers for the lid screws, dry tissue and calipers. Try it dry first. If it leaks, try again with a thin smear of the Super Lube on the lips.

## Tune the fit first
Print the lid, let it cool and measure one port opening in the soft part. It's drawn 9.25 x 3.47 mm. Bambu owners often report small holes on stock settings, so expect it to be a little small. If it's more than 0.2 mm off, use the lid from the other file that corrects it, or change the hole compensation in Bambu Studio and print again.

## Test
Use a spare board, not one you are still running tests on. Nothing may be connected to it: no cells, no cables, no supply.

1. Measure the rubber ring on both ports of each board you have. The drawing says 10.35 x 4.57 mm, give or take 0.30 mm. Pick the board with the smallest rings and the one with the largest.
2. Press two pins into the top of the carrier, pointed end up, until they stop. Slide the board between the two shoulders, ports up, with dry tissue behind it. It should fit snugly. If it's tight, shave the small ribs on the shoulders with a knife. Start the four board screws but leave them loose. Put the lid on, so its two soft sockets slip over the pins and the soft port lips bend outward evenly around both rings. Push the board up until its top edge touches the lid, then tighten the four screws. Leave the lid on.
3. Drop the soft feet into the cup, flat side down. Slide the carrier in, with the lid on it, until it stands on the feet. The ports are on the side without the dent.
4. Look at both ports from above. The lip should show the same width all round each ring. Don't push the lid sideways, because the pins decide where it sits.
5. Press the lid down by the ports. Put the port cover's lip under the front edge of the cup, then roll the back of the cover down until it lies flat over the ports. Start all five screws, each with a 5 mm washer. Then tighten them a little at a time, going back and forth across the lid, until it stops on the screw ears. The feet push the carrier up, so it and the board's top edge rest flat on the lid. That sets the height of the ports. The two on the port side also hold the cover.
6. Plug in every cable you use, with nothing on the other end. Each one should click in fully. The port sits 0.35 mm behind the cover, so tell me if a cable doesn't.
7. Unplug the cables. Spray it from every side for 3 minutes with a hose from about 3 m.
8. Dry the outside before you open it. Note whether the tissue or the board is wet, and where.
9. Repeat with the second board.

If a board gets wet, let it dry completely before you power it.

A leak at the smaller rings only means the lip holes need to be tighter. A torn or folded lip at the larger rings means they need to be looser. Swap in the matching lid from `lid_other_sizes.3mf`. If it leaks with both boards at the same place, look at the rim or the wall. The screws can't let water in, because their holes are outside the seal and closed at the bottom.
