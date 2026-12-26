# Mini drop: the small deck that uses every feature of the real one

Only for checking the solver against OpenCourant, not for design answers. Units t, mm, s, N. OpenCourant latest-20261011, Linux, double precision, one thread.

A 40 x 30 x 24 mm PA12 cup with a lid falls flat on its floor pads at 4,430 mm/s, 0.02 mm above the floor at the start. 1.2 ms, 12,000 steps of 0.1 µs.
17,538 nodes, 8,040 TETRA10, 2,988 TETRA4, 656 shells, 40.7 g. It touches at 0.004 ms, turns round at 0.35 ms and leaves the floor at 0.69 ms.

| Feature | In the deck |
|---|---|
| Cup (1), lid (5) | TETRA10, Itetra10 = 2, PA12 LAW2. A 0.05 mm thin row of blocks in the lid makes /DT/NODA/CST add mass |
| Floor pads | two TPU strips (11, LAW2, nu 0.47) and a gyroid slab (12, LAW70), tied to the cup with /INTER/TYPE2 Spotflag 27 |
| Cells (21, 22) | TETRA4, 0.04 mm apart, so they hit each other |
| Board (71) | the real 11-layer property and 15 lumped parts (/ADMAS). Its reference direction is x instead of z, because this board lies flat |
| Edge band (80) | 0.02 mm shell tube, one /RBE2 per board edge node (76) |
| Inductor (77) | TETRA4, soldered to the board with Spotflag 0 |
| Lid screws | 2 x (rigid washer patch + SPR_GENE + rigid thread patch), the real spring's numbers |
| Contacts | 9 x /INTER/TYPE24, friction 0.2, among them a surface of surfaces that mixes shells and solids |
| Rest | 3 /DAMP/FREQUENCY_RANGE groups, /RWALL friction 0.3 and d = 4, two /INIVEL |

## How to use it
The peaks alone do not prove much: without contact friction they all stay inside the limits except the lid opening. Look at the whole curves too, and trace a mismatch with the
variants in this order: `solids` (elements, floor), `shell`, `noties`, `noscrews`, `nofric`, `nodamp`, full. The aim for a curve is its own scatter below; a few times that is good.
Contacts 12 and 53 and the screw forces scatter by 5 to 40 % in OpenCourant itself, so do not chase them.

## Files
- `make_mini.py OUTDIR [switch]` writes the deck. Its cards are copied out of `../../../decks/cards/`. Switches: `nofric nodamp noties noscrews solids shell`.
- `<variant>_0000.rad.gz` and `_0001.rad.gz`: ready decks, `deck.read` finds the engine file by itself (OpenCourant wants them unpacked and called `mini_0000.rad`, `mini_0001.rad`). `nofric`, `nodamp` and `noscrews` are not stored; `make_mini.py` writes them in a second.
- `ref_<variant>.npz`: OpenCourant's result. Read with `report.load_log`; the names are explained at the top of `report.py`. Every 1 µs (2 µs for the variants): floor impulse, mean velocity of
  each part, impulse of each contact and tie, screw spring forces, energies, 10 probe nodes, added mass. Every 10 µs: surface strain of every board shell, displacement of the seal nodes.
- `scatter.json`: the full deck against itself with every node moved at random by up to 1e-6 mm, two runs.
- `run_ref.py WORKDIR [variant ...]` makes all of this again, with `OC` set to the OpenCourant release folder (1 to 6 min per run on one core).

Compare a run: `report.py full_0000.rad.gz ref_full.npz ours.npz`.

## Reference figures
Force and g low-passed at 2.4 kHz (see `report.py`). Scatter = change when the nodes move by 1e-6 mm, one number per run.

