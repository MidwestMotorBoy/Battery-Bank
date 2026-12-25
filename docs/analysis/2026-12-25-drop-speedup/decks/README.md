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
