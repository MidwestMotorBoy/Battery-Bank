# Decks and reference numbers for the GPU solver

Units everywhere: t, mm, s, so force in N, stress in MPa, energy in mJ. Exceptions are in the column names. Decks are OpenCourant block format, `/BEGIN` 2026, release latest-20261011. All reference runs are double precision.

## cards/ (no node or element blocks)

| File | What it is | Run |
|---|---|---|
| cards_flat_side_0000.rad.txt | starter cards: materials, properties, contacts, ties, screws, damping, floor. Node lists are cut to their first rows | runFUnr_side, flat pack aa37c39, 1 m on the narrow side |
| cards_flat_side_0001.rad.txt | engine cards, complete | runFUnr_side |
| cards_today_back_0000.rad.txt | the same starter cards for today's pack | runT_back. runT_back_cc adds cell-to-cell contacts 61-64, which are not in here |
| mesh_by_part.txt | elements, corner edge and tet height per part | runFUnr_side |
| contact_sizes.txt | outer faces per surface and per contact pair | runFUnr_side |
| added_mass_by_part.txt | added mass per part against the time step, computed from the mesh. The total is about 1.6 times too low against the starter: use the ranking | runFUnr_side |
| timing_table.csv | cycles, wall time, frame spacing of every drop. Stopped runs have no solver timing | all drops to 2026-12-25 |

## small/ (complete, all ended normally)

Each folder has both decks (`*_0000.rad.gz` starter, `*_0001.rad.gz` engine) and the time history as csv. The numbers to compare are in `results.csv`.

| Folder | Model | Size | Tests |
|---|---|---|---|
| cantilever_tet10 | PA12 beam 40 x 6 x 1.6 mm, tip step load 0.05 N | 8,234 nodes, 4,368 TETRA10 | element, node order, bending |
| foam_block_drop | 6 mm gyroid cube (LAW70, 30 %, hysteresis 0.3) with 20.4 g on top, 4,430 mm/s onto the floor | 2,104 nodes, 1,143 TETRA10 | foam law, floor, added mass |
| board_strip_bend | board strip 30 x 8.4 mm, 11 layers, clamped, starts in its first mode | 765 nodes, 700 shells | layered shell |
| screw_pull_100N | both holders, board and USB-C shells, four M2 spring screws with 100 N preload, then 1,000 N pull from 0.12 to 0.40 ms | 126,032 nodes, 69,683 solids, 7,343 shells | contact, ties, rigid bodies, springs |

Wall time histories (`floor`) hold the cumulative impulse in N s, not force. Screw geometry is from flat pack e490808, an older mount.
The 330 N mount push of the current mount is not here: its starter deck is 11.1 MB zipped.

## Edge of the board: use Gap_max on the edge strip

The decks with the board's real 1.6 mm edge stand a 0.02 mm shell strip on it, which shares its middle nodes with the board. TYPE24 gives a shared node the half thickness of the
thickest shell there, the board's 0.8 mm. So the strip touches other parts up to 0.8 mm too early and can push them sideways, in OpenCourant as well as in our solver.

**Correction:** on every `/INTER/TYPE24` that holds the edge strip, and only there, set `Gap_max_s` and `Gap_max_m` to 0.01:

    # grnd_IDs                         Iedge          Edge_angle           Gap_max_s           Gap_max_m
             0                             0                   0                0.01                0.01

Nothing else changes: same strip, same nodes, same contacts of the board's faces (they keep 0, their 0.8 mm is right).

A solid block flying at such an edge, OpenCourant (`python solver/tests/test_edge.py --oc`; our solver gives the same to 0.001 mm):

| Real gap, mm | Motion | Force starts after, without Gap_max | with Gap_max 0.01 |
|---|---|---|---|
| 1.3 | straight at the edge | 0.50 mm | 1.29 mm |
| 0.6 | sliding along it at 800 mm/s while closing at 500 mm/s, no friction | 0.48 mm, with a false sideways impulse as large as the pressing one | 0.59 mm, sideways 2 % |

`Gap_max` has to be smaller than the smallest real gap at the edge. Today's pack has its edge 0.001 mm off the cup: there 0.01 still catches falsely when the edge slides past (58 N in a small test), 0.0005 does not.

Three more rules for the edge:
* Leave at least 0.02 mm between the board's edge and any part that would start level with it (the lid's underside at z 78.75): two edges at exactly the same height push each other sideways.
* Check a finished deck by its forces: the board's edge must not touch the cup before it has used up the real air (flat pack: 0.58 mm to the ribs at rest, about 1.3 mm towards the back).
* Decks without the strip do not have this error, because nodes on a free shell edge have no thickness of their own (Igap0 = 1). They miss the board's real corners instead.
