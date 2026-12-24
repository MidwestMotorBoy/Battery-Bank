# Monolith Battery Bank: Current Design Spec

Last updated 2026-12-24 (cell change to the Linkdata 70P; the rest is as of 2026-11-13). This file is the single source of truth for the Monolith design; it replaces `docs/project/monolith-next-actions.md`. Update it when a decision changes.

## Overview

Monolith is an ultralight 98 Wh backpacking power bank: four Linkdata INR21700S-70P cells in 4S1P, two identical bidirectional USB-C PD ports (100 W burst, about 40 W sustained), a BQ40Z50-R2 gauge, and a TI CC2340 Bluetooth LE MCU that talks to an iPhone app. The design of record is the production P0 board inside the MJF nylon "cup" enclosure. Nothing has been built or bench-tested yet, so every number here is a design value.

This spec was first written from the repo's `master` at commit a490f98 (2026-10-21) and was last checked against `master` at 415007f (2026-11-12): the mechanical model, the schematic, `ordering/parts-tracker.csv` and the dated decisions. Where sources disagree, the newest one wins and the conflict is listed under Contradictions. In order of authority: the repo README and `hardware/Production/README.md` (10-21), `docs/firmware/charge-and-thermal-policy.md` (10-21), the `app` branch GATT spec (10-16), the project's `monolith-next-actions.md` (10-16), then older notes and memory.

