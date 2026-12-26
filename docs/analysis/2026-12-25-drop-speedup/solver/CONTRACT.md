# How the parts of the GPU drop solver fit together

One explicit solver, written in NVIDIA Warp 1.20.1. The same kernels run on a CPU and on an RTX 4090. It reads the OpenCourant
decks we already make and has to give the same answers as OpenCourant on them.
Units t, mm, s, N, MPa. `core.py` and `deck.py` are shared and owned by the integrator: ask for a change, do not edit them.

## Rules for every part
1. Subclass `core.Part`. Constructor `(deck, st, **options)`, where `deck = deck.read(path)` and `st = core.State(deck.X, real, device)`.
   A part whose blocks are missing from the deck must do nothing.
2. Everything is written once for both precisions: a factory `make(real)` that builds the kernels, cached per `real`
   (see `core._kernels`). `wp.float32` is the default on the GPU, `wp.float64` is for checks. Use `@wp.kernel(module="unique")`.
3. No Python loop over elements, nodes or contacts at run time and no `.numpy()` in the step loop (record and energy may).
   Set-up in numpy must be vectorised: the real deck has 1.89 M nodes, 1.12 M TET10, 0.18 M TET4, 8,839 shells, 36 contacts.
4. Forces are added with `st.f[i] += ...` (Warp makes this atomic). Never assign `st.f`.
5. Single precision: strain rates come from velocities, gradients from displacement differences `u_a - u_b`, distances from
   `(x0_a - x0_b) + (u_a - u_b)`. Never subtract two absolute positions `x0 + u`.
6. Every kernel must also be race-free on a GPU: a thread writes only to its own slot, or uses atomic adds.
7. Results are compared with OpenCourant, so copy its formula where that matters. Its source is at `/tmp/w/1/oc`
   (`engine/source`, `starter/source`; card layouts in `hm_cfg_files`). Say in the docstring what is copied and what is simplified.
   Small launches go through `core.launch`, which picks a block size that keeps the whole card busy; sums into one place over many entries use `core.stretch`.
8. Raise an error for a deck option the part does not support. Never ignore one silently.

## One step (`core.Sim.step`)
| Order | Call | What it does |
|---|---|---|
| 1 | `forces(st, t, dt)` | x at time t is known, `st.v` is the velocity at t - dt/2, `dt` the step just taken (**0 on the first call**). Add to `st.f`, `st.mo`. If `st.want_k`, add nodal stiffness to `st.k`, `st.kr` |
| 2 | `gather` | constraints move slave `f`, `mo` (and `k`, `kr` if `want_k`) to their masters, last constraint in the list first if chained |
| 3 | `pick_dt` | node step `sqrt(2 m / k)`, times 0.9. If that is below the deck's `/DT/NODA/CST` step, mass is added to the node |
| 4 | `accel` | damping that acts on complete nodal forces |
| 5 | core | `v += f / m * st.dtv`, `w += mo / j * st.dtv` |
| 6 | `scatter` | floor, held nodes, slave velocities from masters. Uses `st.dt` for the coming position step, `st.dtv` for the velocity step just made |
| 7 | core | `u += v dt` |

Set-up order: every `mass(st)`, then every `link(st)`, then `st.freeze()`, then every `start(st)`.
A slave node ends up with mass 0, so the core never moves it by itself; its velocity is set in `scatter`.
`st.w` and `st.mo` exist for all nodes; nodes with no rotary inertia ignore them.
`k` is the sum used by OpenCourant's nodal time step, so that `dt = 0.9 sqrt(2 m / k)` is stable.

## Files and owners
| File | Classes |
|---|---|
| `deck.py`, `core.py`, `run.py` | integrator |
| `solids.py` | `Solids`: TETRA10 and TETRA4, LAW2 and LAW70 |
| `shells.py` | `Shells`: layered and single-layer 4-node shells, LAW27 (no breaking) and LAW2 |
| `links.py` | `Rbe2`, `Rbody`, `Rbe3`, `Tied` (TYPE2) |
| `loads.py` | `AddedMass`, `InitialVelocity`, `Held` (BCS), `PointLoads`, `Springs` (SPR_GENE), `Floor` (RWALL), `Damping` (FREQUENCY_RANGE) |
| `contact.py` | `Contact`: all TYPE24 interfaces |
| `report.py` | reads OpenCourant results and compares the two solvers |
| `frames.py` | `Frames`: OpenCourant's animation files, time history and listing. Takes a solid as removed when its group's `of` is below 0 and `fc[1]` has counted it |
| `stop.py`, `drop.py`, `replay.py` | early stop, several runs with scatter, data for the replay page |
| `erosion.py` | removed elements: faces that vanish, ties that let go |
| `tests/fuzz_contact.py`, `tests/fuzz_shell.py` | random small decks; `replay` gives our contact OpenCourant's motion and compares every force |
| `tests/test_fast.py` | the speed-ups of `core.FAST` change no bit |
| `tests/test_nodal.py` | TETRA4 with averaged volume (Itetra4 = 3), alone and mixed with TETRA10, against OpenCourant |
| `tests/test_apart.py` | a blade crushing a plate edge: no element may gain energy and throw its nodes away (OpenCourant does) |
| `tests/test_<file>.py` | plain scripts that print numbers and `PASS`/`FAIL` |

## Machine
Python: `/tmp/w/6/v/bin/python` (warp, numpy, scipy, gmsh, meshio). Scratch: `/tmp/s/<your file>/`.
OpenCourant for reference runs: `/tmp/w/1/rel/lin/OpenCourant` (`exec/starter_linux64_gf -i X_0000.rad -np 1`, then
`exec/engine_linux64_gf -i X_0001.rad -nt 1`; `th_to_csv_linux64_gf`, `anim_to_vtk_linux64_gf`; set `RAD_CFG_PATH` to `hm_cfg_files`,
`RAD_H3D_PATH` and `LD_LIBRARY_PATH` to `extlib/...`, see `/mnt/project-files/drop-speedup-2026-12-25/agents/1-code/`).
The machine has 4 cores and 15 GB for everybody: one thread per run, small models, no run over about two minutes at a time.
