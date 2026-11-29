# Pre-order tweaks (2026-11-29)

Nine small fixes to the P0 schematic and board, made before the first order. They come from the pre-order review of
2026-11-29 ([report](https://claude.ai/artifact/GLSGALvfir64FEshKcx1TQ)), which found nothing that had to be fixed and
listed eleven optional tweaks. Logan approved all but two on 2026-11-29 ("skip 9 and 11"). The numbers below are the
report's.

The work started from the board of the track clean-up pass ([`../clean1/README.md`](../clean1/README.md), commit
`c54ee4e`), so this board also carries the straightening pass ([`../kink1/README.md`](../kink1/README.md)).

- [`sch_tweaks.py`](sch_tweaks.py): the schematic side (tweaks 1, 2, 10), by text edit with `../../tools/schlib.py`.
- [`pcb_tweaks.py`](pcb_tweaks.py): the board side (all nine), with KiCad 10's `pcbnew` in the `kicad/kicad:10.0`
  Docker image. Every coordinate is in the script. It refills the zones and saves.
- [`checks/`](checks/): netlist diff, board diff, KiCad DRC report, solver numbers before and after.

## What changed

| # | Finding | Change | Where |
|---|---|---|---|
| 1 | The gauge ground CELL_1N met the shunt's cell side CELL_N only through the 1N Kelvin wire. TI ties them on the board (BQ40Z50-R2 datasheet 9.2.2.1.4, SLUA660 2.3 / 2.4). With the wire open or not yet fitted, the gauge and the BQ294700 ground floated a diode drop up | New **R127, 10 Ω 0402** (C25077) from CELL_1N to CELL_N, between the 1N hole J115 and the PACK− hole J108. With the Kelvin wire fitted it carries nothing | (89.40, 135.60), F.Cu |
| 2 | With R126 not fitted the gauge FUSE pin floated (datasheet: tie to VSS if unused) | **JLC fits R124 and R126; Q104 is the part left off** instead. The heater of F102 still has no return until Q104 is fitted by hand, and R126 + R125 now hold the FUSE pin low | BOM / CPL, DNP flags |
| 3 | U504 (port 2 5 V buck): VIN pin on one via, its 0.1 µF cap C546 on another with no top-layer link; the GND pour island of pin 4 and C546 on one via | 0.3 mm F.Cu link pin 3 to C546 pad 1 (the pin now sits on two vias and the cap closes the loop on the top layer); two more GND vias in the island | link (94.64, 86.32) to (95.85, 86.08); vias (93.45, 85.05), (94.85, 84.20) |
| 4 | TPS25751 DRAIN pad (pad 40, the heat exit of the power-path FETs) had no copper on the back beyond the pad | **B.Cu DRAIN pour** around each back pad, priority 20 over the GND fill | port 1 13.7 mm², port 2 11.5 mm² (pad alone 4.1 mm²) |
| 5 | Silk labels away from their pads | "WAKE" beside TP113, "T3" beside J119, "T3R" beside J120 (they overlapped), "T2R" under J118 and up from 0.6 to 0.8 mm. "1N" moved to the right of J115 to make room for R127 | bottom edge of the board |
| 6 | Five GND pins hung on 0.11 mm pour necks | 0.2 mm F.Cu link from each pin to its exposed pad | U401.3, U405.8, U405.13, U505.8, U505.13 |
| 7 | TPD6S300 VBIAS caps 3.9 and 5.3 mm from the pin, through two vias and an inner layer | **C451 and C551 moved to 0.8 mm above pin 3**, on F.Cu, with a straight GND track to pins 18 to 20 and a GND via on the way. On port 1 the C_CC2 track from J401.B5 was moved to make room: it now runs along the connector pads first | C451 (105.145, 70.80), C551 (96.67, 70.80) |
| 8 | BLE RF feed went through two vias and 2.4 mm of In3, with a 5.2 mm stub to the DNP cap C314 | **C313 turned 180°**: its RFIO pad is now right above U301 pin 4 (0.5 mm of F.Cu between them, no via), and the stub to C314 is 0.9 mm | C313 at (116.76, 117.96) |
| 10 | TPD6S300 D1 / D2 open (datasheet 9.2.2.6: unused Dx to GND) | Pins 19 and 20 to GND on both ports, joined to pin 18 with a 0.2 mm track | U405, U505 |

Not done, as decided: 9 (more room around the wire pads J108 to J120) and 11 (a gate Zener on Q101).

Seen on the way and left alone, because they were not part of what was approved: the F.SilkS title text that sits
off the board edge, the B.SilkS "GEL 30 2.3 g" texts (the dose is 1.9 g per zone now) and "P+" touching R126 pad 2.

## Pictures

Before on the left, after on the right. Copper red (front) or blue (back), solder mask openings pink, silk yellow.

| | |
|---|---|
| 1 and 5: R127 between the PACK− and 1N holes; "WAKE" and "1N" | ![](img/1_r127_silk.png) |
| 3: U504 | ![](img/3_u504.png) |
| 4: DRAIN pour, port 1, back | ![](img/4_pd_drain_port1_back.png) |
| 4: DRAIN pour, port 2, back | ![](img/4_pd_drain_port2_back.png) |
| 5: "T3", "T3R", "T2R" | ![](img/5_silk_ntc.png) |
| 6, 7, 10: U405 (port 1) | ![](img/7_10_u405.png) |
| 6, 7, 10: U505 (port 2) | ![](img/7_10_u505.png) |
| 8: RF feed at U301 | ![](img/8_rf.png) |

## Checks

| Check | Result |
|---|---|
| Netlist, before against after (`checks/netdiff.txt`) | Only R127 (pin 1 CELL_1N, pin 2 CELL_N), U405 / U505 pins 19 and 20 to GND, and the DNP flags of Q104, R124, R126 |
| ERC | 0 errors. 21 warnings (17 before): the four new ones are D1 / D2 on GND, the same accepted kind as the GPIO pins tied to GND |
| KiCad DRC with schematic parity (`checks/drc.json`) | 0 errors, 0 unconnected, 0 parity issues. 9 warnings (17 before): the 5 thin-neck warnings of tweak 6, the "T3" / "T3R" overlap, the "T3R" pad clip and the "T2R" text height are gone; nothing new |
| Board diff (`checks/boarddiff.txt`) | One new footprint (R127), three moved or turned (C313, C451, C551), four pad nets (D1 / D2), three DNP flags; 52 track segments and 6 vias removed, 37 segments and 4 vias added; two new zones; five texts moved. Outline, rule areas and design rules identical |
| Cup fit (`../mechcheck.py`) | 0 failed checks with C451 and C551 at their new places |
| 16 power path resistances | All the same to 0.01 mΩ |
| Sense taps of both chargers | Unchanged (−0.06 / −0.58 / +0.02 / +0.94 %) |
| Gauge shunt tap error, port 1 / port 2 current | +0.78 / +0.81 % to +0.82 / +0.84 %. R127's pads take a little F.Cu ground pour beside RS101. The gauge's current gain is calibrated on day one, so this does not matter |
| Hot loops | Port 2 5 V buck 0.392 to 0.387 nH (tweak 3); the other six unchanged |
| Gate loops | All eight unchanged (sum 43.6 nH). None of the tweaks touches a gate net |
| Switch-node pick-up | Unchanged: the two TS nets 126.7 and 91.0 mV as before, everything else under 7 mV (port 1 I2CC_SCL 4.4 to 4.5 mV) |
| Highest via current | 2.25 to 2.26 A. 947 vias (949 before) |

The solver numbers are `checks/solver_before_after.txt` (`cd ../compare; python3 cmpsum.py clean pre`; the tag `pre`
is this board, `clean` the board before).

## Bring-up and assembly now say Q104

`docs/production/p0-assembly.md`, `docs/production/p0-bringup-and-training.md`, the gauge sheet's note 16 and
tracker line L04 used to say "R124 / R126 are not fitted; fit them after the seven pack voltages read right". They
now say the same of **Q104** (AO3400A, SOT-23, beside F102). One AO3400A per board has to be bought loose; the
5.1 kΩ resistors that were on the DigiKey list for this are no longer needed.

## To rerun

```
# schematic (once, on the sheets before the tweaks; new symbols get new UUIDs)
cd hardware/Production && python3 groundup/preorder/sch_tweaks.py
# board: in the kicad/kicad:10.0 container, from the board before the tweaks
python3 groundup/preorder/pcb_tweaks.py <before.kicad_pcb> <after.kicad_pcb>
# then
hardware/Production/jlc/make_package.sh
```

`pcb_tweaks.py` ties R127's footprint to the UUID of the R127 symbol that is in `gauge.kicad_sch` now. If the
schematic script is run again on old sheets, put the new UUID into `pcb_tweaks.py` or the parity check will report
R127 as missing.
