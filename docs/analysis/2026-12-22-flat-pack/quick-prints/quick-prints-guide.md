# Quick prints for tomorrow (2026-12-22)

Print these before the 6 hour test box. Times are from PrusaSlicer with generic settings, and don't include filament changes. Nothing here has been printed or opened in Bambu Studio yet.

| File | What it tells you | Time |
|---|---|---|
| `1_port_fit_test.3mf` | Which lip size fits your connectors | About 1 h (the three port slices alone take 35 min) |
| `2_mini_dunk_box.3mf` | Whether the double rim lip and the printed walls keep water out | About 1 h |
| `dry_run_core.3mf` | How the wires, soldering and lid go together, with dummy cells | About 4 h, no TPU |

Use the same settings as in `print-and-test-guide.md`: PETG for the rigid parts, soft TPU for the lips, 5 walls and 100 % fill. The dry-run parts can be plain PLA with 2 walls and 10 % fill. The bottom holder needs supports under its plate, 3 mm high. The top holder prints without them.

## 1. Port fit test
You get three slices of the lid with one, two or three notches in the back edge, the top of the board carrier, and two pins. The carrier top needs a brim.

| Notches | Lip overlap | Opening as drawn |
|---|---|---|
| 1 | 0.40 mm | 9.55 x 3.77 mm |
| 2 | 0.55 mm (the design) | 9.25 x 3.47 mm |
| 3 | 0.70 mm | 8.95 x 3.17 mm |

1. Measure one soft opening on each slice, and the rubber ring on both ports of your board. Send me those numbers and I can update the odds with real data.
2. Press the pins into the carrier top. Use a spare, unpowered board. Slide it between the shoulders and start its two top screws.
3. Push the slice with two notches over the ports and pins until it sits flat. Push the board up against it and tighten the two screws.
4. Look at both ports from the front. The lip should bend outward and show the same width all round. Shine a light from behind and look for gaps.
5. Take it off and on five times. The lip shouldn't fold under, stick or tear.
6. Try the other two slices the same way. Pick the tightest one that goes on without folding.

If the lip peels off the lid, tell me. Then the soft parts need to print on their own.

## 2. Mini dunk box
A 24 mm box with the real double rim lip and a flat lid. It has no electronics in it, so you can be rough with it.

1. Put a dry tissue inside. Close it with four of the M2 x 8 screws until the lid stops on the ears.
2. Hold it under a running tap for 3 minutes, then dry the outside and open it.
3. If it's dry, dunk it for 30 minutes under about 10 cm of water. That's harsher than IP65 asks for.
4. If it's wet, look at where. A wet line at one corner points to the seam. Damp walls point to gaps in the print, so raise the flow or the nozzle temperature.

## 3. Dry run
Four light dummy cells with + and - marks, both holders and two pins. Before a holder goes on, drop two plastic pegs into its pockets and tape over them. Tape the nickel or strips of paper where the welds go. Then rehearse the wires, and fit a spare board with the lid from the test box on top if it's ready. Note any wire you can't reach with the iron.

No screws hold the board. Lay it over the four pegs and push on the four soft caps. Put the lid on the bare core, push the board up to it, then push a shim under each lower corner: use the thickest one that goes in by hand, the same on both sides. The notches cut in a shim's hook show its size: one notch is 1.0 mm, each extra notch is 0.1 mm more.

`board_mount_parts.3mf` holds the pegs (6, two spare), shims (two of each size) in rigid plastic, and the caps (6) and dots (2) in TPU. About 15 minutes each, estimated. Print the pegs standing on their foot, solid.

Two more things to try in the dry run:
- **Taking the board out:** solder only the eight wires along the bottom edge and corner. Pull off the caps, lift the board 5 mm off its pegs and fold it down. Check that the thick PACK wires allow it.
- **Sliding the core into the cup, once you have a cup:** there is 0.3 mm of room at the four side blocks. If it sticks, look for rub marks on the blocks beside the board and sand those, not the cup.
