# GPU drop solver (work in progress)

Runs the same drop decks as OpenCourant on a graphics card, in Python with NVIDIA Warp. No breaking of parts yet.

    python run.py DECK_0000.rad OUT.npz --ref OPENCOURANT_FOLDER_or_ref.npz      whole drop plus comparison table
    python run.py DECK_0000.rad OUT.npz --profile 200                            where the time of a step goes

Needs `pip install warp-lang numpy scipy`. The first start compiles the kernels (a few minutes on a graphics card).

| File | What it is |
|---|---|
| `CONTRACT.md` | how the parts fit together, order of a step |
| `deck.py`, `core.py`, `run.py` | deck reader, state and time loop, the program |
| `solids.py`, `shells.py`, `links.py`, `loads.py`, `contact.py` | the physics; each docstring lists what is copied from OpenCourant and what is simplified |
| `report.py` | same figures from both solvers, and the comparison table |
| `tests/` | one test per file; `tests/mini/` is a small drop with every feature and OpenCourant's results for it |

## Known difference to watch
LAW70 foam: OpenCourant's internal stiffness E starts to grow from rounding errors, and /DAMP/FREQUENCY_RANGE scales with 1/E. So the 7 % damping
of the foam mostly switches itself off after the first tens of microseconds. Copied here (`solids.py`, `law70`), because results must match; the E history is kept
in double precision for that reason.
