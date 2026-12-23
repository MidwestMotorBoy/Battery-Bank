# C: real screws made safe

**Verdict: take all metal out of the mount.** Metal cannot be made safe at the four holes. Beside the board it can be, but with more parts and no gain.

## Best: C1, reinforced-plastic (RENY) M2 screws and nuts
![section](section_C.png)

**How it works.** Same place and same holders as today. RENY is nylon MXD6 with 50 % glass. An M2 x 4 pan head screw passes through the board and a 0.8 mm holder web into a RENY nut in the existing pocket. The pocket stops the nut turning, and the cell stops it falling out. The nut is sanded from 1.6 to 1.25 mm and the screw tip to 3.65 mm, or they would hit the cell. No washer: the stock one (5 mm wide) reaches the nearest part.

**Conductive parts:** none. Nut to cell 0.12 mm, screw to cell 0.22 mm.

**Shorts through the mount.** Single fault (worn solder mask, broken or loose screw): none. Double fault: none, because no metal is there. If the board comes loose, the holder pads still keep its back off the cells.

**Loads** (330 N case; strength of the screw is sourced, the rest are my estimates)

| Direction | Path | Stress or load | Margin |
|---|---|---|---|
| +x, board pulls off | 4 screws, 83 N each, 124 N if uneven, plus 40 N clamp | Screw breaks at 350 N dry, about 288 N damp. Nut thread about 220 N. Web shear 18 MPa of about 28 | 1.75 / 1.3 / 1.5 |
| -x | Holder pads, about 360 mm² | 1 to 3 MPa | over 10 |
| +z | Board edge on the lid | no screw load | n/a |
| -z | Bottom shelf, 30 mm² | 11 MPa | about 4 |
| -z, if the shelf is too far away | 2 upper screws, 165 N each | 85 MPa shear of about 86 | **about 1.0** |
| ±y | Top shoulders 13 mm², lower posts 6.7 mm² | 25 MPa of 48 | 1.9 |

**Setting z.** The upper holder holes are 0.6 mm longer, the lower ones 1.0 mm. With the slot clearance this gives ±0.5 mm and ±0.7 mm. Nylon relaxes, so most of the clamp may fade: the lid and shelf must hold z, not friction. The drawn shelf gap is 0.15 mm, but cell length changes it by ±0.5. So lower the shelf 0.5 mm and slip a plastic shim into the gap once the lid has set z.

**Assembly.** 1. Sand 4 nuts and 4 screws. 2. Nuts in pockets, then cells. 3. Board on, screws loose. 4. Lid on, set z, tighten, add shim. 5. Dab of neutral silicone on each head. Tighten to about 0.03 N·m: RENY snaps at 0.10.

**Rework:** peel and unscrew. A snapped screw can be drilled out; its nut stays until the cells come out.

**CAD check** (check.txt): no overlap with cells, board, parts or cup, also at full float (except the shoulder crush ribs, as designed). Nearest part to a head 0.76 mm, cup 2.5 mm, wire 1.9 mm. The shelf change and shim are not modelled.

**Buy:** NBK SPA-M2-P, M2 x 4 (50 per pack) and nut SPA-M2-N (50 per pack). Price on request; no confirmed stock found. Weight: about 1 g less than steel (estimate).

**Score:** safety 10, strength 6, assembly 7, tolerance 6, rework 8.

## Plastics compared (M2; no ceramic found below M3)

| Material | Breaks at | Snaps at | Note |
|---|---|---|---|
| RENY | 350 N | 0.101 N·m | best |
| PEEK, 30 % glass | 262 N | 0.09 N·m | runner-up material |
| PPS | 217 N | 0.08 N·m | brittle |
| PEEK | 165 N | 0.071 N·m | same load leaves margin 1.0 |
| Polycarbonate | about 125 N (62 MPa x 2.07 mm²) | 0.055 N·m | too weak |
| Nylon nut, 1.2 mm high | about 105 to 175 N, estimate | n/a | $2.99 for 25, needs no sanding |

## Other variants
- **C2, RENY screws reversed, nut in front.** The nut corner is at 2.31 mm and parts start at 2.51 mm, so no nut driver fits. Rejected.
- **C3, RENY screw tapped into the PA12.** The hole can't slide for z, and the thread holds about 235 N when new, then creeps. Rejected.
- **C4, steel nut in a closed pocket.** Needs 0.8 + 1.2 + 0.8 = 2.8 mm. There is 2.16 mm at the nut's outer edge. Rejected.
- **C5, heat-set insert.** The M2 one found is 3.9 mm long. Rejected.
- **C6, steel screw with insulating sleeve and washer.** Only 0.1 mm for the sleeve wall beside an M2 shank. One worn washer brings the PACK_P to GND bridge back. Rejected.
- **C7, steel M2 beside the board, clamping its long edges with plastic dogs (runner-up).** Top shoulders, |y| 24.2, z 74.6. Metal is 2.0 mm from the cell and 1.0 mm from the board edge, which has no parts within 2.5 mm there. The head is 0.5 mm from the cup, less than the 4 mm of thread, so a loose screw can't get out. Safe under two faults once the cup is on. But a dropped screw is a risk in assembly, it overlaps today's 4 mm locating pin, it needs at least six more parts, and the bottom has no matching place. Only the screw was checked in CAD. Score: safety 7, strength 7, assembly 4, tolerance 6, rework 8.

## What could go wrong
- Overtightening: a normal grip can exceed 0.1 N·m.
- The -z case if the shim is left out.
- **Test first:** pull and shear 5 sanded pairs in a printed holder piece.

## Sources
- [NBK RENY screw](https://static.nbk1560.com/en/products/specialscrew/nedzicom/lightweight/SPA-P/SPA-M2-P/), [RENY nut](https://static.nbk1560.com/en/products/specialscrew/nedzicom/lightweight/SPA-N/), [torque and material table](https://www.nbk1560.com/en/products/technical/23_plasticscrew_tokusei/)
- [RENY 1022H, dry and conditioned](https://sushengpolymer.com/media/pdf/ugVdPs_Reny-1022H.pdf)
- [PEEK and PPS M2](https://my.misumi-ec.com/vona2/detail/110300243360/), [PEEK GF30 M2](https://cdn.shopify.com/s/files/1/0544/4557/2291/files/PEEK_GF30_Fastener_Data_Sheet_d91c3056-4e4c-4678-b989-b9dc2f60da4a.pdf)
- [Nylon nut](https://www.zoro.com/zoro-select-machine-screw-nut-m2-040-nylon-not-graded-plain-120-mm-ht-25-pk-04m020040hn/i/G1909966/), [nylon washer](https://www.digikey.ca/en/products/detail/essentra-components/MFW010A/4105387), [M2 insert](https://accu-components.com/us/brass-threaded-inserts/985938-HTFBI-M2-BR), [ceramic screws](https://www.mcmaster.com/products/screws/material~ceramic-2)
