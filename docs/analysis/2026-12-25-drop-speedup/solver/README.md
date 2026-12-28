# GPU drop solver

Runs the same drop decks as OpenCourant on a graphics card, in Python with NVIDIA Warp. Solids with /FAIL/JOHNSON can break (`--no-failure` leaves it out).

Compared with OpenCourant on full flat pack drops, limits 3 % for floor force and g, 5 % for board strain, 0.03 mm for the lid:

| Drop | Housing | Our runs | Result |
|---|---|---|---|
| Back | 8132086 | 2 | strain within 0.4 %, cell g within 2.2 % (mean; one cell +4.0 % in one run) |
| Board side, with breaking | 66e5a15 | 1 | board g 0.13 %, strain 0.4 %, same 3 broken elements; 9.3 min instead of 131 |
| Narrow side, with breaking | 81d8d13 | 1 | all figures within 0.5 %; 9.6 min instead of 140 |
| Narrow side, with breaking | 5c4ebb7, corrected edge, to 1.78 ms | 2 | every g within 0.2 %, strain +1.0 to +1.6 %, lid 0.603 mm in both, 31 of 36 broken elements the same |
| Corner, with breaking | 81d8d13, to 3.0 ms | 3 | board g +2.7 %, strain -4.0 %, lid 0.567 mm in both, rim split 0.92 to 1.08 mm3 (OpenCourant 1.08) |
| Corner, with breaking | aa37c39, 3.5 ms | 1 | same rim split, 229 of 243 elements; 12.7 min instead of 187 |
| Corner, with breaking | 5c4ebb7, corrected edge, to 3.10 ms | 3 | lid 0.599 to 0.607 mm (OpenCourant 0.614), cell g within 4 %, about 9 of 10 broken elements under the rim the same; **board g 4 to 9 % and board strain 5 to 10 % low, outside the limits** |
| Port end, nothing breaks | 2aacb42 | 3 | every g, force and strain peak within 0.1 %, lid within 0.001 mm |

All other decks here held the board's edge strip or its plain edge without `Gap_max`, so board strain, board g and rib chips match but are not true: see `../decks/README.md`.
Use three or more runs per drop. In corner drops the worst single capacitor read 15 % low. Neither solver has been compared with a real drop.

    python run.py DECK_0000.rad OUT.npz --ref OPENCOURANT_FOLDER_or_ref.npz      whole drop plus comparison table
    python run.py DECK_0000.rad OUT.npz --profile 200                            where the time of a step goes
    python bench.py                                                              speed of the element kernels on a synthetic block
    python drop.py DECK_0000.rad OUTDIR [--runs 3]                               in place of an OpenCourant run, see below

Double precision is the default: on the real flat pack it costs 10 min instead of 6.7 on an RTX 4090 (OpenCourant: 122 min) and keeps every limit;
`--real 32` had the board's peak g 3.9 % high in one run (moving the nodes by 1e-6 mm alone changes it by about 2 %).

Two options for speed, both **off until they are checked on the real card and pack**:
* `--elements 32` works in single precision inside the solid elements; positions, forces, sums between nodes and the foam's E history stay double. For first looks and for sorting out variants, about 1.65 times as fast (5 to 7 minutes a drop). Checked 2026-12-27 on 61508ef, corner (2 runs), narrow side and back (1 each), against three double precision runs a side: g within 1.6 %, strain within 1.7 %, the worst ceramic within 2.2 %, lid opening within 0.010 mm of their range, the same main cracks. Not checked: board side, port end, slipping screws, today's pack. Final figures in double precision.
* `--ahead 10` reads the step length only every 10 steps while added mass holds it at the deck's target, so the program does not wait for the card.

Five more speed-ups are on by default because they change no result (`tests/test_fast.py`: bit by bit the same on the CPU). Their gain on the card is **not measured yet**:
`python bench.py --deck DECK_0000.rad` switches each off and on in turn and prints ms per step, the time of a record and the time of every kernel; `run.py --plain guard,faces` (or `--plain all`) runs without them.

| Name | What it does |
|---|---|
| `guard` | contact: at each look (every 10 steps) lists the nodes that touch or can touch before the next one; a step handles only those. The card itself checks in every step that nothing has moved further than assumed, and handles all nodes if it has |
| `faces` | contact: normals only of the faces those nodes can meet |
| `sample` | contact: common motion of the surface from about 6,000 nodes; the largest motion against it still comes from all |
| `blocks` | launches below 65,536 threads in blocks of 32 to 128 |
| `sums` | sums for the records: each thread adds up 256 entries before it writes |

Needs `pip install warp-lang numpy scipy`. The first start compiles the kernels (under a minute).

