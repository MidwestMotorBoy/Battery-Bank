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
