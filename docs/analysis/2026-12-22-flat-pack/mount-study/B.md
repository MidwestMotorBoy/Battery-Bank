# B: hold the board by its corners, no metal at all

![sections](best_idea.png)

## Free edges
- **Long edges, front:** nothing sits beyond |y| 20.4 on the -y side. On +y the radio module reaches 21.3 at z 15 to 22.
- **Top corners** (|y| 16.4 to 21.6, z 70.6 to 78.6) are free on both faces except one bare GND test pad each.
- **Lower notch edges:** free on -y up to z 11.7, and beyond |y| 19.9 on +y up to z 13.8.
- Copper starts 0.25 mm from the edge (GND; PACK_P and PPHV at 0.4 to 0.7 mm in places), so any edge clip must be plastic.

## Best idea: "slide under, two keys, lid shuts them"
**How it works.** Two hooks on the bottom holder reach through the notches and over the board's lower corners. Two printed keys slide in from the port end, over the top corners, into grooves in the top holder's posts. The lid sits 0.2 mm above the keys, so they can't back out. A small printed shim under each notch edge sets z. Two soft TPU pads in the cup sit 0.2 mm above the two big inductors and support the middle. The four slots stay empty.

**Conductive parts:** none. **Short:** the mount has no metal, so none of its own faults can bridge copper. A broken key only lets the board move 0.15 mm to the wall. The board's own back joints could reach a can only if the holder pads and the cell wrap also failed.

**Loads** (330 N, my estimates from a linear plate model with even load, PA12 about 48 MPa)

| Direction | Path | Result |
|---|---|---|
| +x (board side) | 2 keys, 2 hooks, pads | 160 N per key, 61 N per hook, 90 N on the pads |
| -x | holder pads and ledges | same bending as today |
| +z | board edge on the lid | 30 mm2, 11 MPa |
| -z | 2 shims, 7.3 mm2 each | 23 MPa; post root 21 MPa |
| +-y | shoulder, 13 mm2 | 26 MPa |

- Hook: about 19 MPa, margin 2.5 (about 1.4 for PETG across layers).
- Key tongue alone at 160 N: about 60 MPa, so it would **fail alone**. It bends 0.15 mm at roughly 60 N, then the key rests on the cup wall (7 MPa).

**The main weakness is bending.** Holding only the corners doubles the strain at C431 and C434 in the board-side drop:

| Support | Strain at the caps, same model |
|---|---|
| Four screws today | 1,540 |
| Corners only | 3,380 |
| Corners + pads, 200 N/mm in total | 1,640 |
| Same, pad gap 0 / 0.4 mm | about 1,400 / 2,000 |

If the wall pushes the pads with 160 N, the caps see 1,430 to 2,170 (with and without gel). So the pads must yield above about 100 N, e.g. TPU honeycomb.

**z.** With the lid on the bare core, push in the thickest shim that fits (0.8 to 1.8 mm in 0.2 steps, range +-0.5). It also absorbs the cell length and carries no steady load, so no creep. The cup web traps it.

**Assembly**
1. Lay the board in 5 mm high, slide it down under the hooks.
2. Push in both keys. Four thicknesses (0.15 steps); use the thickest that goes in by finger.
3. Lid on, push in both shims from the sides, lid off.
4. Solder the wires; the board is held without the cup.
5. Cup, then lid.

**Rework:** pull the keys with a pick, take out the shims, slide the board up (wires unsoldered, as today).

**CAD check:** no clash with cells, parts, cup or lid. The cup slides on with 0 mm3 overlap, and the board goes in with only the existing crush ribs touching. Hooks clear all parts at +-0.5 mm float (nearest: Q104, 0.37 mm).

**Print:** no load-carrying feature under 0.8 mm. **Buy:** nothing. **Weight:** +0.8 g PA12, about +0.1 g TPU, minus the metal.

**What could go wrong:** pad stiffness or gap off; loose keys (rattle); wrong shim (ports low); PETG hook splitting.

**Score:** safety 10, strength 6, assembly 8, tolerance 7, rework 9.

## Other variants
1. **Lid tongues** (runner-up): two tongues on the lid replace the keys. Two parts fewer, same load path, but the board's top is loose until the lid is on (TPU band meanwhile).
2. **Snap arms on the shoulders:** only 6 mm of arm. A 1.2 mm arm bent 1.2 mm strains 6 %; PA12 takes about 4 %, PETG 2 %. Rejected.
3. **Printed frame or tray:** two 1.6 x 3.5 mm rails add 6 % to the board's stiffness. Rejected.
4. **Full grooves, board slid in from the port end:** the radio module leaves 0.28 mm of edge to grip. Rejected.
5. **Longer top rails (to z 59.5):** caps at 2,310 without pads. The bite is 1 mm, 0.4 mm from U502.
6. **TPU fingers from the cup floor instead of shims:** no z step, but only about 10 N each; plugging in a cable pushes harder. Rejected.
7. **Soft strips on the long edges:** caps still at 1,960; the module blocks +y.

## Biggest doubt
The mid-board pads. Without them the board bends twice as much as with screws. The real drop model must confirm their stiffness and the wall's movement.

CAD and checks: `idea.py`. Bending: `plate*.py`, `push.py`.
