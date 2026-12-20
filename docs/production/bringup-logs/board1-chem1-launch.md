# Board 1: launching the ChemID stage (B0 to B6)

Prepared 2026-12-20 03:10Z, software only. Rehearsal 2 passed with the same code: `board1-rehearsal2/`.

## Bench before starting

- **EV2400:** on J302. Tag-Connect off J301. Close BQStudio.
- **CC2340:** must be running the NO_I2C build (flashed 2026-12-20, `board1-flash-noi2c.txt`).
- **Cells:** in.
- **Supply:** on, at about the cell sum with a 0.1 A limit.
- **Load:** connected, input off.
- **Windows Update:** paused.

## Launch: two PowerShell windows on the PC

Window 1 runs the watchdog. Start it first.

```powershell
cd C:\Users\Logan\Documents\BatteryBank\tools\gauge
.\.venv\Scripts\python.exe -m monolith_gauge watchdog --run-dir runs/board1-chem1
```

Window 2 runs the run itself.

```powershell
cd C:\Users\Logan\Documents\BatteryBank\tools\gauge
.\.venv\Scripts\python.exe -m monolith_gauge run --run-dir runs/board1-chem1
```

`.venv` is a durable copy of the scratch venv used tonight: same packages, same pyvisa-py backend, and the 77 tests pass in it.

**Resume** after an abort, a stop or a PC restart: fix the cause, start the watchdog again, then run the same `run` command. It continues at the step in `state.json`:
- a rest keeps the time it already did;
- a charge or a discharge starts that step again.

A discharge interrupted part-way leaves a gap in the ChemID log. The packer flags any gap over 100 s. If TI rejects the log, redo the stage from B1 in a new run folder.

## What it executes

| Step | What happens | Ends when |
|---|---|---|
| B0 preflight | Checks: device type, unsealed, data flash matches the `training` profile (CUVC off, 0x3F), PF_EN/FUSE_EN off. Sets supply OVP 17.2 V / OCP 3.5 A and load Von 9.8 V, and reads them back. Supply to the cell sum at 0.1 A, then FET_EN on. Hold idle check of 5 mA or less. 500 mA for 60 s each way, gauge against instruments. No protection proof (`run.prove_protections: false`) and no current calibration. | All checks pass |
| B1 charge | 3,175 mA to 16.80 V. The supply is trimmed so the highest cell sits at 4,200 mV. | Gauge current at or under 100 mA with the cells at target. Abort after 5 h. |
| B2 rest | Hold: load off, supply at the cell sum + 0.3 V with a 1 mA limit | 2 h 5 min |
| B3 discharge | 650 mA from the load | Lowest cell at 2,500 mV. Abort after 13 h or 7,200 mAh. |
| B4 rest | Hold | 5 h 5 min |
| B5 | Packs `runs/board1-chem1/gpcchem/monolith-p0-gpcchem.zip` for TI. Current comes from the load's meter; one row every 10 s. | |
| B6 | **Pause.** Bench in the safe state: load off, supply at the cell sum (0.1 A, OCP 0.2 A), FETs off, FET_EN cleared. | Logan uploads the zip, programs the ChemID, then runs `run ... --confirm chemid`. That refuses while ChemID is still 0x1210. |

The safe state was chosen for the wait (not the hold) because the wait is unattended and may last a day. With the FETs open nothing can flow in or out of the cells. It also does not depend on the supply's setpoint staying above a pack that is no longer watched.

**Gauge writes in this stage:**
- FET_EN set in B0, and cleared at the B6 wait. In unsealed mode the gauge copies FET_EN into data flash (Mfg Status Init, TRM 14.1.18).
- Nothing else. B5 only writes files on the PC.
- The next writes come after the ChemID, in B6's re-check, and only on Logan's resume.

## Limits in force

| Source | Limits |
|---|---|
| Script: cells | Abort on a cell over 4,220 mV or under 2,450 mV. Imbalance limit 150 mV, or 300 mV once the lowest cell is under 3.3 V. |
| Script: temperature | Thermistors: over 42 °C charging, over 50 °C discharging, under 10 °C, or rising faster than 2 K/min. |
| Script: current and supply | Supply above 16.95 V. Gauge against instruments: off by more than 5 % + 50 mA three samples running. Over 5 mA for 60 s in a rest. |
| Script: lost contact | Gauge silent 10 s in a charge, 15 min in a rest, or 5 min in a discharge (with the load above 11.2 V). Supply or load silent 60 s. |
| Script: duration | Charge over 5 h. Discharge over 13 h or 7,200 mAh. |
| Every abort | Ends in the safe state: load off, supply at the cell sum 0.1 A / OCP 0.2 A, FETs off. |
| Watchdog | If status.json goes 60 s without a heartbeat, it kills the runner, turns the load off, and sets the supply to 0.1 A at cell sum + 0.2 V (after a charge) or + 0.4 V (otherwise). It cannot reach the gauge. |
| Instruments | Supply OVP 17.2 V and OCP 3.5 A. Load Von 9.8 V. |
| Gauge (training profile) | CUV 2,400 mV (recovery 2,900), COV 4,250 mV, over-temperature on charge 45 °C, OTFET set so an over-temperature trip opens the FETs, CUVC off. |

## If the PC restarts with both the script and the watchdog dead

Only the instruments and the gauge act.

- **Mid-charge:** the supply keeps its last setting: at most 16.90 V (16.80 V plus the +100 mV trim cap) and 3.175 A. The pack finishes in CV and floats there, at about 4.20 to 4.22 V a cell. The gauge's COV at 4,250 mV opens the CHG FET if a cell goes past it. OVP 17.2 V is the supply's own backstop. Nothing ends the float, so it continues until someone comes back.
- **Mid-discharge:** the load keeps drawing 650 mA. It stops itself at Von 9.8 V, about 2.45 V a cell on average. If one cell gets there first, the gauge's CUV at 2,400 mV opens the DSG FET and the load stops for lack of voltage. The supply stays in its hold (1 mA above the pack), so it cannot drain the pack.
- **Mid-rest or at the B6 wait:** nothing is flowing. The hold, or the safe state, stays as it is.

## Durations, from the start

Starting from cells at about 3.54 V resting:

| Step | Duration | Elapsed at the end |
|---|---|---|
| B0 | about 5 min | |
| B1 charge | 2.5 to 3 h (about 1.5 h CC, then CV down to 100 mA) | about 3 h |
| B2 rest | 2 h 5 min | about 5 h |
| B3 discharge | 9.5 to 10 h (about 6.2 to 6.4 Ah at 650 mA) | about 15 h |
| B4 rest | 5 h 5 min | about 20 h |
| B5 pack | seconds | |
| B6 pause | | about 20 h, at the latest about 21 h after the start |

If started at 9:00 AM, the pause comes about 5:00 to 6:00 AM the next day. Started at 9:00 PM, it comes about 5:00 to 6:00 PM the next day.
