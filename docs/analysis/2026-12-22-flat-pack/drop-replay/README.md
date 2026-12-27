# Drop replay data

Simulated 1 m drops, for a 3-D viewer. Not checked against a real drop. One `.npz` per run, written by `replay.py` in `BatteryBank-fea\drop_flat`.

| File | Pack | Drop |
|---|---|---|
| `replay_today_back.npz` | today's pack (master f7c3ee6, script-built board), corrected board model | back (cell) face |
| `replay_today_back_cc.npz` | the same drop again, now with contact between the cells; full run; the two inner cells (C2 and C3) hit each other from 0.87 ms, in the rebound. Use this one | back (cell) face |
| `replay_flat_f52082a_back.npz` | flat pack f52082a | back (cell) face |
| `replay_flat_ede752e_back.npz` | flat pack ede752e (after the first round of fixes) | back (cell) face |
| `replay_flat_ede752e_face.npz` | flat pack ede752e | board face (+x) |
| `replay_flat_85e31c7_back.npz` | flat pack 85e31c7 (second round of fixes) | back (cell) face |
| `replay_flat_2577626_face.npz` | flat pack 2577626 (posts and rib seats added) | board face (+x) |
| `replay_flat_47f599d_back.npz` | flat pack 47f599d (thicker, softer back cushions) | back (cell) face |
| `replay_flat_3a152bb_face.npz` | flat pack 3a152bb (metal-free board mount: pegs, soft caps, shims, dots), corrected board model | board face (+x) |
| `replay_flat_7f80a74_face.npz` | flat pack 7f80a74 (four soft TPU buttons hold the board, strips keep the cells apart), corrected board model | board face (+x) |
| `replay_flat_e490808_face.npz` | flat pack e490808 (four real M2 screws, no wall pads behind the board, no strips between the cells), corrected board model; the floor starts 0.44 mm away while the screws tighten, contact begins at 0.10 ms | board face (+x) |
| `replay_flat_8132086_back.npz` | flat pack 8132086 (soft buttons, strips between the cells, stiffer board guides), corrected board model | back face (-x) |
| `replay_flat_8132086_side.npz` | flat pack 8132086, corrected board model with 1.6 mm edges; the cells hit each other between 0.6 and 1.0 ms | narrow side (+y) |
| `replay_today_face.npz` | today's pack, corrected board model, its edges without their 1.6 mm width, with contact between the cells; full run; cells C1 and C4 hit each other from about 0.8 ms, in the rebound | board face (+x) |
| `replay_today_side.npz` | today's pack, corrected board model with 1.6 mm edges, with contact between the cells; stops at 1.69 ms because the solver stalled in the rebound | narrow side (+y) |
| `replay_today_port.npz` | today's pack, corrected board model with 1.6 mm edges, with contact between the cells | port end (+z) |
| `replay_today_corner.npz` | today's pack, corrected board model with 1.6 mm edges, with contact between the cells; the cells hit each other from 2.17 ms on | port-end corner |
| `replay_flat_2aacb42_side.npz` | flat pack 2aacb42 (0.7 mm walls between the cells, 0.9 mm between cans), corrected board model with 1.6 mm edges; the cells stay apart | narrow side (+y) |
| `replay_flat_2aacb42_port.npz` | flat pack 2aacb42, corrected board model with 1.6 mm edges | port end (+z) |
| `replay_flat_2aacb42_corner.npz` | flat pack 2aacb42, corrected board model with 1.6 mm edges; stops at 2.15 ms because the solver stalled, before the pack has turned round; the lid opens across the ports | port-end corner |
| `replay_flat_529af6c_corner.npz` | flat pack 529af6c (port cover hooked under the rim), corrected board model with 1.6 mm edges; stops at 1.94 ms because the solver stalled, before the pack has turned round; the hook holds, the lid opens at the back between the rear screws | port-end corner |
| `replay_flat_b5a0ab8_corner.npz` | flat pack b5a0ab8 (stiffer lid, real 70P cells, M2 screws as springs), corrected board model with 1.6 mm edges; stops at 3.07 ms because one spot in the bottom holder collapsed, after the pack has turned round; the lid opens 0.59 mm at most, so the seal stays in contact, and the cells don't touch | port-end corner |
| `replay_flat_b5a0ab8_side.npz` | flat pack b5a0ab8, as in the row above; full 2.5 ms, continued from 1.2 ms after taking 22 crushed elements (1 mm3) out of the top holder; the lid opens 0.50 mm at most, so the seal stays in contact, and the cells don't touch | narrow side |
| `replay_flat_b5a0ab8_face.npz` | flat pack b5a0ab8, as in the rows above, but the board's edges without their 1.6 mm width; full 2.5 ms; the lid opens 0.44 mm at most, so the seal stays in contact, and the cells don't touch | board side |
| `replay_flat_5a1f215_petg_corner.npz` | flat pack 5a1f215 with all hard parts in PETG that breaks at 5 % when pulled; stops at 1.74 ms, while the pack is still moving down, because the solver failed; both cell holders crack from 1.22 ms, the lid and cup only chip; the seal is in contact up to there. Not a finished drop: no peaks. The cracks aren't drawn | port-end corner |
| `replay_flat_6e23db3_mix_corner.npz` | flat pack 6e23db3 with nylon (PA12) cell holders and PETG cup, lid and port cover; cup and lid can break, the port cover can't; cut at 2.50 ms, after the pack has turned round, because leftover mesh points of removed elements then break the rim, which isn't real; the lid opens 0.56 mm at most, so the seal stays in contact; cup and lid only chip. The chips aren't drawn | port-end corner |
| `replay_flat_aa37c39_mix_side.npz` | flat pack aa37c39 (snap keys, O-ring round each port, stiffer holder) with nylon (PA12) cell holders and PETG cup, lid and port cover; the cup can break, lid and port cover can't; the soft O-rings are left out of the model; cut at 1.94 ms, after the pack has left the floor, because leftover mesh points of chipped rim then run away, which isn't real; the lid opens 0.61 mm at most, so the seal stays in contact; the rim chips at the floor. The chips aren't drawn, and three loose points of chips are drawn with the plastic beside them | narrow side |
| `replay_flat_aa37c39_mix_face.npz` | flat pack aa37c39, as in the row above, but the board's edges without their 1.6 mm width; full 2.5 ms; the lid opens 0.20 mm at most, so the seal stays in contact, and the cells don't touch; both USB ports slide 0.9 mm and touch the lid for 1 ms | board side |
| `replay_flat_aa37c39_mix_corner.npz` | flat pack aa37c39, same materials as its narrow-side row; full 3.5 ms; the lid opens 0.51 mm at most, so the seal stays in contact; on the rebound the cup splits up to 0.55 mm deep in the outside corner under the rim, with at least 0.85 mm of wall left behind it. The split and the chips aren't drawn | port-end corner |
| `replay_flat_66e5a15_mix_side.npz` | flat pack 66e5a15 (clips with a springy leg and a solid tongue, more room round the ports), same materials as the aa37c39 rows; cut at 1.24 ms, after the pack has turned round (0.84 ms) and before it leaves the floor, because one crushed element in the top holder and a loose speck then upset the solver, which isn't real; the lid opens 0.59 mm at most, so the seal stays in contact; the rim chips at the floor. The chips aren't drawn, and one loose point is drawn with the plastic beside it | narrow side |
| `replay_flat_66e5a15_mix_face.npz` | flat pack 66e5a15, set up as the aa37c39 board-side row; full 2.5 ms; the lid opens 0.19 mm at most, so the seal stays in contact, and the cells don't touch; both USB ports slide 0.9 mm, touch the port cover for part of 0.5 to 1.6 ms and never touch the lid | board side |
| `replay_flat_4280d04_mix_corner.npz` | flat pack 4280d04 (66e5a15 with a 2.5 mm rounding in the outside corner under the rim), same materials and drop direction as the aa37c39 corner row; cut at 2.40 ms, after the pack has turned round (2.17 ms) and before it leaves the floor, because a loose point of a chip then runs away, which isn't real; the lid opens 0.55 mm at most, so the seal stays in contact; small pits at the lower end of the rounding are mostly a fault of the model (single mesh elements collapsing), not real breaks. The rebound, where aa37c39 split, isn't covered. Pits and chips aren't drawn, and 2 loose points of chips are drawn with the plastic beside them | port-end corner |
| `replay_flat_81d8d13_mix_side.npz` | flat pack 81d8d13 (thicker clip tongues, wider lid walls beside them, 2.5 mm rounding under the rim), same materials as the aa37c39 narrow-side row; full 2.5 ms; the clip area and a few single spots use 4-node elements, and two sharp edges of the cup can't break; the lid opens 0.63 mm at most, so the seal stays in contact with little to spare, and is down to 0.25 mm at the end; the rim chips at the floor. The chips aren't drawn | narrow side |
| `replay_flat_81d8d13_mix_corner.npz` | flat pack 81d8d13, same model as its narrow-side row, drop direction as the aa37c39 corner row; ends at 3.00 of 3.5 ms, 0.8 ms after the pack turned round (2.17 ms) and while it's still on the floor; the lid opens 0.57 mm at most, so the seal stays in contact; from 2.8 ms the cup splits from outside at the lower end of the rounding under the rim, 0.70 mm deep with 0.75 mm of wall left at 3.00 ms, still growing. The frames from 0.59 to 0.62 ms are missing (disk full). The split and the chips aren't drawn, and one loose point of a chip is drawn with the plastic beside it | port-end corner |
| `replay_flat_5c4ebb7_mix_side.npz` | flat pack 5c4ebb7 (18f3fad's stronger cup with tonight's changes), nylon (PA12) cell holders, PETG cup, lid and port cover; the board's edges push at their real place, which was wrong in the earlier narrow-side files; ends at 1.78 of 2.5 ms, after the pack has left the floor (1.58 ms), because a loose mesh point of a chip then flew through the pack, which isn't real; the lid opens 0.59 mm at most, so the seal stays in contact; the rim chips at the floor, and the back wall behind the gap between two cells cracks on its inside near the floor but not through. Cracks and chips aren't drawn | narrow side |
| `replay_flat_5c4ebb7_mix_corner.npz` | flat pack 5c4ebb7, same model as its narrow-side row, drop direction as the aa37c39 corner row; ends at 3.10 of 3.5 ms, 0.9 ms after the pack turned round (2.17 ms) and while its bumper still touches the floor, because loose mesh points of a chip at a screw corner then flew through the pack, which isn't real; the lid opens 0.61 mm at most, so the seal stays in contact, and is down to 0.18 mm at the end; under the rim the cup only chips, 0.25 mm deep at most. Chips aren't drawn | port-end corner |
| `replay_flat_5c4ebb7_gpu_back.npz` | flat pack 5c4ebb7, same model and materials as its narrow-side row, solved with our own graphics-card program instead of OpenCourant; full 2.5 ms, a frame every 0.05 ms; no loose mesh points. Chips aren't drawn | flat on its back |
| `replay_flat_5c4ebb7_gpu_face.npz` | flat pack 5c4ebb7, same model and materials as its narrow-side row, solved with our own graphics-card program instead of OpenCourant; full 2.5 ms, a frame every 0.05 ms; no loose mesh points. Chips aren't drawn | board side |
| `replay_flat_5c4ebb7_gpu_port.npz` | flat pack 5c4ebb7, same model and materials as its narrow-side row, solved with our own graphics-card program instead of OpenCourant; full 2.5 ms, a frame every 0.05 ms; no loose mesh points; the pack is 1.75 mm off the floor at the end. Chips aren't drawn | port end |
| `replay_flat_61508ef_gpu_corner.npz` | flat pack 61508ef: stiffer port cover with a back screw and a short lid tongue, for the 7 x 2 mm ring round each USB port. PA12 holders, PETG cup, lid and port cover; the cup can break, lid and port cover can't. The port's own rubber ring is taken off and the O-ring isn't in the model. Solved with our own graphics-card program; full 3.5 ms, a frame every 0.05 ms; no loose mesh points. Chips aren't drawn | port-end corner |
| `replay_flat_61508ef_gpu_side.npz` | flat pack 61508ef: stiffer port cover with a back screw and a short lid tongue, for the 7 x 2 mm ring round each USB port. PA12 holders, PETG cup, lid and port cover; the cup can break, lid and port cover can't. The port's own rubber ring is taken off and the O-ring isn't in the model. Solved with our own graphics-card program; full 2.5 ms, a frame every 0.05 ms; no loose mesh points. Chips aren't drawn | narrow side |
| `replay_flat_61508ef_gpu_face.npz` | flat pack 61508ef: stiffer port cover with a back screw and a short lid tongue, for the 7 x 2 mm ring round each USB port. PA12 holders, PETG cup, lid and port cover; the cup can break, lid and port cover can't. The port's own rubber ring is taken off and the O-ring isn't in the model. Solved with our own graphics-card program; full 2.5 ms, a frame every 0.05 ms; no loose mesh points. Chips aren't drawn | board side |
| `replay_flat_61508ef_gpu_back.npz` | flat pack 61508ef: stiffer port cover with a back screw and a short lid tongue, for the 7 x 2 mm ring round each USB port. PA12 holders, PETG cup, lid and port cover; the cup can break, lid and port cover can't. The port's own rubber ring is taken off and the O-ring isn't in the model. Solved with our own graphics-card program; full 2.5 ms, a frame every 0.05 ms; no loose mesh points. Chips aren't drawn | flat on its back |
| `replay_flat_61508ef_gpu_port.npz` | flat pack 61508ef: stiffer port cover with a back screw and a short lid tongue, for the 7 x 2 mm ring round each USB port. PA12 holders, PETG cup, lid and port cover; the cup can break, lid and port cover can't. The port's own rubber ring is taken off and the O-ring isn't in the model. Solved with our own graphics-card program; full 2.5 ms, a frame every 0.05 ms; no loose mesh points. Chips aren't drawn | port end |

