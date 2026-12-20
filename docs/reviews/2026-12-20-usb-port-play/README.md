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

For option 1, steel compression springs on new PA12 pins on the cap were modelled first (~8.6 N each) and dropped: Logan didn't want a metal spring and his caps are already printed, so the fix has to live in the TPU pad. A TPU *bending* spring is too soft and too strain-sensitive in the free column under each board corner (~3 × 5 × 13 mm): 2–4 N at 30–40 % strain, and a softer grade (75A) is worse. Two TPU shapes fit in the pad: a pre-bowed *column that buckles* (2.3 mm thick; once buckled its push barely changes with shortening: 5.7–6.7 N each, but up to 16 % bending strain), and a thicker *straight post squeezed end-on* (an axial spring: the push follows the stack tolerance, 5–20 N each, but the strain stays under 8 %). Logan picked the straight post: lower strain should mean less relaxation, it prints simply, and even its low end is about 20× the water load at 1 m.

## Design

![Board columns](board_columns.png)

Two solid TPU 95A straight posts, 3.5 (x) × 2.9 (y) mm, on arms that run from the pad along the cap plate to the board-side corners (|y| 16.8–19.7), stand under the board's notched bottom corners, directly below its top-edge stops (|y| ≥ 14). They are 12.35 mm long installed, printed 0.6 mm longer and squeezed end-on as the cap goes on. Axial spring EA/L ≈ 21 N/mm (E 26 MPa): 12.8 N each at nominal, 5.3–20.3 N over ±0.35 mm of stack tolerance, about 26 N together (11–41 N); strain 2–8 %. They buckle at about 27 N each (Euler, effective length 0.8 L), 1.34× the most they carry. The post's +x face sits 0.2 mm off the cap wall, so it's shifted toward the cells; its top still spans the whole board thickness. Force scales with the filament's modulus (FDM TPU 95A runs ~15–40 MPa) and with the proud (`BCOL_PROUD`), so it's tuned by reprinting the pad. TPU relaxes, faster when warm: thumb-test the ports after assembly and again after the first warm charge cycles. The cap and every PA12 part are unchanged; the board feet stay the hard stop. 18 new checks in `bcol_checks()` (the pre-bowed column stays in the model behind `BCOL_STRAIGHT = False`).
