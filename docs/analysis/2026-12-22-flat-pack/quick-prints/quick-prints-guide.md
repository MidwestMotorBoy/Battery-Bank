# Quick prints (updated 2026-12-28)

Print these before the 6 hour test box. Times are from PrusaSlicer with generic settings, and don't include filament changes. Nothing here has been printed or opened in Bambu Studio yet.

| File | What it tells you | Time |
|---|---|---|
| `port_gauge.3mf` (in the seal-test-box folder) | Which funnel suits your O-rings and your connectors | Three small plates, not timed yet |
| `2_mini_dunk_box.3mf` | Whether the double rim lip and the printed walls keep water out | About 1 h |
| `dry_run_core.3mf` | How the wires, soldering and lid go together, with dummy cells | About 4 h, no TPU |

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
The holders are new since December 26: a rib behind the board now leans on the two middle cells, so those two go in tighter than the outer ones. **Snap clips again on 28 December, 1 PM Chicago time:** their thin leg is 0.2 mm thinner, because its slot had only 0.05 mm of room and a print can lose more than that. If you printed older clips, print only the clips again. The other parts are the same.

Four light dummy cells with + and - marks, both holders and four snap clips (two are spares). Push two clips, one left and one right, up through the top holder from below before the cells go in. Fix each one with a drop of superglue at its head, and keep glue off the thin leg. Put a second small drop round the thick leg where it comes out of the top. Without it the clips bend in a drop and the ports slide further. Without glue the lid pushes them down instead of clicking on. Tape the nickel or strips of paper where the welds go. Then rehearse the wires, and fit a spare board with the lid from the test box on top if it's ready. Note any wire you can't reach with the iron.