## Axes
Millimetres. x points from the cells to the board face, y across the pack, z along the cells with the ports up. `drop_dir` is the unit vector the pack falls along (back face: -x). The floor is the plane through `floor_point` with its normal along -`drop_dir`. The floor stays still and the pack starts 0.01 mm above it at 4.43 m/s.

## Arrays
N vertices, T triangles, F frames, B board vertices, H history samples.

| Name | Shape | Meaning |
|---|---|---|
| `pos` | F, N, 3 int16 | vertex position per frame: `pos * scale` = mm |
| `scale` | scalar | mm per step |
| `tri` | T, 3 | vertex numbers |
| `tri_part` | T | index into `part_names` |
| `part_names` | list | cup, lid, holders, cells (C1 to C4), bumpers, usb, board, board parts. In today's pack `shell_pa12` is the cup and the cap, one tied body in the model |
| `t_ms` | F | time of each frame |
| `board_first`, `board_count` | scalar | the board's vertices are `board_first` to `board_first + board_count - 1` |
| `board_strain_ue` | F, B uint16 | microstrain: largest principal strain, worse of the two board faces, averaged from elements to vertices. Peaks read a little lower than the element peaks in the reports |
| `hist_t_ms` | H | time of the history samples (5 us apart) |
| `floor_kN` | H | floor force, low-pass 3 kHz. The reports give the unfiltered peak, which is a little higher |
| `cell_g` | 4, H | g on cells C1 to C4, low-pass 2 kHz |
| `board_g` | H | g on the board, low-pass 2 kHz |

Filters: 2nd-order Butterworth, run forward and backward. The g values are the size of the whole acceleration, all directions together.

## Read this before showing it
- The flat pack files f52082a, ede752e, 85e31c7, 2577626 and 47f599d use an older board model: a board about 1.5 times too soft in bending, glued to the holders at its four screws. Read their board strain as provisional.
- The corrected board is a layered shell with the real copper. `replay_today_back.npz` was replaced with a run on that board on 2026-12-23; the older run is in this file's git history.
- C421, C556, C456, L201, L401, L501, C531 and C534 are boxes that follow the board under them. In the model they're only masses on the board, so they pass through walls. An overlap means the part hits, not how hard.
- The board g is highest when the lower end slaps down and throws the board along its length: 1,305 g in f52082a at 1.33 ms, 1,401 g in ede752e at 1.21 ms. In 85e31c7 the pack lands almost level, and the board peak (1,662 g at 0.70 ms) is along the drop instead.
- Rim lips, port flaps, pad, gel, wires and screws are mass only and aren't drawn.
- Outer surfaces are simplified by 0.01 to 0.1 mm.
- In the board-face drops, tiny elements at the corners of the port-end bumper were removed during the run (43 in ede752e, 47 in 2577626). It doesn't show in the replay.