| Item | Current design |
| --- | --- |
| Energy | 98 Wh typical (4 × 24.5 Wh as printed on the cells), 96 Wh rated, under the 100 Wh carry-on limit |
| Pack voltage | 14.0 V nominal (4 × 3.5 V, printed on the cells), 16.8 V full, 11.2 V floor (2.8 V per cell) |
| Ports | 2 × USB-C PD, each bidirectional, 5–20 V, up to 5 A |
| Output | 100 W while the hottest cell NTC (the front cells' NTCs are on the board, over the gap filler) is at or below 44 °C, then a linear derate to about 40 W sustained |
| Charging | Up to 4.55 A into the pack, following a temperature ramp. About 1.6 h from 5 % to 95 % on one 100 W charger at 25 °C (modelled) |
| Wireless | Bluetooth LE (CC2340R5MODA), custom GATT service, signed OTA updates |
| Board | One 43.2 × 74.35 mm 6-layer board along one face of the cells. The layout is the script-built board on `master` (commit dd34285), which Logan chose as the design on 2026-11-13; the earlier hand-routed layout (approved 2026-10-30) is history (see Boards and enclosure) |
| Enclosure | MJF PA12 cup with an O-ring bottom cap and TPU bumpers. No metal, no potting |
| Size and mass | 60.9 × 52.7 × 95.5 mm, about 402.2 g (modelled 2026-11-13 with the parts of the script-built board, the same figure as with the hand-routed board on 2026-11-12; 399.6 g on 2026-10-31, before the 2026-11-03 cup ribs and the 2026-11-11 rail spines) |
| Cost (estimate) | About $105 per board at 5 boards, about $205 per finished pack with the 70P cells at $19.78 each |

## System architecture

![Monolith P0 system architecture](spec-architecture.png)

The gauge sits between the cells and a shared pack bus; each port's BQ25756 can charge from or source to its USB-C connector, and the MCU sets policy over one I2C bus without carrying power itself.

## Cells and pack

The pack is four Linkdata INR21700S-70P 7000 mAh cells in 4S1P, adopted on 2026-12-24 (Logan) in place of the BAK N21700CX-65E, which replaced the FEB 21700G on 2026-10-23. Only published figures are used: Linkdata's one-page data sheet and [Mooch's bench test](https://www.e-cigarette-forum.com/threads/bench-test-results-linkdata-70p-40a-60a-7000mah-21700.996042/). Sources, the comparison with the 65E and every check made for the change are in [`research_notes/Linkdata 70P/`](../research_notes/Linkdata%2070P/README.md).

| Item | Value |
| --- | --- |
| Capacity | 7000 mAh typical, 6860 mAh rated (7156 and 7214 mAh measured by Mooch); 3.5 V nominal, 24.5 Wh. The one-page sheet says 3.6 V / 25.2 Wh, which would put the pack at 100.8 Wh: buy cells printed 3.5 V / 24.5 Wh |
| Charge | 4.20 V. 7 A standard (1C), 14 A max (2C), cell surface −10 to 60 °C. No absolute maximum voltage or temperature-stepped table is published, so firmware keeps the ramp below (0–45 °C, capped at 4.55 A = 0.65C) |
| Discharge | 40 A max (fan-cooled; Mooch rates it 30 A in still air), cell surface −30 to 80 °C. End voltage 2.5 V; floor used: 2.8 V per cell (the gauge's empty point since 2026-12-24; it was set to 3.0 V before). Usable at 1 A, modelled: 92 Wh, against 83 Wh at 3.0 V |
| Resistance | AC ≤ 5.5 mΩ at 1 kHz (4.97 and 4.98 measured). DC ≤ 18 mΩ, 10 s at 1C (10.4 and 10.7 measured by Mooch) |
| Size and mass | Ø21.35 ± 0.15 × 70.8 ± 0.2 mm, 70.8 ± 1.5 g (283 g for four) |
| Cycle life | ≥ 60 % after 400 cycles at 7 A charge / 7 A discharge. Shorter than the 65E's rating (≥ 80 % after 501 at gentler currents); this pack's lower currents should help |
| Price | $19.78 at CH-AmpX (in stock 2026-12-24), $22.95 at DIY500AMP; bare, no protection |

- **Interconnect:** spot-welded pure nickel, with an AWithZ P20B (`docs/production/spot-welding.md`). Series strips 0.2 × 10 mm. **Every lead to the board is a wire (2026-10-24).** PACK− / PACK+ (option C): a 0.2 × 7 mm nickel pad welded to the cell, with an 18 AWG power wire (TE 100G0111-1.00-0, Zerohal 100G, 1.00 mm² 19/0.25 tinned copper, 1.69–1.80 mm OD, 125 °C, since 2026-10-31) into a Ø1.5 mm plated hole. **Sense leads (Logan, 2026-10-24):** the three cell taps (J109–J111) and the two Kelvin leads (J115 / J116) are 28 AWG XL-ETFE wires (TE 55A0111-28-9, the Spec 55 twin of M22759/32-28: 7/36 tinned copper, 0.64–0.74 mm OD, 150 °C, since 2026-10-31) into Ø0.8 mm plated holes in 1.5 × 1.4 mm pads. CELL1 and CELL3 wires solder to a short flat tongue on the top strips; the CELL2 wire solders to the middle of the bottom strip and runs in a 1.0 × 0.95 mm channel in the carrier's bottom frame. All wires are soldered to the nickel on the bench, then to F.Cu. No springs or connectors.
- **Matching:** all four from one batch, within 10 mV and 1 mΩ (AC 1 kHz). Measure each diameter; the cup is designed to 21.85 mm.
- **Carrier:** an MJF PA12 carrier holds the cells at 23.25 mm pitch, with webs between the front and back pairs. The board's heat goes into the two front cells, so those run hottest.
- **Short circuit:** about 580 A at PACK_P with cells at their measured 5 mΩ AC (`research_notes/Linkdata 70P/short_circuit.py`). The BAK cells also measure about 5 mΩ, so they would have given about 565 A; the 400 A of the 10-23 study came from BAK's 8 mΩ limit. The protection parts stay as they are (see Battery management and protection).
- **Future trial:** the carrier should accept a Molicel P60B/P60C later (lower resistance still; the short-circuit checks done for the 65E cover most of it).

## Battery management and protection

A TI BQ40Z50-R2 gauge is the pack's authority on cell voltage, current, temperature and state of charge, with three independent protection layers behind it.

| Layer | What | Trips on |
| --- | --- | --- |
| 1. Gauge | BQ40Z50-R2 (SMBus 0x0B), BSC007N04LS6 CHG/DSG FETs, 1 mΩ 1206 shunt | COV 4.25 V per cell (TI default 4.30 V; 4.25 V was BAK's absolute limit, and Linkdata publishes none), OTC 45 °C, UTC 0 °C, OTD 60 °C, OCC ≈ 5 A, OCD1 ≈ 12 A, OCD2 ≈ 14 A, CUV at 2.6 V per cell, below the 2.8 V empty point (Term Voltage 11.2 V). Full P0 data-flash list: `docs/production/p0-bringup-and-training.md` section 3 |
| 2. Hardware | BQ294700 per-cell OVP firing a TLC WSFB1514 15 A chemical fuse (F102) through Q104 | Cell overvoltage at 4.35 V ± 24 mV, independent of the gauge. Kept on 2026-11-07 although the BAK cell's absolute limit was 4.25 V (Linkdata's sheet shows the 70P cycled to 4.4 and 4.5 V at reduced life): it is TI's usual pairing for 4.2 V cells, the gauge COV at 4.25 V acts first, and the 4.25 V BQ294701 would nuisance-blow F102 (about 5 mV of margin at 60 °C). BQ294702 (4.30 V) and BQ294703 (4.325 V) fit the same footprint if this changes |
| 3. Firmware | MCU cross-checks and the charge/thermal policy | Everything above, with smoother limits |

- **Temperature inputs:** four 10k NTCs, one per cell, on TS1–TS4 (the front cells' are SMD on the board, the back cells' are wired), plus the gauge's die temperature as the FET sensor (Temperature Mode = 0x01; the default 0x04 would make TS2 a FET sensor). The policy acts on the hottest cell, which in the cup is a front cell.
- **Front-cell NTCs (2026-10-28, `research_notes/Pack thermal BAK 65E/smd-ntc.md`):** TS1 (C1) and TS4 (C4) are SMD 0402 NTCs on B.Cu, TH101 / TH104 (NCP15XH103F03RC), in the outer bottom corner of each gap-filler zone at |y| 15.5 mm, z 29 mm, outboard of port 1's BQ25756 and under the gel. They read the board there, which the model puts 0.6–3.8 K above the hottest point of that cell's can in every case and never below it. Next to the FETs or inductor the board read up to 8–10 K high, with an error that changes with load, so the spot has to be rechecked if the port stage moves (`smd.py`, `SMD_LAYOUT=p0b`). They replace the wired beads on the cans' hot stripe of 2026-10-24 (`ntc-placement.md`), which read within 0.3 K but needed foam caps, taped leads and the J102 / J107 pads. The back-cell NTCs (TS2, TS3) stay wired at mid-length facing the pack centre. The gauge's over-temperature checks use the hottest of TS1–TS4 and its under-temperature checks the coldest (TRM §2.8); set `Temperature()` (which the charge ranges use) to the hottest, `DA Configuration[CTEMP1:0]` = 0, 0.
- **JEITA ranges in data flash:** T1 0 / T2 5 / T3 15 / T4 44 / T5 45 °C with 650 / 3250 / 4550 / 2275 mA. T4 moved from 40 to 44 °C on 2026-10-24 so the gauge's warm current stays under the firmware ramp instead of cutting in with a step. OTC recovery 42 °C.
- **Ship mode:** gauge SHUTDOWN, pack drains 3–4 µA. Entered from the app, after two weeks idle, or at RSOC ≤ 5 %, never with a cable attached. Wakes when a charger is plugged in (wake-on-USB is unproven; TP113 to TP106 is the manual wake).
- **Training on P0:** there is no separate training board. BQStudio and the EV2400 clone connect through the J302 "GAUGE" Tag-Connect, with J113/J114 wire pads for the learning-cycle load. The Linkdata 70P needs its own chemistry ID (the 2026-12-20 GPCCHEM run was on BAK cells and does not carry over), then a learning cycle per TI SLUA903, and the golden image goes in the repo.
- **Considered and not adopted:** BQ41Z50 (not a drop-in, $7.44 vs $1.96, and still needs an external second-level protector). Worth a look for a later spin.
- **Protection FETs (decided 2026-10-23):** Q101/Q102 are the Infineon **BSC007N04LS6** (LCSC C534274; TDSON-8 FL 5 × 6 mm, 0.70 mΩ max at 10 V, Qg 94 nC, Qgd 11.2 nC, ID,pulse 1524 A, EAS 674 mJ, 175 °C; 1,471 at LCSC, about $1.25). This is a package change from the 3.3 × 3.3 AGM404AP1: a standard power-SO8 land (S 1–3, G 4, D 5–8 plus tab), about +22 mm² and +0.1 g per FET, and the common drain can be one shared pour. It replaces the BSZ018N04LS6 picked earlier the same day (only 93 in stock) and the XRS120N04D before it. Both FETs together lose about 0.09 W at 100 W, against 0.23 W for the BSZ018 and about 0.7 W for the AGM. **Short circuit, redone 2026-12-24** with the datasheet's own Zth, SOA and gate curves (`research_notes/Linkdata 70P/`): about 580 A with the 70P (565 A with the BAK cells as measured). Q102 rises about 75 K in a 49 µs turn-off, to about 125 °C from a 50 °C pack, against its 175 °C limit. With the gauge's detection time at its limit it reaches about 144 °C. If the gauge's gate driver were also at its slowest limit (300 µs), Q102 would pass 175 °C with either cell, so the P0 short test, on a welded pack, has to measure the gate fall time. The 10-23 estimate this replaces used 400 A, from BAK's ≤ 8 mΩ limit. The BSC007 has the smallest Qgd of the sub-1 mΩ parts, which is why it needs no gate speed-up; parts with 20–25 nC of Qgd (TPHR8504PL, NTMFS5C410NL) would spend about twice as long turning off. Options: `research_notes/protection-fets/options.md`. Gauge settings: SCD1 with RSNS = 1 at about 133–155 A with a 61 µs delay, and SCD2 at about 89–100 A with ≤ 244 µs. Try SCD1 at 0 µs on P0: it roughly halves the full-current heating if nothing nuisance-trips. F102 needs no change. It is not what clears a short (its datasheet break rating is 50 A), and a 580 A trip passes about 47 A²s (about 28 with SCD1 at 0 µs), against roughly 270–600 A²s to melt it. A FET that fails shorted remains a gap that no 15 A fuse can close. The 1 mΩ shunt takes about 47 mJ per trip, which is a few kelvin.

## Ports, charging and power policy

Each USB-C port is an identical, self-contained power stage, so either port can charge the pack or source up to 20 V / 5 A. Both stages share one pack bus (PACK\_P) behind the gauge shunt, so the gauge sees net current during pass-through and dual-port charging.

**Per port (P0 part numbers):**

| Function | Part | Notes |
| --- | --- | --- |
| PD controller | TPS25751A (TPS25751ADREFR, adopted 2026-12-05: the TPS25751D went out of stock and JLC cancelled the pre-order; pin-identical REF package, PD 3.2 silicon, configured with a TPS25751A bundle from TI's USBCPD Application Customization Tool 2.x, which lists the BQ25756 for it). Hand-fitted on P0 (no LCSC stock) | I2C 0x20 (USB1) / 0x21 (USB2), SafeMode dead-battery strap, own 512 Kbit EEPROM. It is the I2C master for its charger; the MCU reaches the BQ25756 through `I2Cr`/`I2Cw` |
| Buck-boost charger | BQ25756 | 500 kHz (R412 49.9k), R413 11.8 kΩ on ICHG (4.07–4.45 A hardware ceiling) with EN\_ICHG\_PIN = 0 written by the configuration, so the charge limit is set by ICHG\_REG; a watchdog reset falls back to the pin ceiling (decided 2026-11-07, see Decided: resistor). VFB\_REG 0x0F / 0x0E for 16.80–16.82 V with the 100k / 10k FB divider. DIS\_STAT\_PINS = 1, own TS NTC on the FET copper |
| Power FETs | 2 × Vishay SiZ240DT | 40 V half-bridge per leg. LCSC had only 2 in stock on 10-19; supply them to JLC yourself |
| Inductor | Coilcraft XGL7030-332MEC, 3.3 µH (loss cut 3) | 3.1 mm, on the APS0730 pads; consigned (not at JLC). P0 A/B against the APS0730M2R2F |
| Sense resistors | 5 mΩ RAC (0805) and RBAT (1206) | TI fixes RBAT at 5 mΩ |
| 5 V source rail | TPS62933 | Feeds PP5V and VCONN; enabled per port (EN\_5V1/2) |
| Port protection | TPD6S300 on CC, TVS2200DRVR on VBUS | No liquid detection on P0. D401/D501 are the Wuxi Maxinmicro TVS2200DRVR (LCSC C55616459) since 2026-10-31, same pinout and DFN-6 body as TI's (C523793 was short at JLC); check pin 1 in JLC's placement preview |
| Connector | Shou Han TYPE-C 16PCB1.6 IP68 (C55629729) | Right angle, 5 A / 20 V, seals in the cup's top wall |
| Bulk caps | USB side 4 × 22 µF + 2 × KEMET T593V 68 µF polymer tantalum (2.0 mm, since 2026-10-31; was CA55 47 µF); PACK\_P 3 × 22 µF per port + 6 shared | All parts ≤ 3.1 mm tall |

The 3.3 V rail is a TPS62177 buck with a sleep pin the MCU controls (3V3\_SLEEP).

**Power-stage review (2026-10-27): keep the P0 parts.** Logan asked whether a different IC set or GaN would package better at the system level ([report](https://claude.ai/artifact/1BiHmf1qpk2iYvnEFZNc6p)). Answer: no, and Logan approved keeping everything as it is.

- **Why mass doesn't move:** the board outline is set by the cell face, so freeing area doesn't shrink the board, carrier or cup. The F.Cu height zone (3.2 mm, set by the inductor) could drop to about 2.5 mm at best, because the 1210 bulk caps are about 2.5 mm tall: about 0.5 g and 3.5 cc. Any IC swap saves at most about 1 g per port. Each port is 95 parts and 739 mm² of courtyard (69 % of the board's part area, `Production` at 6fa088e).
- **Considered and not adopted:** BQ25798 (a TPS25751-supported charger with integrated FETs, about −125 mm² per port, but OTG tops out at 3.32 A, about 60–65 W per port); MP2760 (integrated FETs, but not a TPS25751-supported charger, so firmware would retune it on every PD contract); Infineon PMG1-B1 and Richtek RT7885 (PD + buck-boost + MCU in one chip, but still four external FETs plus external VBUS FETs, and a second firmware project per port); IP2366/IP2368 and SC8815-class power-bank SoCs; BQ25758 (a converter, not a charger).
- **GaN, not adopted:** the BQ25756 can't drive GaN (silicon dead time, unclamped bootstrap, 600 kHz ceiling, and the ~6 V GaN gate limit rules out the 9 V drive). A GaN stage built on another controller (Richtek RT6190 with EPC 40 V FETs) would save about 0.2–0.4 W at 100 W over silicon with the 9 V drive and the leg-B split, at the cost of a new power stage and new charger control firmware.
- **Port protection stays the TPD6S300.** Dropping it for ESD diodes was checked and rejected: TI's own TPS25751 EVM protects CC with a TPD4S201, and the TPS25751's CC pins are only ±1 kV HBM. The 3 µA TPD2S300 would save about 170 µA of idle current (about 1 % of charge over the two weeks before ship mode), but its 0.4 mm-pitch WCSP needs a 0.15 mm via in the centre ball, which is why it was replaced on 10-18. The U405 / H104 peg clash is fixed by moving parts (`hardware/Production/README.md`), not by a part change.

**Charging (decided 2026-10-21).** Firmware writes `ICHG = min(gauge ChargingCurrent, ramp(hottest cell), 4.55 A)` once a second, split across both chargers if both ports are sinking.

| Hottest cell | Charge current |
| --- | --- |
| ≤ 0 °C | 0 |
| 1–5 °C | 0.65 A |
| 5 → 6.5 °C | ramp to 3.25 A |
| 6.5–15 °C | 3.25 A |
| 15 → 16.5 °C | ramp to 4.55 A |
| 16.5–42 °C | 4.55 A |
| 42 → 44.5 °C | ramp to 0 (gauge OTC at 45 °C is the backstop) |

- Stop at the max SOC setting (default 95 %, 60–100 % from the app), with a periodic 100 % balancing charge, a "charge to 100 % once" command and trip mode. An optional "longevity" charge to 4.10 V is proposed.
- Solar: the Dark Energy 15 W panel is the reference source, including plain 5 V with no PD. BQ25756 VINDPM and MPPT, riding through panel dropouts.
- Dual-port charging, pass-through (charge setpoint raised by the output load), and loop detection when a cable joins the pack's own two ports.

**Discharge: burst, then sustain (retuned 2026-10-28 for the front NTCs on the board).** The PD offer stays at 100 W until the hottest cell NTC reaches 44 °C, then ramps down to 40 W at 48 °C. The board NTCs read 1–3 K above the can under load, so the ramp sits 2 K above the 10-24 one (42 → 46 °C, set for NTCs on the can); that gives back the same energy (`smd-ntc.md`). The charge ramp stays where it was.

| Hottest cell NTC | Allowed output |
| --- | --- |
| ≤ 44 °C | 100 W |
| 44 → 48 °C | ramp 100 → 40 W |
| 48–52 °C | 40 W |
| 52 → 59 °C | ramp to 0 |
| ≥ 60 °C | 0 (gauge OTD) |

- `P_allow` also takes the board ramp (55 → 70 °C on the charger TS) and a low-pack-voltage limit. It changes the offer by re-advertising Source Capabilities in 5 W steps: down at once, up only after 2 K of cooling and 10 s. Hardware backstops in source mode: BQ25756 IBAT\_REV 10 A (5 A until the 9 V gate-drive test passes, `docs/devboard/bringup-config-checklist.md`), gauge OCD1 ≈ 12 A, OCD2 ≈ 14 A and OTD 60 °C.
- Model results with the front NTCs on the board (TH101 / TH104), port 1's stage where Logan's 10-27 layout puts it and the 10-28 thresholds (`research_notes/Pack thermal BAK 65E/smd-ntc.md`), at 25 °C in still air:
  - 100 W from one port: about 6.0 min of full power, then 40 W; 47.1 Wh in the first 40 min (the wired design gave 47.2 Wh). Hottest can 46.6 °C, hottest board part 58.0 °C, outer face over the board 47.4 °C.
  - 60 W: 40.2 Wh in 40 min, hottest can 46.6 °C (wired: the same energy, 46.2 °C).
  - Charging from one 100 W charger: about 98 min from 5 % to 95 % (wired: 93 min); hottest can 41.8 °C. Pass-through: 53 % charged after 2 h (wired: 65 %). Straight onto a charger after a 100 W run to empty: the can stays at or below 43.7 °C while current flows.
- Model results with the wired NTC on the hot stripe and the 10-24 thresholds (42 → 46 °C; `research_notes/Pack thermal BAK 65E/ntc-placement.md`), at 25 °C in still air, stage where the model first assumed it:
  - 100 W from one port: about 6.8 min of full power (the 55 °C board ramp ends it), then 40 W; 46.9 Wh in the first 40 min, against 40.8 Wh with the 10-23 policy. Hottest can 45.9 °C, hottest board part 59.5 °C, outer face over the board 48.7 °C. Empty at about 93 min with the same 89 Wh. At 35 °C ambient: 1.3 min of full power, 33.2 Wh in 40 min, hottest can 50.3 °C.
  - A 44 → 48 °C ramp gives another 2 Wh in 40 min for a 47.6 °C can and a 50 °C outer face: worth trying on P0.
  - Charging from one 100 W charger: about 93 min from 5 % to 95 %, trimmed by the 42 °C ramp after about 25 min; hottest can 42.9 °C. With the old NTC the charge took 89 min, but the stripe reached 44.6 °C while the NTC read 41 °C.
  - Pass-through (100 W in on USB1, 30 W out on USB2): board part 60 °C, can 44.3 °C, outer face 50 °C; 64 % charged after 2 h. With the old NTC it reached 83 %, but only by running the stripe at 48 °C, above BAK's 45 °C charge limit.
  - Not rerun with the new policy (10-23 runs): split 65 + 35 W, about 8 min of full power; 60 W, full power for about 30 min, then 40 W; 30 W, nothing derates and the pack lasts about 3 h, cans at or below 37 °C; two 45 W chargers, about 85 min.
- The 2026-11-11 rail spines displace part of the gel and cost about 12 % of its B.Cu-to-can conductance (`docs/mechanical-design.md`). None of the results above includes that yet; rerun the burst and charge cases before tuning on P0.
- Heat at 100 W out is about 6.1 W: 2.3 W in the cells and 3.8 W on the board (the FEB-cell estimate was about 12 W, 6.5 W in the cells). The power stage is now the main heat source; it heats the front cell under it through the gap filler, so a front-cell NTC ends the burst, with the stage about 1 K short of the 55 °C board ramp.
- Check the thresholds on P0 against thermocouples on each front can's stripe (z 40–48 mm) and on the can facing TH101 / TH104. If TS1 / TS4 read more than 1 K differently from the offsets in `smd-ntc.md`, move the discharge ramp by the difference. Leave the charge ramp unless the 100 W-then-charge test says otherwise.

**Port sharing (decided 2026-10-23): a user setting.** Both ports share `P_allow`. In **USB1 priority** mode (the default), USB2 keeps a guaranteed minimum (10–30 W, default 20 W) and USB1 gets the rest. In **Balanced** mode, the port with the larger contract gives way first. Either way, the two contracts never add up to more than `P_allow`, even briefly: lower one contract before raising the other.

**Loss cuts (adopted 2026-10-23; see Decided: the four loss cuts)** (about −1.6 W at 100 W; the gate drive is fitted but off by default): BSC007N04LS6 protection FETs in 5 × 6 (was XRS120N04D, then BSZ018N04LS6); a 9 V gate-drive LDO (TPS7A4101, U406/U506) per port, enabled by TPS25751 GPIO6 low (`GPsl` on, `GPsh` off) and only while REGN is up; Coilcraft XGL7030-332 at 500 kHz; thicker nickel (0.2 × 10 mm).

## MCU, sensing and Bluetooth

The MCU is a TI CC2340R5MODA Bluetooth LE module (Cortex-M0+, 512 KB flash / 64 KB RAM, integrated antenna), bought from TI.com at about $4 and consigned to JLC. It replaced the STM32WB1MMC on 2026-10-14 for cost and stock.

| Signal | Pin | Notes |
| --- | --- | --- |
| I2C0 SCL / SDA | DIO6 / DIO8 | One bus: gauge 0x0B, TPS25751 0x20 and 0x21 |
| IRQ\_N | DIO11 | Wire-OR of both TPS25751 IRQs and the gauge BTP |
| CHG\_INH | DIO24 | 47k pull-up, so reset, hang or a blank MCU stops charging. MCU drives it low to allow charging |
| EN\_5V1 / EN\_5V2 | DIO3 / DIO4 | Per-port TPS62933 enables |
| 3V3\_SLEEP | DIO21 | TPS62177 sleep mode. CCFG bootloader trigger on DIO21 is off |
| UART\_TX | DIO18 | UART0 TX to J301 pin 6 (SWO position on the Tag-Connect) for bring-up logs; added 2026-11-07 |
| Free on P0 | DIO12, DIO20 | LED, reset button and UART headers were dev-board only |

- **Debug:** SWD over a Tag-Connect TC2030 (J301) with the XDS110 on an LP-MSPM0G3519 LaunchPad. Use a `.ccxml` set to "Target supplied power"; the default drives 3.3 V into the board's rail (measured 2026-10-20).
- **Toolchain:** LPF3 SDK 9.23, TI Arm Clang, SysConfig and gmake from CCS 21, UniFlash. Board files exist for the LaunchPad and the dev board; there is no P0 board file yet.
- **Board temperatures:** the TMP1075 sensors were removed in dev board rev A8 (2026-10-17). Temperatures now come from the gauge (`DAStatus2`: TS1–TS4, FET temperature, die) and each BQ25756's TS NTC (`TS_ADC`, read through the TPS25751). The USB-C receptacles have no sensor.
- **Bluetooth:** custom GATT service per the `app` branch spec v1.1, LE Secure Connections, Just Works in v1. Writes need a bond. Buttonless pairing window: 2 min after a cable attaches, or whenever no phone is bonded yet. Up to 4 bonds.
- **OTA:** TI OAD with MCUboot, ECDSA P-256 signed images, swap-with-revert, anti-rollback on production. The signing key lives on Logan's MacBook plus an offline backup.
- **Idle current:** about 230 µA on the dev board estimate, plus about 175 µA for P0's two TPD6S300s, so roughly 400 µA (about 4–5 % per month). Bluetooth advertising rate is the biggest unknown.

## Boards and enclosure

The production P0 board is the design of record and the first board planned to be built. **Its layout is the script-built board on `master`** (`hardware/Production/Monolith.kicad_pcb`, commit dd34285), by Logan's decision of 2026-11-13. The earlier hand-routed layout was approved on 2026-10-30 (PR #44) after the routed-board reviews ([`docs/reviews/2026-10-30-routed-board/`](reviews/2026-10-30-routed-board/README.md)) and is now history; its JLC order files are kept in `hardware/Production/retired/jlc-hand-routed/`. The 2026-11-07 pre-order review ([doc](https://claude.ai/artifact/PYN63oXeA49ij6e9uw4tzM)) found no wiring error; two board edits came out of it, both made on the hand-routed board on 2026-11-08 (PR #65, with F.Cu corner ground fills and a regenerated gerber zip): silk labels at the pack / NTC wire holes and a UART\_TX trace to J301 pin 6. The script-built board was made from the schematic after that review and routes UART\_TX as well. The checklist below is history from before routing.

**The layout (decided 2026-11-13).** Logan asked on 2026-11-09 for a ground-up, script-built re-layout of the same schematic, merged it in PR #66, chose on 2026-11-10 to keep it as `master`'s `hardware/Production/Monolith.kicad_pcb` (commit dd34285), and chose it as the design on 2026-11-13. It keeps the outline, stack-up, holes, USB-C connectors, wire pads, NTCs, antenna module, B.Cu parts and L401 / L501 of the hand-routed board, so it fits the same cup; every other part was placed again and all copper redrawn (`hardware/Production/groundup/`, where it is called the ground-up board). It is DRC clean but no person has reviewed it yet. The hand-routed board Logan approved on 2026-10-30 is the same file at commit `8dd9eb6`. What was redone for the script-built board on 2026-11-13: the renders, plots and layers PDF in `docs/hardware/` (`docs/hardware/board_pictures.py`), the mechanical model's board data (`hardware/mechanical/board/monolith_board.npz`, all 129 checks pass), the model pictures, the viewer and the STEP set. What still describes the hand-routed board and is history: the order files in `hardware/Production/retired/jlc-hand-routed/` (gerbers, BOM and CPL are one set for `8dd9eb6`), the board reviews in `docs/reviews/`, and the board-specific numbers of the studies in `docs/analysis/`. Before ordering, review the board in KiCad and make gerbers, BOM and CPL together (`hardware/Production/jlc/ORDER-NOTES.md`). Open PR #68 carries a cleaned-up version of the board (not merged).

| Board | State (repo, 2026-11-13) | Key facts |
| --- | --- | --- |
| Production P0, hand-routed (`hardware/Production/Monolith.kicad_pcb` at `8dd9eb6`) | History since 2026-11-13. Approved 2026-10-30 (PR #44), silk / UART / corner fills 2026-11-08 (PR #65); order files in `hardware/Production/retired/jlc-hand-routed/` | 301 schematic parts (261 placed), 43.2 × 74.35 mm, 6 layers, 1.6 mm, 2 oz outer / 0.5 oz inner, ENIG, filled vias. JLC assembles F.Cu (CC2340 module consigned); the 12 B.Cu parts (C208–C213, the four T593V, TH101 / TH104) are hand-fitted |
| Production P0, script-built layout (`master` since 2026-11-10, dd34285) | **The design** (Logan, 2026-11-13). DRC clean, not yet reviewed by a person; order files made 2026-11-14 (`hardware/Production/jlc/`) | Same schematic, outline, stack-up, holes, connectors, NTCs and B.Cu parts as the hand-routed board. In the 2026-11-10 comparison it is ahead or level on hot loops, gate loops, via current and copper loss, but cuts 258 mm of signal track into a ground plane (34 mm on the hand-routed board) |
| Dev board MonolithDev rev A8 (`hardware/DevBoard/`) | Routed, DRC clean, fab files generated. Repo says it was skipped on 10-18 and never ordered (see Contradictions) | 196 × 115 mm, about 430 parts, cell holders, test points, sleep-current section |

**P0 board changes before routing (history; all applied or superseded by the routed board):**

- [x] PACK− / PACK+ wire holes (option C, 2026-10-24, on the `Production` branch): J108 / J112 are Ø1.5 mm plated holes with a 0.4 mm ring at KiCad (86.975, 135.7255) and (113.025, 135.7255), locked, and the four `KO_B_wire_*` keep-outs (`BCU_WIRE_RUNS`) replace the old PACK / Kelvin finger tail keep-outs. The five sense holes already sit at the 6500 mAh positions
- [ ] Run KiCad DRC on the `Production` board after the wire-hole change (so far only a script check: outline, 0.25 mm edge rule, ring, courtyards of the placed parts, B.Cu parts in the wire runs)
- [x] Loss cuts 1–3 in the schematic (2026-10-28): Q101/Q102 BSC007N04LS6 on `MonolithDev:Infineon_PG-TDSON-8_6.15x5.15mm_D5-8`, the 9 V gate drive per port (U406, D410 in place of R420, D411, Q409, R452–R455, C457, C458; GPIO6 freed from the GND rail), L401/L501 XGL7030-332, R412/R512 49.9k, C411/C511 4.7 µF 25 V 0805. Checked by a script connectivity diff only (no KiCad in the cloud)
- [ ] Run ERC, then Update PCB from Schematic, and place and route the new parts (the loss-cut parts, including U406 / U506, D410, Q409, Q101 / Q102 BSC007N04LS6, L401 and R412, are on the board since `ed56285`; ERC and routing are still to confirm): about 25 mm² per port for the gate drive, Q101/Q102 grow from 3.3 × 3.3 to 5 × 6 (R413/R513 were to become 0 Ω; on 2026-11-07 Logan kept 11.8 kΩ, see Decided: the charge-ceiling resistor). Check the TDSON footprint against the BSC007N04LS6 datasheet's footprint drawing, and look up an LCSC code for R412/R512 (0201WMF4992TEE)
- [ ] Cup changes: B.Cu gap-filler zone with a dense thermal-via array, split carrier rails, four 2.6 × 2.2 mm peg slots for the Ø2.0 pegs (H101–H104, in place of the cover standoffs), rerun `make_board.py --keepouts` for the cup
- [ ] Fix DRC: port 1's stage (U403, Q402, C434, R446, R447) sits in the antenna keep-out; L401 is on B.Cu and belongs on F.Cu
- [ ] Make C302–C304 0402 instead of 0201; remove the four stranded VBUS traces
- [ ] Check SiZ240DT stock
- [x] Sense wires (2026-10-24): J109–J111, J115, J116 are now Ø0.8 mm round plated holes in 1.5 × 1.4 mm pads (footprint `SolderWire-28AWG_PTFE_1x01_D0.8mm_Pad1.5x1.4mm`; the old 4.2 mm pads overlapped the USB-C courtyards), so no plated slots are needed. R124 / R126 are DNP from JLC, so neither U102 nor the gauge FUSE pin can fire F102 through Q104 while the pack is wired up; fit them by hand once all seven pack voltages read right at the pads (gauge note 16). Mark them DNP in the JLC BOM. DRC still to run in KiCad
- [x] Front-cell NTCs (2026-10-24, on the `Production` branch; superseded on 2026-10-28 by the next item): J107 pads at KiCad (114.7, 77.48) and (114.7, 73.48), J102 at (85.3, 77.48) and (85.3, 73.48), turned 90° so the 4 mm pitch runs along KiCad y, locked. That is |y| 14.7 mm, 1.3 mm outboard of the note's 13.4: at 13.4, J107's pad overlapped the GND pad of C406 (port 1 VBUS cap). The leads still run up the can at |y| 12–14.5 and bend out 0.2 mm to the pads. B.Cu keep-outs `KO_B_ntc_C1` (x 83.95–88.5) and `KO_B_ntc_C4` (x 111.5–116.05), both y 72.13–96.48, from `sb_ntc_runs()`. C421 moved to B.Cu (101.6, 88.0), 90°, in the centre strip behind port 1's AC_SNS_N bank (C424 / C427). DRC still to run in KiCad. Superseded 2026-10-28 by the SMD NTCs below
- [x] Front-cell NTCs on the board (2026-10-28, `smd-ntc.md`): J102 / J107 and `KO_B_ntc_C1` / `_C4` removed; TH101 / TH104 (0402 NCP15XH103F03RC, LCSC C77131) on B.Cu at KiCad (84.5, 112.48) / (115.5, 112.48), 90°, locked (`sb_ntc_smd()`), in 1.1 × 2.2 mm notches at the outer edges of `KO_B_gap_filler_L` / `_R`. Gauge sheet note 4 updated. Route each low side to CELL_1N by its own trace, keep the inner planes under the parts; re-run the spot check if port 1's stage moves. DRC and Update PCB from Schematic still to run in KiCad

**Enclosure: the cup (adopted 2026-10-21).** The cells, carrier and board are built and tested on the bench as one power module, which slides into the cup from the bottom until the USB-C faces seat in the top wall.

- MJF PA12 cup closed on five sides, with two USB-C seal bores in the top wall.
- MJF PA12 bottom cap with one radial O-ring in its skirt groove: 58 × 54 × 2 mm NBR (uxcell, picked by Logan on 2026-10-25; 3.3 % stretch on the groove root, about 24 % squeeze; checked again on 2026-11-03), greased with Super Lube 21030 (PTFE in PAO oil, since 2026-10-31; was Krytox GPL 205). The cup's wall is 2.4 mm thick over the bottom 7.5 mm (the O-ring band), so the mouth flats don't bow off the O-ring; two radial M2 × 5 pan-head thread-forming screws go through it into blind pilots below the seal, their heads in 0.8 mm counterbores so they sit 0.5 mm below the bottom bumper's band (2026-10-31). This replaced the cap's 1.5 mm outer collar on 2026-10-31: a plate model (`docs/reviews/2026-10-31-mouth-band/`) showed the collar flexing off the cap plate, leaving ~16 % squeeze at the worst spot on a flat, against ~19 % for the thick mouth, which is also 1.3 g lighter. Five overtravel posts stop the cap on the carrier frame, 0.3 mm under it at nominal (0.6 mm until 2026-10-31, so a hard plug-in can't push the USB-C rings out of their bores), so the screws can't over-squeeze the pad. Since the 2026-11-05 drop fixes they are r 2.5 mm (was 1.5) with a fifth under the front cells, and since 2026-11-12 their top rims have a 0.3 mm × 45° chamfer (the 3D back-face drop yielded the sharp rims).
- Cup side walls 1.6 mm (1.2 mm until 2026-10-31, Logan: the side flats at an airliner's +25 kPa drop from 15.5 to 8.7 MPa), 2.0 mm on the board face, 1.85 mm top wall, 2.4 mm round the mouth. The board-face wall has 0.7 mm pockets inside over L401 / L501 (0.5 mm from 2026-10-31 until the 2026-11-11 3D drop study). The USB-C seal bores are the connector's rev A4 ring (10.35 × 4.57 mm) minus 0.15 mm a side, ring-shaped (rounded rectangle), over a 0.47 mm pocket round the connector's front housing with a 0.25 mm lead-in (2026-10-30).
- The board's four peg posts run to 0.3 mm under the board-face wall, with Ø4 PA12 spacers (TPU sleeves until 2026-11-03).
- Drop loads go into the cup (2026-11-03, `docs/reviews/2026-11-03-rail-retention/`): edge lands 0.12 mm off the board's long edges and F.Cu lips 0.5 mm over them (z 27 to the top wall), cradles 0.15 mm off the front cans in three bands, PA12 board feet on the cap 0.2 mm under the board's bottom edge (cap-end drop; since 2026-12-20 two TPU columns on the cap pad push the board's notched bottom corners up so its top edge sits on the top wall, about 26 N at nominal (straight posts squeezed end-on), and the USB-C ports no longer give under a plug push), USB-C housing pockets 0.35 mm clear in y (0.3 mm in x; since 2026-11-15 the seal bore wall runs straight from the face to the pocket, the small shell-lip relief step removed as unprintable), and 1.8 × 2.0 mm obround posts with ±0.4 mm float, so neither the rail-block tongues nor the posts carry a drop. +2.0 g.
- Drop fixes (2026-11-05, `docs/analysis/2026-11-04-drop-stress/`): the bottom rail tongues' cell-side face sits 0.3 mm behind the frame's, so the front cans' rims land on the frame in a cap-end drop; the overtravel posts grew and gained a fifth (above); the cradle tops are cut back under C421 / C556.
- Mid-board prop (2026-11-11/12, `docs/analysis/2026-11-11-drop-3d/`): a 3D explicit back-face drop bowed the board 1.2 mm into the cells at mid-length. Each side's rail is now one piece, its bottom and top blocks joined by a 1.2 mm spine (|y| 7.0–8.2, z 25–55) that rides 0.15 mm off the front can, and the cup has B.Cu edge lands 0.25 mm under the board's long edges (|y| ≥ 16.4, z 50–58). The bottom tongues' slots run 1.5 mm past their tips (top 0.3 mm), with a 0.5 mm chamfer in the tongue roots. Run 9 on the merged geometry: board strain p99 / max about 3,089 / 4,022 µε (5,050 before), no F.Cu part reaches the wall. The 2.5 mm caps C531, C524, C434 and C420 keep only about 0.02 to 0.05 mm, so check them with a witness-paint drop on the first print. These margins are for the hand-routed part positions; the run has not been repeated for the script-built board, where three of the four caps sit elsewhere.
- Fish-paper insulator rings on all four + ends, and 1 mm EVA foam preload rings under the cells so they can't float axially (EARCOOH, 86 kg/m³, no adhesive, since 2026-10-31; was silicone sponge). The model leaves 0.7 mm for a 71.1 mm cell, so 1 mm squeezes about 30 %, and there is no preload under about 70.85 mm. The board rails are clip-on parts fitted after the cells (four blocks until 2026-11-11, now one rail per side with a spine that props the board's mid-span; see the mid-board prop below).
- TPU 95A bumpers at both ends, each one FDM print (band and slab together, since 2026-10-31): a 6 mm slab over the port end and 3 mm over the cap, slabs 30 % gyroid. A TPU pad on the cap, 15 % gyroid, printed 1.2 mm proud for preload (the STL carries the 1.2 mm since 2026-11-07). Pressure vent back since 2026-10-31 (Logan: behind a bumper, no hole in the label): a 12 mm adhesive ePTFE patch (VOSAREA car-lamp vent, 100 for about $13; not IP-rated, so dunk-test it; a Gore VE80308, 7.6 mm and IP67, fits the same hole and pocket) over a 3 mm hole on the outside of the cap plate, in the free strip between the cells and the board, sitting in a pocket through the bottom bumper slab behind a 45° cross-hatch TPU grille (0.8 mm bars, 1.6 mm openings, 1 mm thick, printed flush with the base). No label hole and no PCB change. It equalises altitude pressure, so the walls only carry it if the vent clogs (then a warm 4300 m pushes out by about 50 kPa: 1.6 mm side flats about 17 MPa and under 1.7 mm of bulge, 8.7 MPa at an airliner's +25 kPa; about 120 N on the cap screws; `sealed_pressure()` in `monolith_cup.py`). The leak test is a vacuum-jar bubble test with the vent hole taped, before the vent goes on. Review and fix list: `docs/production/p0-assembly.md` and [the review](https://claude.ai/artifact/3tGQPMVpdSpkVSX3okK4EF).
- No metal and no potting: the power stage's heat goes into the front cells through thermal vias and about 3.8 g (about 1.2 cc, about 1.9 g per zone) of 3–3.6 W/m·K gap filler (4.5 g until the 2026-11-11 rail spines took part of the zone), between the B.Cu via zone and the two front cells over each stage. The board gets conformal coat.
- Gap filler (2026-10-23 thermal model): the bond line is 2.75 mm at the can tangent and about 3.8 mm at the zone edges, so use a dispensable gel or cure-in-place filler, not a pad. Material (decided 2026-10-24, P0 and gift packs): Parker Chomerics THERM-A-GAP GEL 30 (3.5 W/m·K, SG 3.1, about 3.8 g since the rail spines; one part, supplied cured, so no mixing, gun or cure time; peels off for rework; 8 kV/mm, 10¹⁴ Ω·cm, UL94 V-0; 18-month shelf life at 10–32 °C). One 10 cc Luer-Lok syringe (65-00-GEL30-0010, about €51 at Farnell, also Newark and DigiKey, about $52) covers five or six packs; two are on order. Logan kept GEL 30 on 2026-10-31 after cheaper options (TG-NSP35 putty, thermal epoxy) were checked, and kept the 10 cc syringe over a 30 cc barrel. Bergquist TGF 3600 (two part, 15 h at 25 °C) was the runner-up but comes in 50 cc cartridges with a 5-month shelf life and needs a 1:1 gun and static mixers. Laird Tflex CR350S is out: its datasheet gives only an oven cure (2 h at 70 °C plus 0.5 h at 100 °C), which the fitted cells can't take. In the model, 1.5 / 3 / 6 W/m·K put the hottest part at 60.0 / 58.5 / 55.7 °C at 100 W with a 5.2 / 6.2 / 5.8 min burst, so more conductivity than this doesn't help. Comparison: `research_notes/Pack thermal BAK 65E/gap-filler-options.md`. Without it the board ramp ends the 100 W burst after 2 min. Higher-k grades, wider zones, beads between cells and a parts-to-wall pad cost 4–11 g for a few kelvin and are not worth it; filler between the cans and the cup wall does nothing.
- Outside size 60.9 × 52.7 × 95.5 mm, about 402.2 g modelled (2026-11-12: cells 300 g, board with parts ~20 g, cup 35.3 g with 1.6 mm side walls, the 2026-11-03 lands and cradles and the 2026-11-11 B.Cu lands, cap 8.4 g with the board feet and chamfered posts, bumpers 15.2 g, carrier and rails 10.5 g, filler 3.8 g, label 2.9 g, pad 2.2 g; 401.8 g on 2026-11-03, 399.6 g on 2026-10-31). The board in the model is the script-built P0 board from KiCad (`hardware/mechanical/board/monolith_board.npz`, exported from `master`'s board on 2026-11-13; the hand-routed board's data is kept beside it as `monolith_board_handrouted.npz` for the drop studies). All 129 checks pass with it; the closest part to the cup is C444, 0.60 mm away against a 0.3 mm limit. The design came from a five-concept study (`reports/Ground-up mechanical design.md`) and replaced the side tray with its aluminium cover.

## Contradictions between sources

Twenty conflicts turned up. The first eight changed what gets built or coded; Logan settled them all on 10-23. The rest were stale text; the docs were cleaned up on 2026-10-24 and the superseded ones moved to `docs/archive/`. Rows 21 onward came out of the 2026-11-13 repo sync and were settled by Logan's dated decisions. "Project notes" means `/mnt/project-files/knowledge/claude/monolith-next-actions.md` (10-16); "repo checklist" means `docs/project/monolith-next-actions.md` as it stood on `master` at a490f98 (now retired).

| # | Topic | Older source says | Newer source says | Spec uses |
| --- | --- | --- | --- | --- |
| 1 | Dev board built? | Chat 10-20 and memory: dev board in hand, LEDs lit, probe measured 3.3 V back-feed | README and P0 docs: dev board skipped 10-18, never ordered | **Skipped (decided 10-23)** |
| 2 | Port sharing | Project notes, GATT `usb2_min_w`: USB1 priority, USB2 guaranteed 20 W (10–30 W setting) | Thermal policy: the port with the higher contract gives way first | **User setting, both modes (10-23)** |
| 3 | Charge rate and fast mode | Project notes, GATT `fast_charge`: 0.5C default, opt-in 1C at 20–80 %. Bring-up checklist: single port 5.5 A by default | Thermal policy: temperature ramp to 4.55 A, no fast mode mentioned | Ramp; fast toggle **kept, clamped to the cell table (10-23)** |
| 4 | Charge ceiling resistor | Thermal policy: R\_ICHG 11.5 kΩ | README, P0 README, FEB notes: 11.8 kΩ | 11.8 kΩ kept, EN\_ICHG\_PIN = 0 (2026-11-07; 0 Ω was decided on 10-23); **see Decided: resistor** |
| 5 | Output and throttle | Project notes, GATT: 100 W thermally limited; when hot every port drops to 20 W; full power while 3 of 4 board sensors work | Thermal policy: 100 W burst, linear ramp to \~40 W sustained on the hottest cell | Ramp |
| 6 | Board temperature sensors | Project notes, GATT Temperatures 5–9: TMP1075 T1–T3 (+T4/T5 DNP) | Dev board rev A8 (10-17): TMP1075s removed; gauge and charger TS only; USB-C receptacles unmonitored | Rev A8 |
| 7 | LED and button | GATT: `led_mode`, `IDENTIFY`, ship mode woken "by a charger or the button" | P0: LED, reset and wake buttons all removed | P0 |
| 8 | IP rating | Memory: IP65 (FR4 era). Mechanical brief: IP67 if possible | Cup docs state no target | **IP67 (decided 10-23)** |
| 9 | Cells | Project notes, GATT `design_mah` 5600, EEPROM notes: EVE 58E, 82 Wh. Memory 10-14: switch to Amprius SA112 | Repo 10-21: FEB 21700G, 93.6 Wh. Logan 10-23: BAK 65E. Logan 12-24: Linkdata 70P | Linkdata INR21700S-70P (adopted 12-24) |
| 10 | Enclosure | Memory, project notes: FR4 walls with printed end caps, top-cap board, aluminium heatsink plate | 10-18 side tray + aluminium cover; 10-21 the cup | Cup |
| 11 | Potting | GATT §8, EEPROM notes, repo checklist: potted pack | Mechanical design 10-18: no potting | No potting |
| 12 | Port protection | Project notes: TPD4S201 with liquid detection | P0 10-18: TPD6S300, liquid detection removed | TPD6S300 |
| 13 | Charger FETs and inductor | Project notes, dev board: 4 × PGQ04N070, XAL7030-222 | P0: 2 × SiZ240DT, XGL7030-332 at 500 kHz (loss cut 3, in the schematic 2026-10-28) | P0 parts |
| 14 | Idle current | Project notes: \~230 µA. P0 low-profile section: "\~150 µA budget" | P0 README: TPD6S300s add \~175 µA | \~400 µA |
| 15 | Pack wiring on P0 | `p0-bringup-and-training.md`: 16 AWG wire pads J108/J112 | `p0-assembly.md`: nickel tails through plated slots | All wires (10-24): PACK± 18 AWG in Ø1.5 plated holes; cell taps and Kelvin 28 AWG in Ø0.8 plated holes |
| 16 | Production board size | Project notes, repo checklist: \~44 × 44 mm double-sided board at the top cap, 0.8 mm, 4 layers | P0: 43.2 × 74.35 mm side board, 1.6 mm, 6 layers | P0 |
| 17 | Checklist docs | Repo checklist: 10-11 base with STM32WB pin map, ProtoFlow, 10-18 header | Project notes: 10-16 rewrite for the CC2340. Both predate the FEB cells and the cup | This spec |
| 18 | MCU in older notes | EEPROM programming notes: STM32WB, separate IRQ pins | CC2340, one IRQ\_N line | CC2340 (method unchanged) |
| 19 | Mass | Early plan: \~345 g | FEB notes: \~384 g; README: \~400 g with the board | About 402.2 g modelled with the board's parts (11-12; 399.6 g on 10-31) |
| 20 | Learning-cycle load | P0 README: "\~C/5 ≈ 1.2 A" (58E math) | C/5 of 6.5 Ah = 1.3 A | 1.3 A |
| 21 | Cap O-ring material | This spec, `p0-assembly.md` materials, `monolith_cup.py` parts table: 2.0 mm silicone, 60A | Logan's pick 2026-10-25, tracker H07, the 2026-11-03 size check: uxcell 58 × 54 × 2 mm NBR | NBR 58 × 54 × 2 (the groove is the same for either) |
| 22 | Gap filler per pack | This spec, tracker C07: about 4.5 g (2.3 g per zone) | Mechanical model since the 2026-11-11 rail spines: 3.8 g (about 1.9 g per zone) | 3.8 g modelled; dispense by weight |
| 23 | R413 / R513 | P0 checklist here: "0 Ω still to change in the schematic" | Schematic, JLC BOM, Logan 2026-11-07: 11.8 kΩ with EN\_ICHG\_PIN = 0 | 11.8 kΩ |
| 24 | "The board" | Order files, reviews, analysis: the hand-routed board | `master`'s `Monolith.kicad_pcb` since 2026-11-10: the script-built layout | Settled 2026-11-13: the script-built board is the design. Renders, plots and mechanical board data were regenerated from it; the hand-routed order files, reviews and board-specific study numbers are history |

## To do: areas not yet specified or built

Firmware is a bring-up skeleton, the GATT spec predates the 10-21 policy, the app exists only on the unmerged `app` branch, no enclosure part has been printed, and the script-built board on `master` has not been reviewed by a person (its order files exist since 2026-11-14).

### Firmware (CC2340, LPF3 SDK)

Today: a NoRTOS skeleton (banner, reset reason, heartbeat, IRQ\_N logging) with LaunchPad and dev-board targets, about 10 KB. It runs on the LP-EM-CC2340R53 LaunchPad: Day 1 and tests T1, T3, T5 and T6 passed on 2026-10-20 (`docs/devboard/launchpad-cc2340-plan.md`); not yet on P0.

- [ ] P0 board file (`boards/p0.syscfg`): pin map, safe initial states, CCFG
- [ ] Move to FreeRTOS with the BLE5 stack; supervision loop on an RTC wake, watchdog that can't be stopped
- [ ] Gauge driver: SBS reads, `DAStatus2`, Lifetime Data via `ManufacturerBlockAccess()`
- [ ] TPS25751 driver: 4CC commands, `I2Cr`/`I2Cw` passthrough to the BQ25756, `GPsh`/`GPsl`, IRQ\_N decode and event masks
- [ ] TPS25751 patch bundle from TI's Application Customization Tool (4S, bidirectional, 5–20 V / 5 A, BQ25756 ICHG\_REG default 3.25 A with EN\_ICHG\_PIN = 0, VFB\_REG 0x0F / 0x0E, EN\_JEITA = 0, GPIO6 = DRV9\_OFF: output, initial value high, so the 9 V gate drive starts off; full list in `docs/production/p0-bringup-and-training.md` section 3a); EEPROM self-programming and repair on every boot. **Needed before bring-up stage 3**, with a host-side I2C loader on J302 (no TPS25751 code exists yet)
- [ ] BQ25756 watchdog: feed it (WD\_RST) or set WATCHDOG = 00; EN\_CHG\_BIT\_RESET\_BEHAVIOR (REG0x17 bit 3) = 0; rewrite ICHG\_REG after any WD\_FLAG. Below the 0.4 A ICHG\_REG floor use EN\_CHG / CHG\_INH
- [ ] Unexplained-current check: if the gauge's Current() stays above about 50 mA with no contract for about 10 s, open DSG, log it and alert in the app (a cracked PACK\_P MLCC is a resistive short no protection trips)
- [ ] Keep automatic ship mode off until wake-on-USB and ship-mode hold pass on P0
- [ ] Charge loop per the 10-21 policy; read back ICHG\_REG, EN\_ICHG\_PIN and EN\_CHG every second and before releasing CHG\_INH, rewriting the value or inhibiting charge on a mismatch; dual-port split; solar MPPT and dropout ride-through; pass-through; max SOC hold and recharge point; balancing charge; loop detection
- [ ] Discharge `P_allow` with Source Capability re-advertising, hysteresis, and both port-sharing modes (USB1 priority, Balanced)
- [ ] Gate-drive LDO sequencing: enable converter, then `GPsl` (only with PACK\_P ≥ 10 V and a contract ≥ 45 W); `GPsh` before disable or on charge-done/fault
- [ ] Ship mode entry and exit rules; settings in flash with CRC and safe defaults
- [ ] MCUboot: signed images, swap-with-revert, self-confirm checks, key generation and backup
- [ ] Measure idle current against the \~400 µA estimate and tune advertising

### BLE protocol (GATT)

The spec is v1.1 from 10-16 (`docs/app/ble-gatt-spec.md` on `app`). It needs a revision for the Linkdata 70P cells, P0 hardware and the 10-21 policy.

- [ ] `design_mah` 7000; product name and hardware revision strings for P0 (`hw_rev` 2)
- [ ] Settings: keep, as a future field clamped to the cell table, `fast_charge`; add a port-sharing mode (USB1 priority / Balanced) beside `usb2_min_w` (the guaranteed USB2 minimum); reserve `led_mode`; consider a `longevity_4v10` flag
- [ ] Charge stages and limit reasons for a ramp model (e.g. `DERATED` with the active limit), replacing `FAST` and the 20 W `THROTTLE`
- [ ] Temperatures record: remove TMP1075 indices, add the two charger TS readings and the gauge FET temperature
- [ ] Gauge Health: replace the three throttle constants with the derate start/end temperatures and sustain power
- [ ] Commands: `IDENTIFY` has no LED on P0; ship-mode wake is charger only
- [ ] Decide Just Works vs a printed passkey, and whether OTA images are encrypted

### iPhone app

Today on `app` (10-16): SwiftUI + CoreBluetooth app with dashboard, charging, temperatures, pack life, settings and developer views, the `MonolithKit` codec package with round-trip tests, a built-in demo pack and the FakePack macOS simulator. Not merged to `master`.

- [ ] Update MonolithKit and the views to the revised GATT spec
- [ ] OTA flow: TI OAD client, MCUboot header and signature check, revert detection
- [ ] First connection to real hardware (LaunchPad, then P0)
- [ ] Decide on the $99/year Apple Developer Program vs 7-day free installs

### Enclosure

- [ ] First real print of the cup, cap, carrier, rails and spacers (JLC3DP MJF, one powder batch) and check the board and cells fit: it is the fit test (no coupons, Logan 2026-11-07), covering O-ring squeeze and screw hold, the rails, and the USB-C bores (`USB_SQ` 0.15 mm is the main untested value)
- [ ] Drop series on the first prints, with witness paint on the board-face wall over the 2.5 mm caps (C420, C434, C524 and C531 at their script-built positions; paint the whole wall if in doubt): board face, top, bottom, a corner (watch the front cans squeezing toward each other on the cradles in the board-face drop)
- [ ] First cup: 43.40 / 43.80 mm FR4 go / no-go strips between the edge lands and a Ø22.15 mm rod through the cradles
- [ ] O-ring dunk on the first cup and cap, and vacuum-jar leak test (soap film on the joints, −20 kPa; the first empty cup and cap to −50 kPa, side flats measured before and after)
- [ ] IP67: a 1 m / 30 min dunk of the sealed pack
- [ ] Gap-filler dispense pattern (GEL 30, about 1.9 g per zone since the rail spines, dispensed by weight; the board's silk still says 2.3 g)
- [ ] Outside label: the wrap label art is done (`hardware/label/`, StickerApp matte 7.91 × 2.87 in since the 1.6 mm walls); order it, measure its thickness against the model's 0.17 mm relief, and check it carries 98 Wh, 14.0 V (the art still says 91 Wh), USB1 / USB2 and the ratings
- [ ] Rerun the STEP export on Logan's PC for the 2026-11-03 to 2026-11-12 geometry
- [ ] Review the script-built board on `master` in KiCad before any order and fix the silkscreen items in `hardware/Production/jlc/ORDER-NOTES.md`; the gerbers, BOM and CPL were made together on 2026-11-14 (rerun `make_package.sh` after any board change)
- [ ] Rerun the 3D drop model and the thermal runs with the script-built board's part positions and copper (C434 and C524 moved about 13 mm and C420 about 5 mm; C531 moved 0.4 mm and turned 90°; the 0.02 to 0.06 mm part-to-wall margins of the drop studies are for the hand-routed positions)

### Mass reduction (400 g accepted; keep working on it)

The four cells are 300 g of the \~402 g modelled pack (2026-11-12, board parts included), so the housing and board have about 100 g between them to work on.

Trim study 2026-10-31 (Logan approved): top bumper slab 8 → 6 mm, top band 9 → 7 mm, bottom slab 4 → 3 mm, bumper slabs 30 → 20 % gyroid, cap pad 15 → 10 % gyroid: −8.0 g modelled and 3 mm shorter; the label grew 2 mm to keep its tuck under the shorter band. Then (Logan, 2026-10-31) the cap collar was replaced by a 2.4 mm thick cup mouth: −1.3 g, 1.2 mm narrower, a stiffer seal. The 1 m drop analysis then put the bumper slabs back to 30 % (the 6 mm port-end slab bottomed out at 20 %: 2685 g, now 569 g), counterbored the M2 heads 0.8 mm into the mouth so they sit 0.5 mm below the bumper band (M2 × 5 screws now), and pocketed the board-face wall 0.5 mm over L401 / L501 (the board bows 0.68 mm toward it in a board-face drop; 0.7 mm since 2026-11-11): +2.9 g. Later additions for drop loads: +2.2 g for the 2026-11-03 lands, cradles and board feet, and +0.4 g net for the 2026-11-11 spines and B.Cu lands and the 2026-11-12 post chamfer. Not taken: carrier webs trimmed to the filler zone (−1.1 g, needs a thermal run), label without laminate (−1.3 g). Rejected: a thinner board-face wall (it would flex onto L401 at airliner pressure), a thinner cap plate or collar (they hold the seal under internal pressure). The model's cells are 75 g each (datasheet max), so weighing real cells may take more off the figure.

- [ ] Confirm the bumpers (6 / 3 mm slabs, 30 % gyroid) and pad (15 %, back from 10 % on 10-31 so a plug-in can't push the USB-C rings out of their bores) in the 1 m drop series
- [ ] Weigh printed bumpers: FDM skins make them heavier than the infill-only model
- [ ] Check cup and cap wall thickness against the IP67 dunk and drop results
- [ ] Weigh the P0 board populated and replace the modelled figure
- [ ] Revisit cells when a higher Wh/kg 21700 is buyable from a real distributor (the cells are the biggest lever)

### Testing and certification

- [ ] Bring-up per `docs/production/p0-bringup-and-training.md`: rails, flash, PD EEPROM load, gauge training
- [ ] Thermal: 100 W full-to-empty logging every sensor, at 10, 25 and 35 °C ambient; tune the derate start and sustain power (start at 44 → 48 °C with the board NTCs; try 46 → 50 °C). Add thermocouples on C4's board-facing stripe (z ≈ 40 mm), beside each front NTC, C3, the USB1 FETs, the inductor and the outer face over the board, and compare with the 10-24 model
- [ ] Measure the 70P DC resistance (10 s pulse at 50 % and 10 % charge) and update the thermal model's 14 mΩ
- [ ] Front NTC offset: compare TS1 / TS4 (TH101 / TH104 on the board) with the stripe thermocouples through a 100 W run, a charge and a 100 W run straight into a charge (model: 0.6–3.8 K high, never low)
- [ ] Cut a dummy module after dispensing to check the filler wets both the board and the cans across the zone
- [ ] Charging: 100, 65 and 30 W chargers, dual-port, solar in sun and shade; measure the 70P resistance curve
- [ ] Switching: SW1/SW2 ringing with 0 Ω gate links, inductor and SiZ240DT temperatures
- [ ] Drop: 1 m onto rock on the bumpers, then a leak test
- [ ] PD interoperability with a set of phones, laptops and chargers (a PD analyzer if one is available)
- [ ] No formal certification (personal use and gifts). Write down a per-pack safety test set (cell match, protection trips including a controlled short circuit with the 70P cells on a welded pack, 100 W thermal run, dunk test) and run it before gifting; hand-deliver gifts rather than ship them

## Decisions

Logan answered the open questions on 2026-10-23. He approved all four loss cuts the same day. The charge-ceiling resistor was settled the same day as 0 Ω and changed back to 11.8 kΩ on 2026-11-07 (next section). Later decisions are added below with their dates.

| Question | Decision | What it changes |
| --- | --- | --- |
| Dev board | Skipped for good; P0 is the Mk 1 build | `hardware/DevBoard/` stays in the repo as the reviewed reference only |
| Port sharing | A user setting in the app | Two modes: **USB1 priority** (USB2 keeps a guaranteed minimum, 10–30 W, default 20 W) and **Balanced** (the port with the larger contract gives way first). Default: USB1 priority, to match the port labels. Needs a GATT setting and firmware support for both |
| Fast-charge toggle | Kept in the app and GATT for future packs | Firmware always clamps to the cell's datasheet table. With the 70P (7 A standard, 14 A max) the toggle has headroom, but no temperature table is published, so it stays at the 4.55 A ramp |
| Max SOC default | 95 %, settable 60–100 % | No change |
| Waterproofing | **IP67**: dust-tight, 1 m immersion for 30 min | The O-ring and both USB-C seals must pass a 1 m / 30 min dunk. The ePTFE vent patch on the cap (since 2026-10-31) keeps altitude pressure off the seals and must pass the same dunk: the lamp patch has no published rating (a Gore VE80308, IP67, is the fallback) |
| Scope | Personal use and gifts to friends | No formal UL, IEC or FCC certification. Hand-deliver gifts: shipping a lithium pack by carrier needs UN38.3. Run a documented safety test set on each pack before gifting it |
| Mass | About 400 g is fine; keep reducing | Mass reduction added to the to-do list |
| Cell data | 2026-12-24: published information only for the Linkdata 70P (no supplier contact); keep the inherited charge ramp. (BAK's datasheet was found on 10-23) | No design change |
| Cells | **2026-12-24: Linkdata INR21700S-70P replaces the BAK N21700CX-65E** (which replaced the FEB 21700G on 10-23) | 98 Wh typical, 96 Wh rated. No board change. New ChemID run and learning cycle, and new gauge capacity values. The 4.55 A ceiling and the charge ramp stay |
| Source of truth | This spec goes in the repo as `docs/spec.md` and replaces both next-actions files | Repo PR opened |
| Spot welder (10-23) | AWithZ P20B; the kWeld plus kCap is dropped | Mains powered, rated 0.3 mm nickel; handheld pens weld through the carrier windows (`docs/production/spot-welding.md`) |
| PACK tails (10-24) | Wire tails (option C), 18 AWG power wires | Two Ø1.5 plated holes on the board, carrier frame notches (one per side since the 10-24 review merged each pair), wires soldered to the nickel pads on the bench. Options compared in `docs/archive/pack-tail-options.html` |
| Pack wire (10-31) | TE 100G0111-1.00-0 (18 AWG) for PACK±, TE 55A0111-28-9 (28 AWG) for the five sense / Kelvin leads, replacing M22759/11-18 and M16878/6 | No hole, notch or keep-out change: 1.80 / 0.74 mm OD at most against the 1.8 / 0.75 mm the model is sized for, conductors as before. Comparison: `research_notes/pack-wire-te-2026-10-31.md` |
| Vent (10-28) | Removed from the cup and the board | No ePTFE patch or hole in the board-face wall, no `KO_F_cup_vent` on F.Cu, no label hole (the sun stays, solid). The cup is sealed for good: the seals and walls carry the altitude pressure (about +50 kPa at a warm 4300 m), and the leak test is a vacuum-jar bubble test |
| Vent (10-31) | Back, on the cap under the bottom bumper | A 12 mm adhesive ePTFE patch (VOSAREA car-lamp vent, 100 for about $13; not IP-rated, so dunk-test it; a Gore VE80308, 7.6 mm and IP67, fits the same hole and pocket) over a 3 mm hole on the outside of the cap plate, in the free strip between the cells and the board, sitting in a pocket through the bottom bumper slab behind a 45° cross-hatch TPU grille (0.8 mm bars, 1.6 mm openings, 1 mm thick, printed flush with the base). No label hole and no PCB change. Fitted after the leak test |
| SMD front NTCs (10-28) | TH101 / TH104, 0402 NCP15XH103F03RC on B.Cu under the gel, replace the wired NTCs on the front cans | J102 / J107 and their keep-outs removed. Discharge ramp moved 2 K up, to 44 → 48 °C; charge ramp unchanged (Ports, charging and power policy) |
| Cup material (10-27) | Stay with MJF PA12 | JLC's tough resin rejected: its 50–55 °C HDT is too close to the 48 °C cans |
| Graphite wrap (10-30) | Not used | Revived after the cell heat-balance study (70 µm wrap: burst 5.0 → 8.2 min, hottest can −4.9 K), then dropped by Logan the same evening |
| Cup mouth (10-31) | The cap's 1.5 mm outer collar is replaced by a 2.4 mm thick cup mouth over the O-ring band | Stiffer seal (about 19 % worst-spot squeeze against 16 %), 1.3 g lighter, screw heads on the cup (`docs/reviews/2026-10-31-mouth-band/`) |
| Mass trim and drop fixes (10-31) | Bumper slabs 6 / 3 mm, top band 7 mm; slabs back to 30 % gyroid after the 1 m drop analysis; M2 × 5 screws in 0.8 mm counterbores; wall pockets over L401 / L501 | Bumpers are one TPU print each, port numbers debossed |
| Side walls (10-31) | 1.6 mm (was 1.2) | Side flats at +25 kPa from 15.5 to 8.7 MPa, +4.8 g |
| USB-C retention (10-31) | Cap pad back to 15 % gyroid (from 10 %), overtravel gap 0.3 mm (from 0.6) | The seal rings keep 0.23 mm in the full bore after a hard plug-in push. The vent's breather groove was removed (JLC thin-wall flag) |
| Preload foam (10-31) | 1 mm EARCOOH EVA replaces the silicone sheets; the 1.6 mm sheet is dropped | Check the cells are still snug after the first heat cycles (EVA compression set) |
| O-ring grease (10-31) | Super Lube 21030 replaces Krytox GPL 205 | Fine on the NBR O-ring, PA12, TPU and the silicone USB-C rings; not for EPDM |
| Gap filler supply (10-31) | Stay with GEL 30 in 10 cc syringes (two) | TG-NSP35 putty and thermal epoxy rejected; the 30 cc barrel idea reverted |
| USB bulk caps (10-31) | C421 / C456 / C521 / C556 are KEMET T593V686M035APE070 (68 µF 35 V polymer tantalum, 2.0 mm) | Same 7343 land; Mouser / DigiKey only, hand-fitted on B.Cu |
| VBUS TVS (10-31) | D401 / D501 are the Wuxi Maxinmicro TVS2200DRVR (LCSC C55616459) | TI's part was short at JLC; check pin 1 in JLC's placement preview |
| PD controller (11-01) | Stay with the TPS25751D | The A version is pin-identical but new silicon with its own bundle and a 26-week lead time. Superseded on 2026-12-05 |
| PD controller (12-05) | TPS25751ADREFR on both ports, hand-fitted | The D went out of stock (LCSC out, Mouser 0 until 2027-01-15) and JLC cancelled the pre-order. TI's tool 2.0.0+ supports the A with the BQ25756 (SLUUDH4). Never mix A and D on one board |
| Drop loads (11-03) | "The cup carries the loads": edge lands, F.Cu lips, front-can cradles, 1.8 × 2.0 mm obround posts, PA12 post spacers, board feet on the cap | +2.2 g. One-piece rails and posts moulded into the carrier were ruled out on 2026-11-03 (they block the front cells' load path) |
| Drop fixes (11-05) | Bottom tongue setback 0.3 mm, overtravel posts r 2.5 mm plus a fifth, cradle tops cut under C421 / C556 | From the 1 m contact drop study (`docs/analysis/2026-11-04-drop-stress/`) |
| Pre-order review (11-07) | R413 / R513 stay 11.8 kΩ with EN\_ICHG\_PIN = 0; keep the BQ294700 with gauge COV 4.25 V; UART\_TX (DIO18) to J301 pin 6; silk labels at the wire holes; Logan hand-solders the 12 B.Cu parts | Board edits made on the hand-routed board on 2026-11-08 (PR #65) |
| Fit coupons (11-07) | Dropped | The real parts cost about the same; the first cup, cap and core are the fit test |
| Board on `master` (11-10) | Keep the ground-up re-layout as `master`'s board (PR #66); the approved hand-routed board stays at `8dd9eb6` | Superseded by the next row |
| Which board is the design (11-13) | The script-built board on `master` is the design; the hand-routed board's order files and reviews are history | Renders, plots, mechanical board data, viewer and STEP regenerated 2026-11-13; order files still to make after a review in KiCad (Boards and enclosure) |
| Mid-board prop (11-11) | Rail spines, B.Cu edge lands, bottom tongue tip clearance 1.5 mm, inductor wall pockets 0.7 mm | From the 3D back-face drop (`docs/analysis/2026-11-11-drop-3d/`) |
| Pre-order review (11-29) | No must-fix. Nine of eleven optional tweaks made (Logan: "skip 9 and 11"): R127 10 Ω CELL\_1N to CELL\_N, R124 / R126 fitted and Q104 DNP instead, TPD6S300 D1 / D2 to GND and VBIAS caps at the pin, U504 VIN / GND, DRAIN-pad pours, five GND pin links, BLE feed on F.Cu, four silk labels | Wire-pad clearances (9) and a Q101 gate Zener (11) left as they are. Record in `hardware/Production/groundup/preorder/README.md`; order package remade |
| Overtravel post chamfer (11-12) | 0.3 mm × 45° on the cap post tops | Run 9 yielded the sharp rims; the posts grow to r 2.8 below the chamfer so the flat top keeps r 2.5. Not re-run in 3D. 402.2 g |

## Decided: the charge-ceiling resistor (R413 / R513)

**Decision (2026-11-07, Logan): keep 11.8 kΩ, as in the schematic and the JLC BOM, with EN\_ICHG\_PIN = 0 written by the configuration.** The 2026-11-07 pre-order review found that the BQ25756 watchdog (40 s at power-on) resets ICHG\_REG to 20 A and EN\_ICHG\_PIN to 1. Bring-up section 3 holds the MCU in reset on purpose, so a charger with no host is a normal state, not a double fault. With 0 Ω only the ~5.6 A input limit remains then; with 11.8 kΩ the pin caps it at 4.07–4.45 A. Software control is unchanged: with EN\_ICHG\_PIN = 0 the charger ignores the pin, so a future cell is still a software change; only the no-host fallback stays at the pin value. The 10-23 text below is kept as history.

Original recommendation: keep **11.8 kΩ**. It is the only value of the two that stays under the cell's 4.55 A limit at every tolerance corner, and it costs well under a minute of charge time. Decision (2026-10-23): fit 0 Ω (ICHG pin to PGND) with EN\_ICHG\_PIN = 0, so a future cell needs only a software change. A charger overcurrent then needs two faults at once (a charger register reset while the MCU holds CHG\_INH low, and firmware failing to catch it), and the input-current limit caps it at about 6.5–8 A into the cells. Conditions: firmware reads back ICHG\_REG every second and before releasing CHG\_INH; the TPS25751 configuration loads ICHG\_REG = 3.25 A; gauge OCC ≈ 5 A is the hardware backstop. The comparison below is kept for reference.

**What the resistor does.** Each BQ25756 has an ICHG pin. The resistor on it sets a hardware charge-current ceiling for that charger: I = K\_ICHG / R, with K\_ICHG = 48–52 A·kΩ for the 5 mΩ RBAT (BQ25756 datasheet §5.5). Firmware normally writes a lower limit over I2C. The resistor is the backstop that still holds if the TPS25751 configuration never loads, the MCU is blank, or firmware writes a wrong value. Software cannot raise the current above the pin: with EN\_ICHG\_PIN = 1 the charger uses the lower of the pin limit and the ICHG register, and the only way past the pin is to clear EN\_ICHG\_PIN, which removes the backstop. So the conservative-default scheme works the other way round: the resistor sits at the cell maximum, the TPS25751 configuration loads a conservative register default (3.25 A, the 5–15 °C cell limit), and the MCU raises the register toward the pin limit once it is running and reading cell temperatures. The dev board used the same scheme (EN\_ICHG\_PIN = 1, EN\_CHG\_BIT\_RESET\_BEHAVIOR = 0, so a watchdog expiry stops charging instead of falling back to the pin).

|  | 11.5 kΩ (policy doc, 10-21 plan) | 11.8 kΩ (applied in the P0 schematic) |
| --- | --- | --- |
| Ceiling, nominal resistor | 4.17–4.52 A | 4.07–4.45 A |
| Worst case with a 1 % resistor at its low end | **4.57 A, above the cell's 4.55 A** | 4.49 A, under |
| Worst-case unit's charging at the top of the ramp | 4.17 A | 4.07 A |
| Effect on charge time | The constant-current stretch is about 2 % faster | Baseline |
| Part | Needs an 11.5 kΩ 0402 1 % part picked and stock-checked | UNI-ROYAL 0402WGF1182TCE (C93752), already in the schematic; 12 kΩ (C25752) is the fallback |

The ceiling is per charger. With both ports charging, two chargers could together push past 4.55 A in hardware, and only firmware and the gauge stop that. So whichever value you pick, set the gauge's charge overcurrent (OCC) just above 4.55 A, around 5 A, as the pack-level backstop.

## Decided: the four loss cuts for P0

Decision (2026-10-23): take all four, with the 9 V gate drive fitted but switchable (default off) so P0 can A/B test it. Together they cut about 1.6 W of the \~12 W the pack made at 100 W with the FEB cells (about 13 %), which buys longer 100 W bursts before the derate starts. With the 65E cells and all four cuts the 10-23 thermal model puts the total at about 6.1 W. Only the inductor change helps much at trail loads.

The numbers come from the 2026-10-21 loss study (`research_notes/Loss reduction/`), which modelled the EVE cells. The 6500 mAh packs carry nearly the same currents, so the savings carry over. All are estimates, not measurements.

| Change | 30 W | 100 W | 100 W near empty | 88 W charging | Cost per board | Board impact |
| --- | --- | --- | --- | --- | --- | --- |
| 1. Protection FETs → XRS120N04D | 0.03 W | 0.45 W | 0.77 W | 0.18 W | +$0.14 | Part fields only |
| 2. 9 V gate drive per port | 0 | 0.38–0.43 W | 0.72 W | 0.22 W | +$2–4 | \~25 mm² per port, new parts |
| 3. XGL7030-332 inductor + 500 kHz | 0.16 W | 0.49 W | 0.76 W | 0.26 W | +$3.2 | Same footprint; one resistor change |
| 4. Thicker nickel strips, wire PACK tails | 0.02 W | 0.23 W | 0.41 W | 0.12 W | \~$5 | Two Ø1.5 plated holes replace the power slots; carrier frame notches |
| **Total** | **\~0.2 W** | **\~1.6 W** | **\~2.65 W** | **\~0.8 W** |  |  |

### 1. Protection FETs: AGM404AP1 → XNRUSEMI XRS120N04D (BSC007N04LS6 since 10-23)

- **What:** Q101/Q102 are the gauge's back-to-back main switches; every amp in or out passes through both. The XRS120N04D (LCSC C50314144) has 2.8 mΩ max at the gauge's \~10 V gate drive, against 6.0 mΩ for today's part. Same package and pinout, so only the part fields change.
- **Extra benefits:** about a third of the heat per FET during a short-circuit delay (about 104 W against 300 W), a softer inrush into the bus capacitors because it turns on more slowly, and 5,010 in stock at JLC against 477.
- **Risks:** an obscure vendor with a sloppy datasheet; turn-off at a short is about 3× slower (about 13 µs), still inside its rating; the gauge's short-circuit delay must stay at ≤ \~120 µs. Fallback on the same footprint: Infineon BSZ018N04LS6 ($1.10, fully characterised, only \~200 in stock).
- **Check on P0:** measure the FET pair's resistance with a Kelvin probe at 5 A and 10 A, scope the gate and a controlled short-circuit trip.
- **Verdict:** yes. Cheapest and lowest-risk of the four. Superseded on 10-23: the 65E's short-circuit current first made the BSZ018N04LS6 the pick, but only 93 were in stock, so the final pick is the BSC007N04LS6 in a 5 × 6 package (see Battery management and protection). It costs about $2.2 more per board than the XRS and saves about 0.2 W more at 100 W.

### 2. 9 V gate drive (DRV\_SUP) per port

- **What:** the BQ25756 drives its FET gates from its internal \~5 V REGN rail, and the SiZ240DTs have noticeably higher resistance at 5 V than at 9–10 V. A TPS7A4101 LDO per port, fed from the pack bus, supplies 9 V instead. A Schottky from REGN keeps the old \~5 V drive whenever the LDO is off, so dead-battery wake-up still works. C411/C511 move to 25 V 0805 parts.
- **The rule that shapes it:** TI requires DRV\_SUP to be off whenever the converter is off, and REGN alone isn't proof of that because the ADC can wake REGN. So the LDO enable is an AND of REGN and a control signal, and firmware only turns it on for contracts of 45 W or more.
- **Which control signal:** the study used each TPS25751's GPIO6 (commands `GPsl`/`GPsh`) because the CC2340 had no spare pins. P0 has since freed DIO12, DIO18 and DIO20, so two MCU pins could drive it directly, which is simpler to sequence. The schematic (2026-10-28) uses GPIO6, as adopted: it stays on the USB sheet, with no new traces across the board.
- **Schematic (2026-10-28, `hardware/Production/usb_port.kicad_sch`, port 1 refs):** U406 TPS7A4101DGNR (LCSC C111739) from PACK\_P with C457 1 µF 50 V in and C458 22 µF 25 V out; R452 40.2k / R453 5.6k set about 9.6 V, and D411 (LRB520S-40) ORs it onto DRV\_SUP at about 9.3 V. D410 (LRB520S-40) replaces R420 from REGN, so DRV\_SUP is REGN − VF whenever U406 is off. EN comes from REGN through R454 (100k) and Q409 (AO3400A) holds it low unless GPIO6 (net DRV9\_OFF, R455 100k pull-up to LDO\_3V3) is low: GPIO6 Hi-Z or high means 9 V off, `GPsl` on, `GPsh` off. The output diode is there because the TPS7A41 allows OUT and EN only 0.3 V above IN; firmware enables it only with PACK\_P ≥ 10 V. C411/C511 are 4.7 µF 25 V 0805.
- **Risks:** faster switching edges mean more ringing (the 0 Ω gate links can become 2.2–4.7 Ω without a respin); a short window after the charger stops on its own where 9 V stays on until firmware reacts (worth asking TI); more parts on a crowded board; firmware sequencing to get right.
- **Check on P0:** a free A/B test: toggle the enable at 100 W and read the efficiency change directly.
- **Verdict:** fit it, default off. If firmware isn't ready, the board behaves exactly as today.

### 3. Inductor: Coilcraft XGL7030-332MEC, switching at 500 kHz

- **What:** today's Coilank APS0730M2R2F (2.2 µH, $0.56) sags to about 1.6–1.7 µH under load, which is below the BQ25756's 2.2 µH minimum. The 3.3 µH XGL7030-332 stays at or above 2.2 µH up to 13 A and has lower losses. R412/R512 change from 40.2 kΩ to 49.9 kΩ to move switching from 598 kHz (the chip's maximum) to about 500 kHz.
- **Fit:** today's pads fully cover the Coilcraft terminals, same 3.1 mm height, about +0.3 g each. Coilcraft isn't stocked at JLC, so it is consigned like the SiZ240DT, at about $1.6 more per part in small quantities.
- **Risks:** at the 117 W worst case it runs about 2.2 W, close to its current rating; single source. The 2.2 µH version at 600 kHz saves about the same but keeps the below-minimum problem.
- **Check on P0:** fit the APS0730 on one port and the XGL on the other; compare temperatures and scope the inductor current at the worst case.
- **Verdict:** yes. It is the only cut that helps at 30 W, and it fixes an existing datasheet violation.

### 4. Thicker nickel strips and wire PACK tails (option C, 2026-10-24)

- **What:** series strips go from 0.15 × 7 mm to 0.2 × 10 mm pure nickel. The PACK tails become a nickel pad welded at the cell end, with an 18 AWG power wire and a 28 AWG Kelvin wire soldered to it on the bench (in place of the copper tails the 10-21 study proposed). Each PACK end is about 0.66 mΩ (0.06 W at 9.4 A). The interconnect drops from about 8.5 mΩ to about 4.6 mΩ. The savings in the table are scaled from the study by resistance (3.9 of 4.4 mΩ).
- **Cost:** about $5 of strip and wire, under 1 g. Board: the two PACK power slots become Ø1.5 mm plated holes at z 5.75 (`sb_pack_holes()`), with `BCU_WIRE_RUNS` keep-outs. Carrier: one wire notch per side through the bottom frame (`wire_notches()`; two per side until the 2026-10-24 review merged them).
- **Risks:** the welder has to weld 0.2 mm reliably (the AWithZ P20B is rated to 0.3 mm); buy from a source that sells real nickel, since nickel-plated steel is 2–3× worse. The solder joint must stay inside the weld window, at least 3 mm from the weld spots. The notches thin the bottom frame, and the wires span only the 2.6 mm gap to the board, so they add little flex.
- **Check:** 4-wire joint resistance on a test coupon before welding the real pack (`docs/production/spot-welding.md`). Check the notched frame on the first printed carrier.
- **Verdict:** yes. It can be decided any time before welding.
