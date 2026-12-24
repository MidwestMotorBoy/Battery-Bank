# Board mount: soft buttons against screws and glue (2026-12-23)

Logan asked for this so that dropping the screws doesn't lower the quality. Plate model of the board, 330 N spread evenly, corrected board stiffness (11,781 N mm). Linear and static, so it compares mounts and does not predict a drop. TPU 50 MPa, silicone 0.3 mm thick with a confined modulus of 6 MPa, hard glue 3 GPa and 0.15 mm thick (all assumed). Run: `python3 compare.py 0` to `3`.

| Load toward the front wall | Strain at C431 / C434 | Strain at the mounts | Most board travel, with bending | Peak pull in the glue |
|---|---|---|---|---|
| Four screws | 1,045 | 2,008 | 0.37 mm | - |
| Soft buttons alone | 2,244 | 1,613 | 1.40 mm | - |
| **Soft buttons + the two dots (chosen)** | 813 | 934 | 0.70 mm | - |
| Hard glue on the four pads | 411 | 943 | 0.08 mm | 34 MPa |
| Soft silicone on the four pads | 723 | 717 | 0.29 mm | 2.5 MPa |
| Silicone + buttons + dots | 734 | 699 | 0.29 mm | 2.5 MPa |

Toward the cells all of them are close: 307 to 371 at C431 / C434, 561 to 817 at the mounts.

- Glue bends the board least while it holds. But its edges see far more pull than such a joint can be trusted with: a neutral silicone (CHT AS1701) lists 2.35 MPa tensile and 0.3 to 1.1 MPa lap shear, and nothing for nylon or PETG. If it peels, nothing else holds the board.
- Glue must also cure with the board held at the right height against the lid, 24 h for that silicone, and the pads sit behind the board, where a blade can't reach them well for a repair.
- The dots matter: without them the buttons are clearly worse than screws.

Real check: board-side drops with screws (e490808), pegs (3a152bb) and buttons (0e78209), queued 2026-12-23.

## Push tests in the 3D solver (PC, 2026-12-23): 330 N on the board, newest holders, round dots, only the mount differs

| | Buttons | 4 x M2, 100 N preload | Hard glue | Silicone 0.3 mm |
|---|---|---|---|---|
| Toward the front: travel, port end / other end / middle, mm | 0.39 / 0.55 / 0.46 | 0.29 / 0.18 / 0.39 | 0.14 / 0.03 / 0.38 | 0.39 / 0.21 / 0.47 |
| Toward the front: worst ceramic, microstrain | 858 | 1,147 | 1,068 | 1,187 |
| Sideways: travel, port end / other end / middle, mm | 0.55 / 0.75 / 0.63 | 0.42 / 0.68 / 0.55 | 0.20 / 0.14 / 0.17 | 0.51 / 0.73 / 0.62 |
| Sideways: worst ceramic, microstrain | 966 | 1,428 | 1,384 | 1,040 |
| Pull in the glue, worst 1 %, MPa | - | - | 32 | 11 |

Buttons: lowest capacitor strain both ways, 0.1 mm more travel at the ports than screws. The glue is pulled harder than it could hold on nylon (the model lets it hold any load). Sideways, the shoulders and guides of the holders carry the board in every mount but hard glue and yield in small spots (one spot in the top holder 97 %). Slow push, no impact, holders cut near the board.

330 N is milder than a drop: in the board-side drop with the pegs, the caps and dots carried about 530 N together. So these tests rank the mounts, they don't show drop behaviour.

The four sideways tests above used a board edge without thickness, so their sideways travel and holder damage read about 1.7 to 1.9 times too high. Same push with the real 1.6 mm edge, buttons only:

| | Old lower guide (07fbb07) | New lower guide (8132086) |
|---|---|---|
| Travel, port end / other end, mm | 0.33 / 0.40 | 0.34 / 0.43 |
| Guide stiffness, N/mm | 210 | 330 |
| Bottom holder, plastic strain max / volume above 5 % | 30 % / 0.59 mm3 | 10 % / 0.14 mm3 |
| Top holder, plastic strain max | 7 % | 7 % |
| Worst ceramic, microstrain | 1,054 | 1,055 |