| File | What it is |
|---|---|
| `CONTRACT.md` | how the parts fit together, order of a step |
| `deck.py`, `core.py`, `run.py` | deck reader, state and time loop, the program |
| `drop.py`, `frames.py`, `stop.py`, `replay.py` | several runs with scatter; OpenCourant's result files; when a drop is over; data for the replay page |
| `sealline.py`, `screws.py` | the seal line of any lid; lid screws with preload that can slide |
| `check.py`, `cracks.py` | looks at a deck before a drop; how much wall is left at every crack |
| `solids.py`, `shells.py`, `links.py`, `loads.py`, `contact.py` | the physics; each docstring lists what is copied from OpenCourant and what is simplified |
| `erosion.py` | what happens around removed elements: contact faces that vanish (Idel), ties that let go (Idel2), list of what is gone |
| `report.py` | same figures from both solvers, and the comparison table |
| `bench.py` | speed test of `solids.py` for each law and precision, with the counted operations beside it; with `--deck` what each speed-up is worth on a real deck |
| `tests/` | one test per file; `tests/mini/` is a small drop with every feature and OpenCourant's results for it |

## In place of an OpenCourant run
    python drop.py DECK_0000.rad OUTDIR --runs 3 [--early-stop] [--no-frames]

OUTDIR becomes a normal results folder: `<root>A001`..., `<root>T01`, `<root>_0001.out` (ends with NORMAL TERMINATION) and the deck, all from run 1. `th_to_csv`, `anim_to_vtk` and scripts that go by
node and element ids read them as they are. Next to them: `replay_<root>.npz` for the replay page, `figures.md` and `figures.json` with every figure (mean, smallest, largest) and
which limits can be judged, and `runs/` with the log of each run. Runs 2, 3, ... have the nodes moved by 1e-9 mm. A run that fails is named and left out of the means.
The rule for `UNSAFE` stands at the top of `drop.py`. Calling it again with more `--runs` keeps the finished ones.

For one run only: `run.py DECK OUT.npz --frames FOLDER [--every 1e-5]`.
- A real pack writes about 146 MB per frame, like OpenCourant: 36 GB for 250 frames. `--every 5e-5` is enough for the replay and takes a fifth of it. Cell gap, lid opening and board strain in our own log keep their 10 us either way.
- Time history values we do not have stand as `inf` in the csv: impulses of ties (/INTER/TYPE2) and rotations of screws.
- Rigid-body lines and the tree of subsets are left out of the animation files, and nodes stand in deck order.

`--early-stop` ends a run once the pack has turned round, 0.6 ms have passed since, no watched peak has grown for 0.6 ms and no two cells are closing in. On the 24 published
drops of 2.5 ms or more it loses no peak, but saves only 11 % (`tests/test_stop.py`). Leave it off when a figure is close to a limit.

## The lid's opening: found in the deck itself
Every run, table and comparison finds the seal line in the deck (`sealline.py`): the middle of the groove for the soft lips, which runs once round the cup's opening under the lid. No file and no version's name is needed.
At a point every 2 mm the opening is read at the inner lip, in the middle of the groove and at the outer lip. The lips lean outwards, so each one touches the lid further out than its foot stands. The lid's movement comes from a plane through its nodes there, the foot's from a plane through the tops of both walls of the groove.
When the groove tilts, the foot may tilt with it or only be carried up. The model has no lips, so the larger opening of the two counts; they differ by up to 0.08 mm.
The seal holds for sure while one of the two lips is closed all round; that figure is called `better lip`, and `drop.py` judges it against 0.65 mm for new lips and 0.50 mm for aged ones (enclosure team, 2026-12-27; the lips are drawn to follow 0.90 mm).

**Until 2026-12-27 the opening was too low** where the walls of the groove move apart: three nearest nodes often lay on the outer wall alone. In the corner drop of 5c4ebb7 that read 0.60 mm where the middle of the groove opens 0.70 mm. Old runs are read again from the nodes they have recorded, when there are enough.

A deck without such a groove or rim says why there is no line. `python sealline.py DECK_0000.rad OUT.json --check OLD.json` shows the line and compares it with an older file; `--seal FILE.json` still takes a file, old or new.

## Comparing with OpenCourant
    python report.py DECK_0000.rad OPENCOURANT_FOLDER run1.npz run2.npz run3.npz [--end 3.1] [--save REF.npz]

All runs are cut at the same time, the shortest one's end or `--end` in ms. One table per run, then the range of ours beside OpenCourant.

## Fault fixed on 2026-12-27: missing contact faces in big decks

Up to commit ed7196e `outer_faces` mixed up faces in decks with more than 2,097,152 nodes. The flat packs have 3 million: 2,814 of 415,346 outer faces were missing from their contacts, 3 to 5 % of each cell, about 1 % of holders, snap keys and USB sockets, none of cup, lid and cover.
Every flat pack figure of this solver from before is to be repeated; OpenCourant's are not affected, nor are smaller decks. `tests/test_faces.py` counts the faces exactly at such numbers.

## Before a drop: check.py

`drop.py` first looks at the deck and does not start when it finds a mistake that has cost whole runs before: a half-written file, names that don't fit together, no end time or floor, a thin strip on the board's edge without `Gap_max`, a body that nothing holds or touches.
`python check.py DECK_0000.rad` does it alone in seconds; `--unchecked` skips it.

## Cracks: how much wall is left

