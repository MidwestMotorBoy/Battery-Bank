# GPU drop solver (work in progress)

Runs the same drop decks as OpenCourant on a graphics card, in Python with NVIDIA Warp. Solids with /FAIL/JOHNSON can break (small test decks only so far, no real drop yet; `--no-failure` leaves it out).

    python run.py DECK_0000.rad OUT.npz --ref OPENCOURANT_FOLDER_or_ref.npz      whole drop plus comparison table
    python run.py DECK_0000.rad OUT.npz --profile 200                            where the time of a step goes
    python bench.py                                                              speed of the element kernels on a synthetic block

Double precision is the default: on the real flat pack it costs 10 min instead of 6.7 on an RTX 4090 (OpenCourant: 122 min) and keeps every limit;
`--real 32` had the board's peak g 3.9 % high in one run (moving the nodes by 1e-6 mm alone changes it by about 2 %). `--seal FILE.json` also prints the opening along the seal line.

Two options for speed, both **off until they are checked on the real card and pack**:
* `--elements 32` works in single precision inside the solid elements; positions, forces, sums between nodes and the foam's E history stay double.
* `--ahead 10` reads the step length only every 10 steps while added mass holds it at the deck's target, so the program does not wait for the card.

Needs `pip install warp-lang numpy scipy`. The first start compiles the kernels (under a minute).

| File | What it is |
|---|---|
| `CONTRACT.md` | how the parts fit together, order of a step |
| `deck.py`, `core.py`, `run.py` | deck reader, state and time loop, the program |
| `solids.py`, `shells.py`, `links.py`, `loads.py`, `contact.py` | the physics; each docstring lists what is copied from OpenCourant and what is simplified |
| `erosion.py` | what happens around removed elements: contact faces that vanish (Idel), ties that let go (Idel2), list of what is gone |
| `report.py` | same figures from both solvers, and the comparison table |
| `bench.py` | speed test of `solids.py` for each law and precision, with the counted operations beside it |
| `tests/` | one test per file; `tests/mini/` is a small drop with every feature and OpenCourant's results for it |

## Known difference to watch
LAW70 foam: OpenCourant's internal stiffness E starts to grow from rounding errors, and /DAMP/FREQUENCY_RANGE scales with 1/E. So the 7 % damping
of the foam mostly switches itself off after the first tens of microseconds. Copied here (`solids.py`, `law70`), because results must match; the E history is kept
in double precision for that reason.
