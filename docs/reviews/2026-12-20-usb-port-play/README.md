# USB-C ports push in: TPU board columns (2026-12-20)

On the first fit-up (no TPU pad fitted) the USB-C ports could be pressed into the cup a little, and Logan asked whether that hurts the seal.

## What held the ports

![Port height before the springs](port_height_today.png)

- **Pulling a plug:** the board's top edge sits 0.1 mm under the top wall (`BOARD_ZFLOAT`), a hard stop.
- **Pushing a plug:** nothing pushed the board itself up. The TPU pad preloads the cells and carrier onto the top wall, but the board hangs on four pegs with ±0.1 mm of slot play (2.2 mm slots, 2.0 mm pegs), and the rails that carry the pegs are held in the carrier along z by their tongues' crush ribs only (the key slots run through the frames). So a push slid the board down to the PA12 board feet on the cap, 0.2 mm below nominal (`FOOT_GAP`), pad or no pad.

## Does it hurt the seal?

Not directly. The USB-C seal is radial: the silicone ring is squeezed sideways in the bore (`USB_SQ` 0.15 mm a side), so the port's height doesn't change the squeeze, only how much of the 1.0 mm ring band sits in the full-size bore: 0.63 mm at nominal, 0.43 mm with the board on its feet. Water at 1 m pushes on a port with only ~0.4 N. The risks are print tolerance eating that margin and ring wear from sliding on every plug-in.

## Options considered

1. **Push the board up from below (chosen):** the board's top edge then sits on the top wall, so the ports are located straight off it with no play under a light plug-in.
2. Crush ribs on the peg posts' z faces plus pad lobes under the rail stubs: removes the play but needs new rails and still stacks three MJF parts' tolerances.
3. Glue the board to the rails: the rails still slip on friction, and rework gets harder.
4. Pad only: needed anyway, but leaves the 0.2 mm.

For option 1, steel compression springs on new PA12 pins on the cap were modelled first (~8.6 N each) and dropped: Logan didn't want a metal spring and his caps are already printed, so the fix has to live in the TPU pad. A TPU *bending* spring is too soft and too strain-sensitive in the free column under each board corner (~3 × 5 × 13 mm): 2–4 N at 30–40 % strain, and a softer grade (75A) is worse. A TPU *column that buckles* works instead: once buckled, its push barely changes with how far it is shortened, so the stack tolerance hardly matters.

## Design

![Board columns](board_columns.png)

Two solid TPU 95A columns, 2.3 (x) × 2.9 (y) mm, on arms that run from the pad along the cap plate to the board-side corners (|y| 16.8–19.7), stand under the board's notched bottom corners, directly below its top-edge stops (|y| ≥ 14). They are 12.35 mm long installed, printed 0.6 mm longer with a 0.3 mm pre-bow toward the cells, so they all buckle the same way, away from the skirt. Imperfect-Euler estimate (E 26 MPa, effective length 0.8 L): 6.4 N each at nominal, 5.7–6.7 N over ±0.35 mm of stack tolerance, about 13 N together; peak bending strain 9–16 %. Force scales with the filament's modulus (FDM TPU 95A runs ~15–40 MPa) and with the column thickness cubed (`BCOL_T`), so it's tuned by reprinting the pad. TPU relaxes at this strain, faster when warm: thumb-test the ports after assembly and again after the first warm charge cycles. The cap and every PA12 part are unchanged; the board feet stay the hard stop. 18 new checks in `bcol_checks()`; all 157 checks pass.
