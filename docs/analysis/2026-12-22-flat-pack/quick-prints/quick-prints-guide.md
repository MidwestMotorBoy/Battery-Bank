# Quick prints (updated 2026-12-29)

Print these before the seal test box. The files load and slice in Bambu Studio 2.8. Times are for an X1 Carbon with one nozzle, so your H3C should be faster. Nothing here has been printed yet.

Load PETG as filament 1 and TPU as filament 2. The soft parts are already named and set to filament 2, but check the part list before you print. Supports are already switched on for the parts that need them, so leave them off everywhere else.

| File | What it tells you | Time |
|---|---|---|
| `port_gauge.3mf` (in the seal-test-box folder) | Which funnel suits your O-rings and your connectors | 12 min |
| `2_mini_dunk_box.3mf` | Whether the double rim lip and the printed walls keep water out | 1 h 5 min |
| `dry_run_core.3mf` | How the wires, soldering and lid go together, with dummy cells | 3 h 40 min with supports |

Use the same settings as in `print-and-test-guide.md`: PETG for the rigid parts, soft TPU for the lips, 5 walls and 100 % fill. The dry-run parts can be plain PLA with 2 walls and 10 % fill. The two holders need supports.

## 1. Port gauge
The steps are in `print-and-test-guide.md`, part 1. It replaces the old port fit test, because the ports now seal with O-rings and not with a printed lip.

## 2. Mini dunk box
A 24 mm box with the real double rim lip and a flat lid. It has no electronics in it, so you can be rough with it.

1. Put a dry tissue inside. Close it with four of the M2 x 8 screws until the lid stops on the ears.
2. Hold it under a running tap for 3 minutes, then dry the outside and open it.
3. If it's dry, dunk it for 30 minutes under about 10 cm of water. That's harsher than IP65 asks for.
4. If it's wet, look at where. A wet line at one corner points to the seam. Damp walls point to gaps in the print, so raise the flow or the nozzle temperature.

## 3. Dry run
The holders are new since December 26: a rib behind the board now leans on the two middle cells, so those two go in tighter than the outer ones. **What changed on 28 December, evening.** Everything is PETG and TPU now, and nothing at the holders needs glue. Two soft snap plugs replace the hard snap clips, because the clips broke in the simulated drops. The top holder now ends beside the two outer cells. Don't mix it with older parts.

Four light dummy cells with + and - marks, both holders, four soft snap plugs (two are spares) and two soft rings. Tape the nickel or strips of paper where the welds go. Lay a soft ring on each outer cell, with its tab in the shallow pocket of the top holder, and push a soft plug through each tab until it clicks. Then rehearse the wires, and fit a spare board with the lid from the test box on top if it's ready. Note any wire you can't reach with the iron.
