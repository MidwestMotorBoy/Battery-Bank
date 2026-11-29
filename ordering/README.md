# Ordering: Monolith P0 build

Everything to buy for the first Monolith packs, one line per thing to order, with where to get it and where the order stands. Quantities are for **5 packs** plus a few spares unless the line says otherwise.

- **[`parts-tracker.csv`](parts-tracker.csv)** is the tracking sheet and the source of truth. It opens in Excel, Numbers or Google Sheets, and GitHub shows it as a table.
- **The tables below** are a copy of it with clickable links, rebuilt by `python ordering/update_readme.py`. Edit the CSV, then run the script (or ask Claude to).

What goes in each pack, and why, lives in [`docs/production/p0-assembly.md`](../docs/production/p0-assembly.md) and the parts list doc (https://claude.ai/artifact/H3ockxT3mDWvfV9bMjEbps). This folder only tracks buying.

## How to use the sheet

| Column | What goes in it |
|---|---|
| ID | Fixed line number: B board, L hand-solder parts, C cells and pack, H housing, K consumables, T tools. Add new lines at the end of their group with the next free number. |
| Per pack / Qty to buy | What one pack uses, and what to order for 5 packs with spares. |
| Vendor / Link | Where to buy. Some links are vendor searches; swap in the exact listing once you've bought it, so a reorder is one click. |
| Unit cost / Total | USD, filled in when known. The price date is in the notes. |
| Status | `To order`, `Decide` (a choice is still open), `Hold` (waiting on something, see notes), `Check` (you may already have it), `Ordered`, `Received`, `Have`, `Dropped`. |
| Order date / Order # / Received | Fill in as orders go out and arrive (dates as YYYY-MM-DD). |

**Excel:** keep it as CSV when you save (File > Save As > "CSV UTF-8"). Excel may offer to convert the file or reformat dates and long numbers like order numbers; say no, or prefix an order number with an apostrophe.

## Order plan

1. **Now, the board (JLCPCB).** The board is the script-built layout on master (commit `dd34285`), Logan's choice of 2026-11-13 (B01). Its order files were made on 2026-11-14 in [`hardware/Production/jlc/`](../hardware/Production/jlc/ORDER-NOTES.md): the gerber zip for the PCB quote, the top BOM and CPL for assembly. Before uploading, review the board in KiCad (no person has yet) and fix the silkscreen listed in `ORDER-NOTES.md` (the title text sits off the board edge); after any board change rerun `hardware/Production/jlc/make_package.sh`. The order files of the earlier hand-routed board are history in `hardware/Production/retired/jlc-hand-routed/` and do not fit this board. Top-side assembly only (`ORDER-NOTES.md`). Resolve B02–B07 in the same order, or JLC leaves those parts off: the TPS25751 (U401/U501) and SiZ240DT (Q401/Q402/Q501/Q502) were pre-ordered at JLC on 2026-11-07; D401/D501 are the in-stock Maxinmicro TVS2200DRVR (C55616459), so check their pin 1 in the JLC preview; the Coilcraft XGL7030-332MEC (L401/L501) and the CC2340 module (U301) are consigned or global-sourced; and C49248023 is picked by hand on the L402/L502 line.
2. **Now, DigiKey** ([cart](https://www.digikey.com/short/mw5jfqzc), 2026-10-31). The 12 bottom-side parts for hand-soldering, plus Q104 (left off at JLC on purpose since 2026-11-29, fitted after the pack voltages check; add an AO3400A to the cart, the 5.1k resistors in it are no longer needed): L01–L04, with the pack wires (C03/C04, cut by the foot) and the gap filler (C07, the 10 cc syringe). Raise L01 to 35 and L02 to 22 before checking out: the cart has 25 and 12, which covers only 4 and 3 boards.
3. **Now, the housing (H02-H06).** No fit coupons (Logan, 2026-11-07: the real parts cost about the same). Cup, cap, carrier, the two rails (one piece per side since 2026-11-11) and the spacers in one JLC3DP order (one powder batch), and the TPU parts. The first cup is the fit test: USB-C bores, O-ring squeeze, cap screws, rail clips (`docs/production/p0-assembly.md`, Open items: Fit).
4. **Now, the long-lead small stuff:** gap filler (C07), stickers (H12), vent patches (H10), O-rings, screws, grease, foam and punches, nickel strip, wire, fish-paper rings.
5. **Hold: cells (C01).** Wait until BAK confirms the datasheet and the temperature-stepped charge profile, then buy 24 from one batch.

## Still open

- **Board review:** the script-built board on master is the design (Logan, 2026-11-13) and its order files exist (2026-11-14), but it needs a review in KiCad and three silkscreen fixes before the order (B01, `hardware/Production/jlc/ORDER-NOTES.md`).
- **Live stock check:** the JLC/LCSC stock of the 76 BOM lines was not rechecked on 2026-11-14 (JLC's site can't be reached from the cloud); JLC's BOM step shows it at upload.
- **Cells:** waiting on BAK's reply (C01).
- **Back-cell NTCs:** confirm the Semitec 103AT type against the BQ40Z50 thermistor table (C06). The gauge's default thermistor coefficients fit the 103AT (`docs/devboard/bringup-config-checklist.md`), so another type means recalculating them.
- **Foam:** 1 mm EVA (C09, Logan 2026-10-31). Measure the cell gap once cells are in the carrier: a cell shorter than about 70.85 mm gets no preload from 1 mm.
- **Screw length:** the model uses M2 × 5 (`SCREW_L` in `monolith_cup.py`); the parts list doc still says × 6.
- **Tools marked `Check`:** mark them `Have` or `To order`.

## Tracker

<!-- tracker:start -->

_Generated from `parts-tracker.csv` by `update_readme.py`; edit the CSV, not this table._

**Status:** To order 30 · Decide 1 · Hold 2 · Check 8 · Ordered 2 · Have 1 · Dropped 2  
**Known prices:** $561.76 listed so far (most lines have no price yet), $0.00 ordered.

### Board

| ID | Item | Qty | Vendor | Cost (USD) | Status | Ordered | Notes |
|---|---|---|---|---|---|---|---|
| B01 | P0 board: PCB + top-side assembly<br><sub>6 layers, 43.25 x 74.43 x 1.6 mm, ENIG, 2 oz outer / 0.5 oz inner, epoxy-filled capped vias, SAC305 paste</sub> | 5 boards | [JLCPCB](https://cart.jlcpcb.com/quote) |  | **To order** |  | The board is the script-built layout on master (hardware/Production/Monolith.kicad_pcb, commit dd34285, PR #66), Logan's choice of 2026-11-13. Order files made 2026-11-14 from that save in hardware/Production/jlc/: upload Monolith_gerbers_JLC.zip to the PCB quote and Monolith_BOM_JLC_top.csv + Monolith_CPL_JLC_top.csv (249 top parts) to assembly; the hand-made fixes (R412/R512 LCSC code, rotation offsets, F102 shift) are applied by make_jlc_files.py. Before uploading: no person has reviewed the board in KiCad yet (rerun hardware/Production/jlc/make_package.sh after any change), and the F.SilkS title text sits entirely off the board edge, T3/T3R overlap and B.SilkS still says GEL 30 2.3 g (ORDER-NOTES.md). 237 of 261 parts moved since the hand-routed board, so check every rotation in the JLC preview again, D401/D501 pin 1 in particular (B04), and add the order remarks from ORDER-NOTES.md, Before checkout (fill and cap the 0.3 mm holes incl. 24 in exposed pads, rails on the long sides only, J401/J501 shell legs). PCBA minimum is 2: assemble 2 first or all 5. Lines B02-B07 must be resolved in the same order or JLC leaves those parts off. |
| B02 | TPS25751DREFR (U401, U501)<br><sub>USB-C PD controller, WQFN-38</sub> | 10 | [JLC parts pre-order](https://www.lcsc.com/product-detail/C30169739.html) |  | Ordered | 2026-11-07 | Pre-ordered at JLC by Logan on 2026-11-07 (hardware/Production/jlc/ORDER-NOTES.md, Before checkout), so it is in his JLC parts stock for the PCBA order; the quantity bought is not recorded here. Stock seen 2026-11-01: LCSC C30169739 2 pcs; Mouser 595-TPS25751DREFR 78 ($3.48 @1, $2.60 @10, 12,000 due 2027-01-15); TI direct out. Stay with D: TPS25751ADREFR is pin-for-pin the same but needs a TPS25751A bundle from the TI GUI (v2.0+), its datasheet does not name BQ25756, and Mouser lists it non-stocked (26 wk). Don't mix A and D on one board. |
| B03 | SiZ240DT-T1-GE3 (Q401, Q402, Q501, Q502)<br><sub>Vishay dual N-FET, PowerPAIR 3x3S</sub> | 20 | [JLC parts pre-order](https://www.lcsc.com/product-detail/C3289403.html) |  | Ordered | 2026-11-07 | Pre-ordered at JLC by Logan on 2026-11-07 (hardware/Production/jlc/ORDER-NOTES.md, Before checkout); the quantity bought is not recorded here. LCSC C3289403 had only 2 in stock on 2026-10-30 and no drop-in exists in the PowerPAIR 3x3S footprint at 40 V; Newark/Farnell had 1800 on 2026-10-31 (53-week factory lead) if more are ever needed. |
| B04 | TVS2200DRVR (D401, D501)<br><sub>Wuxi Maxinmicro 22 V flat-clamp TVS, DFN-6 2x2 (pin-compatible with TI TVS2200)</sub> | 10 | [JLC parts library](https://www.lcsc.com/product-detail/C55616459.html) | 1.35 | **To order** |  | Switched 2026-10-31 from TI C523793 (short at JLC) to Maxinmicro C55616459 (LCSC stock 3000, extended part). In the JLC BOM made 2026-11-14 (hardware/Production/jlc/). Check the pin-1 rotation of D401/D501 in the JLC preview: both sit at 0 deg on this board (D501 was at 180 on the hand-routed one); at 180 deg off they short VBUS to GND. |
| B05 | Coilcraft XGL7030-332MEC (L401, L501)<br><sub>3.3 uH, 7 x 7 x 3 mm</sub> | 12 | [DigiKey / Coilcraft, consigned to JLC](https://www.digikey.com/en/products/result?keywords=XGL7030-332MEC) |  | **To order** |  | No LCSC part. Consign (ship to JLC) or let JLC global sourcing buy it from DigiKey/Mouser. 10 + 2 spare. |
| B06 | TI CC2340R5MODAN0MHAR (U301)<br><sub>BLE module, 7 x 10 mm</sub> | 6 | [DigiKey / TI, consigned to JLC](https://www.digikey.com/en/products/result?keywords=CC2340R5MODAN0MHAR) |  | **To order** |  | No LCSC part (ORDER-NOTES.md). Consign or global sourcing, same as B05. 5 + 1 spare. |
| B07 | ABC EHE05023R3MFB (L402, L502)<br><sub>3.3 uH, 5.5 x 5.2 x 2.0 mm</sub> | 10 | [JLC parts library](https://www.lcsc.com/product-detail/C49248023.html) |  | **To order** |  | In the JLC BOM made 2026-11-14 (hardware/Production/jlc/), but the selection did not stick last time: pick C49248023 on that line by hand. |

### Hand-solder (DigiKey)

| ID | Item | Qty | Vendor | Cost (USD) | Status | Ordered | Notes |
|---|---|---|---|---|---|---|---|
| L01 | 22 uF 35 V 1210 (C208-C213, bottom side)<br><sub>Taiyo Yuden GMK325BJ226MM-P</sub> | 35 | [DigiKey](https://www.digikey.com/en/products/result?keywords=587-5853-1-ND) | 25.48 | **To order** |  | From hardware/Production/jlc/Monolith_bottom_hand_solder.csv (2026-11-14, script-built board; same 12 bottom parts as before): 6 per board, 30 for 5 boards + spares. DigiKey cart https://www.digikey.com/short/mw5jfqzc (2026-10-31) has 25 at $0.728: add 10 (25 covers 4 boards). DK 587-5853-1-ND. |
| L02 | 68 uF 35 V polymer tantalum (C421, C456, C521, C556, bottom side)<br><sub>KEMET T593V686M035APE070, EIA-7343-20 (V case, 2.0 mm), on the 7343 D land pattern</sub> | 22 | [DigiKey](https://www.digikey.com/en/products/result?keywords=399-T593V686M035APE070CT-ND) | 48.80 | **To order** |  | Logan 2026-10-31, replaces CCTC CA55-D035M476T (LCSC C2761440). 4 per board: 20 for 5 boards + 2 spare. DigiKey cart https://www.digikey.com/short/mw5jfqzc (2026-10-31) has 12 at $2.218: add 10 (12 covers 3 boards). 52-week factory lead, so buy them all now. Mouser also stocks it ($2.44 at 10+). DK 399-T593V686M035APE070CT-ND. |
| L03 | 10k B3435 NTC 0402 (TH101, TH104, bottom side)<br><sub>Murata NCP15XH103F03RC</sub> | 20 | [DigiKey](https://www.digikey.com/en/products/result?keywords=490-4801-1-ND) | 1.86 | **To order** |  | Front-cell NTCs (TS1/TS4). 0402s get lost: buy double. DigiKey cart https://www.digikey.com/short/mw5jfqzc (2026-10-31): 20, OK. DK 490-4801-1-ND. |
| L04 | AO3400A SOT-23 (Q104)<br><sub>Alpha & Omega AO3400A (30 V N-FET, SOT-23); LCSC C20917 is the same part</sub> | 10 | [DigiKey](https://www.digikey.com/en/products/result?keywords=AO3400A) |  | **To order** |  | DNP at JLC on purpose since 2026-11-29: fitted by hand after the seven pack voltages read right (p0-assembly step 3.1). It replaces the two 5.1k 0402 (R124, R126) on this line, which JLC now fits, so the 25 Yageo RC0402FR-075K1L in the DigiKey cart https://www.digikey.com/short/mw5jfqzc (2026-10-31) are no longer needed and the AO3400A is not in that cart yet. |

### Cells and interconnect

| ID | Item | Qty | Vendor | Cost (USD) | Status | Ordered | Notes |
|---|---|---|---|---|---|---|---|
| C01 | BAK N21700CX-65E cells<br><sub>21700, 6500 mAh, 3.5 V; one batch, matched to 10 mV and 1 mOhm</sub> | 24 | [Liion Wholesale / diy500amp / United Lithium / 18650 Battery Store](https://diy500amp.com/products/bak-65e-21700-6500mah-25a-battery-high-capacity-energy-cell) | 9.75 ea | Hold |  | HOLD until BAK confirms the datasheet and temperature-stepped charge profile. 20 for 5 packs + 2 weld-qualification + 2 spare. Price is diy500amp 2026-10-23 (sold out then); Liion Wholesale listed 9.25. |
| C02 | Pure nickel strip, 0.2 x 10 mm, 5 m roll<br><sub>99.6 % Ni; series strips and PACK pads (cut to 7 mm)</sub> | 1 roll | [diy500amp](https://diy500amp.com/products/pure-nickel-strip-roll-for-battery-spot-welding) | 15.99 | **To order** |  | Check it is real nickel: 100 mm reads ~3.5 mOhm 4-wire (spot-welding.md). |
| C03 | 18 AWG wire, TE 100G0111-1.00-0 (PACK leads)<br><sub>Zerohal 100G (VG 95218-20 Type E), 1.00 mm2 19/0.25 tinned Cu, 1.69-1.80 mm OD, 125 C, black</sub> | 5 ft | [DigiKey (cut by the foot)](https://www.digikey.com/en/products/result?keywords=100G0111-1.00-0-DS-ND) | 6.31 | **To order** |  | Logan 2026-10-31. DigiKey sells it by the foot (DK 100G0111-1.00-0-DS-ND), so no 100 m reel needed. 5 ft covers 5 packs (50 mm each) with plenty for practice joints. DigiKey cart https://www.digikey.com/short/mw5jfqzc (2026-10-31). Fits the 1.8 mm notches exactly (no hole change). Fallback: TE 55A0111-18 / M22759/32-18. research_notes/pack-wire-te-2026-10-31.md |
| C04 | 28 AWG XL-ETFE wire, TE 55A0111-28-9 (sense + Kelvin leads)<br><sub>Raychem Spec 55 (= M22759/32-28), 7/36 tinned Cu, 0.64-0.74 mm OD, 150 C, white</sub> | 5 ft | [DigiKey (cut by the foot)](https://www.digikey.com/en/products/result?keywords=484-55A0111-28-9-DS-ND) | 6.06 | **To order** |  | Logan 2026-10-31. DK 484-55A0111-28-9-DS-ND, by the foot. 5 ft = 1.5 m against ~0.75 m for 5 packs. DigiKey cart https://www.digikey.com/short/mw5jfqzc (2026-10-31). Any M22759/32-28 is a drop-in. Not M22759/11-28 (0.79-0.89 mm OD, too fat for the CELL2 channel). |
| C05 | Fish-paper insulator rings, 21700, adhesive<br><sub>0.2 mm; about 20 mm OD, 10-10.5 mm ID</sub> | 1 pack (330) | [Amazon (MatchWhiz)](https://www.amazon.com/MatchWhiz-Insulator-Highland-Electrical-Insulation/dp/B0CQJMXZSV) |  | **To order** |  | Check the listing photo for size; hole must clear the measured BAK + cap (< ~10 mm). |
| C06 | Back-cell NTCs (TS2, TS3)<br><sub>10 kOhm NTC, Semitec 103AT type, insulated leads</sub> | 12 | [DigiKey](https://azcus.digikey.com/en/products/detail/semitec-usa-corp/103AT-2/16579059) |  | **Decide** |  | Confirm 103AT matches the BQ40Z50 thermistor table before buying (parts list doc, Still to choose). |
| C07 | Gap filler: Parker Chomerics THERM-A-GAP GEL 30, 10 cc<br><sub>65-00-GEL30-0010 (10 cc Luer-Lok syringe); ~3.8 g per pack (about 1.9 g per zone; model value since the 2026-11-11 rail spines; 3.1 g/cc)</sub> | 2 | [DigiKey (in the cart) / Newark](https://www.digikey.com/en/products/result?keywords=65-00-GEL30-0010) | 104.42 | **To order** |  | Logan stays on GEL 30 (2026-10-31) and buys the 10 cc syringe (65-00-GEL30-0010), hand-pushed with no gun, not the 30 cc EFD barrel (65-02-GEL30-0030). One syringe (about 31 g) covers the five packs with waste to spare; the second is for rework. Price is Newark's (2026-10-31). |
| C08 | Silicone foam sheet 1.6 mm, PSA (preload rings)<br><sub>USA Sealing ZUSA-FRS-HTPSA-125, FR closed-cell, 1/16 in x 12 x 12 in</sub> | 1 sheet | [Amazon (USA Sealing)](https://www.amazon.com/USA-Sealing-Retardant-Silicone-Adhesive/dp/B07CRV3NPF) |  | Dropped |  | Dropped 2026-10-31 (Logan): 1 mm only, EVA (C09). Buy 1.5-2 mm EVA later only if the measured gap needs it. |
| C09 | EVA foam sheet 1 mm (preload rings)<br><sub>EARCOOH black EVA foam roll, 1 mm, 49 x 13.5 in, 86 kg/m3 closed-cell, no PSA</sub> | 1 sheet | [Amazon (EARCOOH)](https://www.amazon.com/s?k=EARCOOH+EVA+foam+roll+1mm) |  | **To order** |  | Logan 2026-10-31, replaces the silicone sheets. 1 mm gives ~30 % squeeze in the 0.7 mm space the model has for a 71.1 mm cell, ~15 % at the 70.95 nominal; a cell under ~70.85 mm gets no preload (then use 1.5 mm EVA). EVA takes more compression set than silicone when warm: check the cells are still snug after the first heat cycles. No adhesive: the pockets locate the rings. |

### Housing

| ID | Item | Qty | Vendor | Cost (USD) | Status | Ordered | Notes |
|---|---|---|---|---|---|---|---|
| H01 | Fit coupons (print first)<br><sub>A seal-bore ladder, B1 cup mouth, B2 cap, C1 carrier, C2 rails, C3 post spacers: all MJF PA12</sub> | 1 set | [JLC3DP](https://jlc3dp.com/3d-printing-quote) |  | Dropped |  | Dropped 2026-11-07 (Logan): the real parts cost about the same as the coupons, so H02-H06 are ordered directly and the first cup, cap and core are the fit test (USB-C bores, O-ring squeeze, cap screws, rail clips, spacer fit; p0-assembly.md, Open items: Fit). The coupon STLs were removed from the repo on 2026-11-13; hardware/mechanical/monolith_coupons.py regenerates them if ever needed. |
| H02 | Cup<br><sub>MJF PA12 (black dye optional); 1.6 mm side walls, 2.0 board face, 1.85 top, 2.4 mouth</sub> | 5 | [JLC3DP](https://jlc3dp.com/3d-printing-quote) |  | **To order** |  | hardware/mechanical/stl/MJF_PA12/monolith_cup_cup.stl (2026-11-12 geometry: the 11-05 drop fixes, edge lands, F.Cu lips and front-can cradles inside, plus the 11-11 B.Cu edge lands and 0.7 mm inductor pockets). Order H02-H05 together for one powder batch. First cup: check the land gap with 43.40 / 43.80 mm FR4 strips. |
| H03 | Bottom cap<br><sub>MJF PA12</sub> | 5 | [JLC3DP](https://jlc3dp.com/3d-printing-quote) |  | **To order** |  | hardware/mechanical/stl/MJF_PA12/monolith_cup_cap.stl. |
| H04 | Cell carrier<br><sub>MJF PA12</sub> | 5 | [JLC3DP](https://jlc3dp.com/3d-printing-quote) |  | **To order** |  | hardware/mechanical/stl/MJF_PA12/monolith_cup_carrier.stl. |
| H05 | Board rails (one per side, spined) and post spacers<br><sub>MJF PA12</sub> | 10 + 20 | [JLC3DP](https://jlc3dp.com/3d-printing-quote) |  | **To order** |  | hardware/mechanical/stl/MJF_PA12/monolith_cup_rails.stl (both rails, 2 bodies) and monolith_cup_spacer.stl (all 4 spacers, 4 bodies); each file holds every copy in its fitted place, so ask JLC3DP to print the bodies as separate parts (stl/README.md). Since 2026-11-11 each rail is one piece: the bottom and top blocks joined by a spine that props the board's mid-span (was 4 separate blocks). Spacers are PA12 since 2026-11-03 (they replaced the TPU sleeves). |
| H06 | TPU parts: cap pad, top + bottom bumpers<br><sub>TPU 95A FDM; bumpers one print each face-down, 5 walls, 4 top/bottom, 30 % gyroid; pad 15 % gyroid, printed 9.8 mm tall (the STL includes the 1.2 mm preload)</sub> | 5 sets | [Home FDM or JLC3DP](https://jlc3dp.com/help/article/tpu) |  | **To order** |  | hardware/mechanical/stl/TPU_95A/: monolith_cup_pad.stl, _bumpt.stl, _bumpb.stl (the post sleeves became PA12 spacers in H05, 2026-11-03). The vent grille is part of the bottom bumper. |
| H07 | O-ring, 58 x 54 x 2 mm NBR, 10 pcs<br><sub>uxcell; 3.3 % stretch, ~24 % squeeze</sub> | 1 pack (10) | [Amazon (uxcell)](https://www.amazon.com/s?k=uxcell+58mm+x+54mm+x+2mm+nitrile+o-ring) |  | **To order** |  | Picked 2026-10-25. Not the 58 x 54.4 x 1.8 variant. Size rechecked against the groove on 2026-11-03 (cup-oring note): 3.3 % stretch is right; it looks too big held flat but must stretch to go on. If a real fit shows it slack, 53 x 2 (5.3 % stretch) is the fallback; 52 x 2 is too tight. Silicone alternative: USA Sealing ZUSAS70FDA2X55 (Zoro 11.39 / 10). |
| H08 | Cap screws M2 x 5 pan head, thread-forming for plastic<br><sub>18-8 stainless (A2), PT style</sub> | 20 | [McMaster-Carr](https://www.mcmaster.com/99461A914/) |  | **To order** |  | Length 5 mm per the model (SCREW_L in monolith_cup.py, 2.4 mm mouth since 2026-10-31); the parts list doc still says x 6. |
| H09 | O-ring grease<br><sub>Super Lube 21030 Multi-Purpose Synthetic Grease with Syncolon (PTFE in PAO oil), 3 oz tube</sub> | 1 tube | [Amazon](https://www.amazon.com/s?k=Super+Lube+21030) |  | **To order** |  | Logan 2026-10-31, in place of Krytox GPL 205. PAO synthetic oil + PTFE, -45 to 232 C, food grade, water resistant. Fine on the NBR O-ring, the PA12 and TPU, and the USB-C silicone rings. Never use it on EPDM, and avoid silicone-oil grease on silicone rings. |
| H10 | Vent patch, 12 mm adhesive ePTFE (VOSAREA car-lamp vent, 100 sheets)<br><sub>Over the 3 mm cap hole, under the bottom bumper; fitted after the leak test</sub> | 1 pack (100) | [Amazon (VOSAREA)](https://www.amazon.com/s?k=VOSAREA+car+light+anti+fog+breathable+membrane) | 13.49 | **To order** |  | No IP rating: dunk-test the first pack. Paste the exact listing URL here once bought. |
| H11 | Vent fallback: Gore VE80308 (Takachi 8-pack)<br><sub>7.6 mm, IP67; same hole and pocket</sub> | 1 pack (8) | [Takachi](https://takachi-enclosure.com/products/VE8) |  | Hold |  | Only if the VOSAREA patch fails the dunk test. |
| H12 | Wrap label (vinyl sticker)<br><sub>Custom 7.91 x 2.87 in (201.0 x 72.85 mm), matte, custom cutline included</sub> | 25-30 | [StickerApp](https://stickerapp.com) |  | **To order** |  | Upload hardware/label/out/monolith_label_bl_stickerapp.pdf (re-exported for the 1.6 mm walls in PR #50). Measure thickness: the model clears ~0.17 mm. |

### Consumables

| ID | Item | Qty | Vendor | Cost (USD) | Status | Ordered | Notes |
|---|---|---|---|---|---|---|---|
| K01 | Conformal coat<br><sub>MG Chemicals 419D acrylic (solvent-removable)</sub> | 1 can | [Any (DigiKey, Amazon)](https://mgchemicals.com/downloads/tds/tds-419d-a.pdf) |  | **To order** |  | Mask the antenna end, Tag-Connect pads, gap-filler zone and USB-C rings. |
| K02 | Kapton tape<br><sub>Polyimide</sub> | 1 roll | Any |  | Check |  | Probably already on the bench. Also for the C1-C4 and C2-C3 side strips (0.1-0.2 mm Kapton or fish paper along the facing lines, 2026-11-07 review; p0-assembly.md, Side strips) and the leak-test cover over the vent hole. |
| K03 | Dispensing tips 14-16 ga tapered<br><sub>For GEL 30</sub> | 1 pack | Any |  | **To order** |  |  |
| K04 | Leak-detection fluid<br><sub>Or soapy water</sub> | 1 | Any |  | Check |  | Vacuum-jar bubble test, p0-assembly step 6. |

### Tools

| ID | Item | Qty | Vendor | Cost (USD) | Status | Ordered | Notes |
|---|---|---|---|---|---|---|---|
| T01 | AWithZ P20B spot welder with handheld pens<br><sub>14.6 kW, 1600 A</sub> | 1 | [AWithZ eBay store / diy500amp](https://www.ebay.com/str/awithz) | 255.00 | Check |  | About 255 on 2026-10-23. Mark Have if already bought. |
| T02 | Hollow punch 15 mm<br><sub>uxcell single punch</sub> | 1 | [Amazon (uxcell)](https://www.amazon.com/uxcell-Leather-Gasket-Strap-Hollow/dp/B01N4OJ2H6) |  | **To order** |  | Foam ring ID. |
| T03 | Hollow punch 20 mm<br><sub>uxcell single punch</sub> | 1 | [Amazon (uxcell)](https://www.amazon.com/uxcell-Leather-Gasket-Strap-Hollow/dp/B01MT9JVZ1) |  | **To order** |  | Foam ring OD (pocket is 21.4). |
| T04 | Vacuum jar + hand pump with gauge<br><sub>Readable to -50 kPa; food-vacuum or resin-degassing pot</sub> | 1 | [Best Buy Auto Equipment (Mityvac MV8255) / any](https://bestbuyautoequipment.com/Mityvac-MV8255-p/mitmv8255-03.htm) | 83.00 | **To order** |  | Pump suggestion; any pump with a gauge works. |
| T05 | 0.01 g scale<br><sub>For dosing ~1.9 g of gel per zone</sub> | 1 | Any |  | Check |  |  |
| T06 | Tag-Connect TC2030-IDC-NL (+ TC2030-CLIP)<br><sub>One cable for J301 SWD and J302 gauge</sub> | 1 | [DigiKey](https://www.digikey.com/en/products/result?keywords=TC2030-IDC-NL) |  | Check |  | p0-bringup-and-training.md lists it as part of the bring-up kit. |
| T07 | EV2400 (clone) and XDS110 (LP-MSPM0G3519 LaunchPad)<br><sub>Gauge setup and CC2340 flashing</sub> | 1 each | Have |  | Have |  | Already in the bring-up kit. |
| T08 | USB-UART adapter, 3.3 V logic<br><sub>Any CP2102 / CH340 / FT232 with 3.3 V I/O; RX only to J301 pin 6 (UART_TX on DIO18)</sub> | 1 | Amazon / DigiKey |  | Check |  | Bring-up logs from the CC2340 (p0-bringup-and-training.md). Mark Have if one is in the kit. |
| T09 | USB-I2C adapter for the TPS25751 patch loader<br><sub>MCP2221A or FT232H breakout, 3.3 V, wired to J302 SDA/SCL/GND</sub> | 1 | [DigiKey / Adafruit](https://www.adafruit.com/product/4471) |  | Check |  | Loads the TPS25751 bundle with the CC2340 held in reset (NRST low). The EV2400 may also work; buy only if it does not. |
| T10 | AC internal-resistance meter (1 kHz)<br><sub>Any 1 kHz AC battery IR tester that resolves well under 1 mOhm</sub> | 1 | Any |  | Check |  | Cells are matched to within 10 mV and 1 mOhm on an AC (1 kHz) meter (p0-assembly.md, Materials and tools: Cells). Mark Have if one is in the kit. |

<!-- tracker:end -->