Broken elements that share a node count as one crack. Through each of them goes a line square to the nearest outside face, and the crack's figure is the line with the least unbroken wall. Every table names it for cup, lid, port cover, holders and snap keys, with the broken volume and the cracks that go right through.
`python cracks.py DECK_0000.rad RUN.npz --oc FOLDER` lists every crack with its place and compares the broken elements of both programs one by one. One element is the smallest crack the mesh can show.

## Lid screws that can slide
    python screws.py DECK_0000.rad NEW_FOLDER [--preload 100] [--mu 0.2] [--play 0.45]

The decks hold the lid with stiff bars that have no preload and can't slide. This writes a second deck, for both programs, in which the screws press the lid down first and let it slide under the washer until
the screw meets the wall of its hole. What it simplifies stands at the top of the file.

On 5c4ebb7 (corner and narrow side, 100 N and 30 N, one run each) the lid opens up to 0.04 mm less when its screws slide, never more. The rear screws slide 0.2 to 0.56 mm, some reach the wall of their hole with up to 116 N, and the lid stays shifted by up to 0.45 mm.

## Two courses in one drop: the board in the corner drop

With the faces fixed, cells and lid of 5c4ebb7 agree with OpenCourant in the corner within 1.3 % and 0.02 mm. The board's peak has two values. In some runs its edge catches on the bottom holder at the lower button's hole (0.03 mm of air) at 1.8 ms: about 865 g and 935 microstrain. In the others it slips by: 785 g and 855 microstrain.
It is chance: moving every node by 1e-9 mm was enough to turn OpenCourant's own second run to the other course, where it agrees with ours within 1 % on the board (to 1.88 ms). Caught in 1 of 2 OpenCourant runs and 1 of 9 of ours. Quote the higher figures.

## Known difference to watch
LAW70 foam: OpenCourant's internal stiffness E starts to grow from rounding errors, and /DAMP/FREQUENCY_RANGE scales with 1/E. So the 7 % damping
of the foam mostly switches itself off after the first tens of microseconds. Copied here (`solids.py`, `law70`), because results must match; the E history is kept
in double precision for that reason.

When it starts to grow, and by how much each bumper point is ahead of the next, is decided by the last digits of the numbers. That is the largest difference left between
the two solvers. With OpenCourant's E fed in and its positions given at every step, one step of ours agrees with its step to 0.005 mm/s in all solid parts (first 0.25 ms of the
mini drop). OpenCourant moves in the same way when only its rounding changes. Lid opening of the mini drop, mm:

| Runs | Opening |
|---|---|
| OpenCourant, as it is and nodes moved by up to 1e-6 mm (9 runs) | 0.397 to 0.414 |
| OpenCourant, whole deck moved sideways by 5 to 116 mm, which is the same drop (4 runs) | 0.378 to 0.400 |
| Ours, as it is and nodes moved by 1e-9 or 1e-6 mm (7 runs) | 0.360 to 0.398 |
| Ours with OpenCourant's E for the first 0.06 ms (3 runs) | 0.390 to 0.401 |

So no single run of either solver is better than about 0.03 mm there. Compare designs with several runs (`drop.py --runs 3` or more).

## Where this solver leaves OpenCourant on purpose
Two of nine double precision drops of the flat pack broke off: one point of the port cover or the top holder ran away. The cause is OpenCourant's volume averaging in
yielding TETRA10 elements (Icpre 2): one Gauss point can shrink to nothing without resistance, and the element then gains energy from nothing. OpenCourant does it too, in a
small model of a blade crushing a plate edge (`tests/test_apart.py`). Here a point whose volume is more than 2.7 times off the average goes over to its own volume, which
resists (`APART0`, `APART1` in `solids.py`). 9 of 48 small models ran away before, 0 of 48 do now. In 13 dented models without a runaway the blade leaves with
the speed of OpenCourant to 0 to 21 mm/s (0 to 13 mm/s without this rule) out of a change of about 3,000 to 6,000 mm/s.
The same rule holds for TETRA4 with averaged volume (Itetra4 = 3), see `tests/test_nodal.py`: eight bars of TETRA4 alone and of both types mixed, with damping, rate and breaking,
follow OpenCourant to 0.15 % or better and lose the same number of elements (25 and 37).

**Soft elements crushed flat.** A bent TETRA10 can have its four corners in one plane while its Gauss points are in good shape. The stiffness for the time step comes from the
corners alone, so it goes to infinity there, and mass scaling makes single nodes heavier for good: in one corner drop one node got 355 g, almost the weight of the whole pack.
It broke off at 1.38 ms, twice, with the TPU bumper running away. The same file now runs on past it, and no node near that spot gets more than 2.5 times its weight. Now that stiffness is limited to 1.5 times what the Gauss points have (`THIN` in `solids.py`, `tests/test_solids.py flat`), and an element that /DT/BRICK/DEL removes no
longer counts in its last step. With a hard blade through a TPU plate, 4 to 12 times as heavy as usual, 2 of 32 models ran away before, in OpenCourant too.