| Figure | full | nofric | nodamp | noties | noscrews | solids | shell | scatter of full |
|---|---|---|---|---|---|---|---|---|
| floor force, peak, N | 768.1 | 763.4 | 744.7 | 778.8 | 762.7 | 222.7 | 301.9 | +0.0068 / +0.0072 % |
| floor force, time of peak, ms | 0.313 | 0.318 | 0.341 | 0.308 | 0.311 | 0.154 | 0.214 | +0 / +0 ms |
| cell 1, peak, g | 1,897 | 1,919 | 1,832 | 1,955 | 1,911 | - | - | -0.0057 / -0.033 % |
| cell 2, peak, g | 1,910 | 1,916 | 1,856 | 1,945 | 1,929 | - | - | +0.012 / +0.011 % |
| board, peak, g | 2,087 | 2,059 | 1,979 | 2,086 | 2,128 | - | 3,608 | +0.02 / +0.03 % |
| board strain, worst 1 %, µε | 1,423 | 1,391 | 1,446 | 1,071 | 1,462 | - | 2,659 | -0.31 / -0.64 % |
| board strain, highest, µε | 1,585 | 1,560 | 1,613 | 1,112 | 1,625 | - | 2,786 | -0.14 / -0.6 % |
| ceramics above 1000 ue, of 12 | 4 | 4 | 4 | 0 | 4 | - | 12 | +0 / +0 |
| ceramics above 2000 ue, of 12 | 0 | 0 | 0 | 0 | 0 | - | 4 | +0 / +0 |
| worst ceramic, µε | 1,426 | 1,390 | 1,446 | 997.5 | 1,473 | - | 2,380 | -0.43 / -0.5 % |
| lid opening, most, mm | 0.401 | 0.5716 | 0.4303 | 0.3878 | 0.4761 | - | - | +0.0035 / +0.0052 mm |
| lid opening, worst 1 %, mm | 0.3959 | 0.571 | 0.428 | 0.379 | 0.471 | - | - | +0.0043 / +0.0043 mm |
| end speed, m/s | 3.423 | 3.46 | 3.697 | 3.413 | 3.411 | 3.816 | 3.913 | +8.8e-06 / +0.00046 m/s |
| added mass, % | 0.06033 | 0.06057 | 0.06056 | 0.06113 | 0.06279 | 0 | 0 | -2.1e-06 / -2.3e-05 % |

`solids` = cup and pads with shared nodes, floor only. `shell` = the same plus the board on shared nodes. `noties` also leaves out the inductor.

## How far OpenCourant is from itself, whole curves
rms difference / rms of the curve.

| Whole curve | run 1, % | run 2, % |
|---|---|---|
| floor force | 0.014 | 0.016 |
| cell 1 g | 0.33 | 0.62 |
| cell 2 g | 0.35 | 0.64 |
| board g | 1 | 0.96 |
| board strain, 99th percentile | 0.71 | 1.4 |
| lid opening, most | 1.9 | 1.9 |
| mean speed | 0.013 | 0.02 |
| speed of part 1 | 0.16 | 0.34 |
| speed of part 5 | 0.38 | 0.73 |
| speed of part 11 | 0.54 | 1.2 |
| speed of part 12 | 0.45 | 0.75 |
| speed of part 21 | 0.13 | 0.3 |
| speed of part 22 | 0.15 | 0.31 |
| speed of part 71 | 0.082 | 0.28 |
| speed of part 77 | 0.38 | 0.71 |
| speed of part 80 | 0.23 | 0.6 |
| impulse of contact 1 | 0.029 | 0.078 |
| impulse of contact 3 | 0.81 | 1.2 |
| impulse of contact 6 | 0.41 | 2.1 |
| impulse of contact 11 | 0.17 | 0.31 |
| impulse of contact 12 | 8.5 | 37 |
| impulse of contact 13 | 0.35 | 1.2 |
| impulse of contact 17 | 1.7 | 1.9 |
| impulse of contact 22 | 0.0068 | 0.0099 |
| impulse of contact 47 | 0.21 | 0.4 |
| impulse of contact 52 | 0.085 | 0.091 |
| impulse of contact 53 | 0 | inf |
| force of spring 3100000 | 5.3 | 12 |
| force of spring 3100010 | 5.6 | 8.1 |
| E_kin | 0.02 | 0.026 |
| E_int | 0.013 | 0.02 |

## What it does not show
- PA12 never yields here; only the TPU strips do (3.7 %). Contact 53 (edge band - lid) never closes, except in one scatter run (hence `inf` above). The slab is crushed by 29 % at most, short of where its curve turns up (42 %).
- Board to lid (contact 12) starts at 1.11 ms, after the rebound, so its impulse is small and scatters most.
- The mesh is a shifted block grid, much more regular than the real one, and nothing breaks (/FAIL/JOHNSON is not in it).

## Lid opening is touchy
Between 0.1 and 0.2 ms tiny differences grow about ten times every 20 us (thin gaps close one after the other), and the lid opening then lands on one of a few values.
Same deck, nodes moved at random, OpenCourant in double precision and ours:

| Moved by | OpenCourant | ours, double | ours, single |
|---|---|---|---|
| 0 | 0.401 | 0.397 | 0.398 (processor), 0.361 to 0.369 (graphics card, 3 runs) |
| 1e-6 mm, seeds 1 to 4 | 0.405, 0.406, 0.380 | 0.397, 0.397, 0.380, 0.397 | 0.368, 0.399 |
| 1e-5 mm | 0.382 | | |
| 1e-4 mm, two seeds | 0.350, 0.382 | | |

So a single lid opening is only good to about 0.03 mm in either solver, and single precision is no worse than moving a node by 0.0001 mm. Floor force, cell g and strain do not jump.
