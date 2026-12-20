# USB-C ports push in: board springs (2026-12-20)

Logan's first fit-up (no TPU pad fitted) let him press the USB-C ports into the cup a little, and he asked whether that hurts the seal.

## What held the ports

![Port height before the springs](port_height_today.png)

- **Pulling a plug:** the board's top edge sits 0.1 mm under the top wall (`BOARD_ZFLOAT`), a hard stop.
- **Pushing a plug:** nothing pushed the board itself up. The TPU pad preloads the cells and carrier onto the top wall, but the board hangs on four pegs with ±0.1 mm of slot play (2.2 mm slots, 2.0 mm pegs), and the rails that carry the pegs are held in the carrier along z by their tongues' crush ribs only (the key slots run through the frames). So a push slid the board down to the PA12 board feet on the cap, 0.2 mm below nominal (`FOOT_GAP`), pad or no pad.

## Does it hurt the seal?

Not directly. The USB-C seal is radial: the silicone ring is squeezed sideways in the bore (`USB_SQ` 0.15 mm a side), so the port's height doesn't change the squeeze, only how much of the 1.0 mm ring band sits in the full-size bore: 0.63 mm at nominal, 0.43 mm with the board on its feet. Water at 1 m pushes on a port with only ~0.4 N. The risks are print tolerance eating that margin and ring wear from sliding on every plug-in.

## Options considered

1. **Springs under the board (chosen to model):** push the board's top edge onto the top wall, so the ports are located straight off the top wall with no play under a normal plug-in.
2. Crush ribs on the peg posts' z faces plus pad lobes under the rail stubs: removes the play but still stacks three MJF parts' tolerances.
3. Glue the board to the rails: the rails still slip on friction, and rework gets harder.
4. Pad only: needed anyway, but leaves the 0.2 mm.

TPU springs (Logan's first idea, and as part of the pad) were sized and rejected: the free column under each board corner is ~3.4 × 5 × 13 mm, and ~9 N over the ~0.7 mm of stack tolerance takes 20–40 % strain in TPU 95A there (2–4 N realistic), which relaxes, faster when warm. A gyroid lobe gives well under 1 N on a 1.6 mm board edge.

## Design

![Board springs](board_springs.png)

Two 302 stainless compression springs (3.0 mm OD, 0.5 mm wire, ~17 mm free, ~2.5 N/mm, closed and ground ends; parts tracker H10) stand on PA12 guide pins on the cap plate under the board's notched bottom corners (|y| 18.35), directly below its top-edge stops (|y| ≥ 14). Installed 13.55 mm: ~8.6 N each, 6.2–11.4 N over ±0.35 mm stack tolerance and a 2.0–3.0 N/mm rate spread, ~17 N together (USB-C insertion is 5–20 N). A harder push compresses them onto the unchanged board feet. 23 new checks in `bspring_checks()` (force window, solid height, wire stress, pin fit, clearances to the board, cap, wires and parts); all 162 checks pass, pack 402.6 g.
