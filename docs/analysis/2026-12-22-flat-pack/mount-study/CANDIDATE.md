# Combined design to attack (mount.py in your folder; mount.png shows it)
All plastic, nothing bought, no tools.
- **T-pegs (4, printed PA12 or PETG, lying flat):** a foot 4.0 x 4.4 x 1.2 mm sits in a pocket on the cell side of each holder pad (0.8 mm of holder in front of it, 0.17 mm to the cell behind it, so it can't fall out once the holder is on). The 2.4 x 2.0 mm shank passes the board's 2.6 x 2.2 mm slot and stands 2.9 mm out of the board. The foot can slide along z: +-0.4 mm at the top pair, +-0.7 mm at the bottom pair.
- **Soft caps (4, TPU 95A):** 4.4 mm wide, 3.7 mm tall, pushed onto the pegs by friction. They keep the board on during soldering. In the closed pack the cup's front wall (two pairs of small pads added) stands 0.1 mm in front of them, so in a drop the board pushes through the caps into the cup.
- **Height (z):** lid on the bare core: board top edge rests on the lid. Then push the thickest printed shim that fits (0.8 to 1.8 mm in 0.2 steps) into the gap between a post on the bottom holder and the board's lower corner notch, one each side. The old shelf under the board is 0.5 mm lower and only a last stop.
- **Sideways (y):** longer shoulders beside the board's top edges (12.6 mm tall, was 8), and guides at the lower notches with 0.18 mm play. The pegs only locate.
- **Back (toward the cells):** the holder pads.
CAD check so far: no clashes, slides into the cup, 0.31 mm from a cap to the nearest part, one body each. Not simulated.
Runners-up: (1) printed keys and hooks at the four corners, slots empty (/tmp/mount/B), (2) glass-filled nylon M2 screws and nuts (/tmp/mount/C).
