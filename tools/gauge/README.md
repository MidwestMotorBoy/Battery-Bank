# Gauge automation (BQ40Z50-R2, Monolith P0)

Python that sets up, calibrates and trains the pack's fuel gauge from a PC, with a supply and a DC load on J113 / J114. The person wires the bench; the script does the rest, apart from two steps that only TI's BQStudio can do.

**Status (2026-12-06): tested against a simulated bench only.** Nothing here has touched the real gauge, adapter or instruments yet. What that leaves unproven is listed under [Not yet proven on hardware](#not-yet-proven-on-hardware).

The plan this implements, with the bench wiring: [Automated gauge setup and calibration plan](https://claude.ai/artifact/9VmyDJSKp9vEYNBJXqAyAk). The data flash values and the reasons for them: `docs/production/p0-bringup-and-training.md` section 3.

## What is in here

| Path | What it does |
|---|---|
| `monolith_gauge/df_map.json` | All 769 data flash parameters (address, type, range, default), parsed from TRM table 15-1 by `scripts/make_dfmap.py` |
| `monolith_gauge/bq40z50.py` | SBS readings, manufacturer commands, data flash read / write by name with read-back |
| `monolith_gauge/transport.py` | SMBus through a CP2112 USB bridge (HID), plus its GPIO to hold NRST low; or through TI's EV2400 |
| `monolith_gauge/ev2400.py` | The EV2400 through BQStudio's 32-bit `bq80xrw.dll`, run as a helper under a 32-bit Python |
| `monolith_gauge/instruments.py` | UNI-T UDP6942B supply and Rigol DL3000 load over SCPI |
| `config/monolith-p0.yaml` | The data flash values (`production`, `training`, `initial`) and the run's currents, times and limits |
| `monolith_gauge/config.py` | Compare, write and verify the YAML against the gauge |
| `monolith_gauge/calibrate.py` | Voltage, CC offset, board offset, current and temperature calibration from the raw ADC output |
| `monolith_gauge/runner.py` | The run: steps, the supervisor that checks every sample, saved state, resume |
| `monolith_gauge/watchdog.py` | A second process that turns the load off and the supply down to a 0.1 A trickle if the runner goes quiet |
| `monolith_gauge/gpcchem.py` | Packs the ChemID log as the zip TI's GPCCHEM tool takes |
| `monolith_gauge/predict.py` | Predicts a running discharge's full Ah and Wh from a fit of the cell's voltage curve (read-only) |
| `monolith_gauge/sim.py` | A simulated pack, gauge, supply and load on a virtual clock |
| `tests/` | 50 tests: the full run and every interlock, on the simulation |

## Try it without hardware

```
cd tools/gauge
pip install pyyaml pytest
python -m pytest -q                                   # about 30 s
python -m monolith_gauge run --sim --run-dir runs/sim # the 35 h run in about 10 s
```

The run folder then holds `log.csv` (every sample), `status.json` (the heartbeat), `state.json` (where to resume), `gpcchem/*.zip` and `summary.json`.

## On the bench

Install `requirements.txt`, copy `config/bench.example.yaml` to `config/bench.yaml` and fill in the instrument addresses. Then, in this order:

With the **EV2400** instead of a CP2112 (`transport: ev2400`): install a 32-bit Python 3.12 beside the normal one (python.org installer, per user, no PATH change) and give its `python.exe` as `python32`; it needs no packages. Close BQStudio first, since one program at a time can hold the adapter, and hold NRST low with a jumper (Tag-Connect socket pin 3 to pin 5): the EV2400 has no GPIO here. The DLL's C interface is not published; `ev2400.py` lists the signatures as read from the DLL's code. The first transfer after opening the adapter sometimes fails (status 772); the transport's retries cover it.


1. `python -m monolith_gauge probe`. Reads the supply, the load and the gauge; changes nothing.
2. `python -m monolith_gauge dfcheck --save fresh.bin` on a factory-fresh gauge. Every parameter should equal its TRM default. That is the proof that the address map is right, and it has to pass before anything is written.
3. On the cell simulator (bring-up doc stage 4), FETs off:
    - `config apply --profile training --initial`, then `config verify --profile training`;
    - `cal voltage --cells <four DMM readings in mV>`, `cal offset`, `cal board-offset`, `cal temp --ref <room degC>`.
4. On the real cells, supply and load on J113 / J114 through the ideal diode and fuse:
    - first a rehearsal, about 15 min, its own run dir: `watchdog --run-dir runs/rehearsal1` in one window, `run --rehearsal --run-dir runs/rehearsal1` in another. Preflight, 3 min charge at 2 A, 2 min rest, 3 min discharge at 650 mA, 2 min rest, then the safe end state. Same code, checks, log and watchdog as the real run;
    - `python -m monolith_gauge watchdog --run-dir runs/pack1` in one window;
    - `python -m monolith_gauge run --run-dir runs/pack1` in another.
5. The run pauses after the ChemID log is packed. Upload the zip to TI, program the ChemID in BQStudio, then `run --run-dir runs/pack1 --confirm chemid`.
6. It pauses again at the end for the golden image export.

## The run (pack 1, about 35 h, plus about 13 h with `--check-cycle`)

| Step | What happens | Ends when |
|---|---|---|
| B0 preflight | Device type, data flash against the `training` profile, supply OVP 17.2 V / OCP 3.5 A and load Von 9.8 V set and read back, FET_EN set. Then the proofs: the over-voltage threshold is put below the cells and the CHG FET must open, the over-temperature threshold is put below the cell temperature and the DSG FET must open (this is the check that FET Options really has OTFET set), both are put back, and 0.5 A for a minute each way must show at the gauge with the right sign and size | All checks pass |
| B1 charge | 3,175 mA to 16.80 V | Current at or under 100 mA |
| B2 rest | Load off, supply holding (below) | 2 h 5 min |
| B3 ChemID discharge | 650 mA (C/10) | Lowest cell at 2.50 V |
| B4 rest | | 5 h 5 min |
| B5, B6 ChemID | Log packed for TI; **pause** for the upload and the BQStudio Chemistry plugin | ChemID is no longer the default 0x1210 |
| B7 enable gauging | GAUGE_EN, LF_EN | Update Status 0x04 |
| B8, B9 charge, rest 2 h | | Update Status 0x05 |
| B10, B11 discharge at 1,300 mA (C/5), rest 5 h | | Update Status 0x06 |
| B12 (optional) | A second cycle as a check | Update Status 0x0E |
| B13 | Charge 3,000 mAh for storage, write the production Term Voltage / CUV / Shutdown Voltage back, write the summary | |
| B14 | **Pause** for the golden image export | |

There is no current calibration in the run: on board 1 `cal current` came out 0.5 % worse than the factory CC Gain (see below).

## The supply is never switched off

The UDP6942B sinks about 280 mA from its terminals when its output is off, when its setpoint is below the pack, or (about 146 mA) when its current limit is 0. Its own meter shows 0 while it does. So the script, the watchdog and `off` never switch it off. The bench has two resting states:

- **hold** (rests, discharges, the end of a charge): load off, gauge CHG FET on, supply ON at the cell sum + 0.3 V (never above 16.8 V) with a 1 mA limit. The gauge sees about +1 mA, which is under the 5 mA rest limit. In a rest the setpoint follows a pack that climbs. Refused with the CHG FET open (the 1 mA would have nowhere to go and the board would sag).
- **safe** (every abort and stop, any script error, the rehearsal's end): load off, supply ON at the cell sum with a 0.1 A limit and a 0.2 A OCP, read back after a settle; the cell sum is read again once current has stopped; then FET_EN, CHG_EN, DSG_EN off and both FETs proven open. The board stays powered from the supply; the cells are cut off. A run resumed after this closes the FETs again with the supply at the cell sum first.

Every setting is read back (0.5 s settle, then one re-read at 1 s). The simulator models the sink, and the tests fail on a single mAh of it.

The ChemID discharge and its rest double as the first two steps of TI's learning cycle (SLUA903), which is why the cycle starts with a charge.

## What stops a run

Every sample (2 s while current flows, 10 s in a rest) is checked. Any of these puts the bench in the safe state above and ends the run as `aborted`, with the reason in `status.json`:

- a cell above 4,220 mV or below 2,450 mV;
- cells more than 150 mV apart, or 300 mV once the lowest is under 3.3 V (not checked under 2.9 V, where a 1 % capacity difference is already hundreds of mV and the per-cell floor is the check);
- a cell thermistor above 42 °C charging, above 50 °C discharging, below 10 °C (an open thermistor reads very cold), or rising faster than 2 K per minute;
- any gauge protection or permanent-failure flag, or a gauge FET open when it should be closed. One exception: SafetyStatus CUVC alone (0x4000) during a charge and in a rest up to 2 min after one. With the default Ra table (658 mOhm at low charge) it trips on charge current (board 1, 2 A). It is never tolerated in a discharge, and a discharge waits up to 2 min for the DSG FET to come back on;
- current well off the setpoint, or the gauge and the instrument disagreeing by more than 5 % plus 50 mA three samples running;
- more than 5 mA flowing during a rest for a minute;
- the gauge (EV2400) not answering for 10 s in a charge, 15 min in a rest, or 5 min in a discharge (meanwhile the load's voltage must stay above 4 x (2,500 + 300) mV);
- the supply or load not answering on the LAN for 60 s (every command is retried every 2 s, the session reopened if the driver can, heartbeats kept so the watchdog waits);
- a charge running past 5 h, or a discharge taking out more than 7,200 mAh;
- any error in the script itself.

Behind the script, in case the PC itself fails: the watchdog process (after 60 s of silence it ends the runner, turns the load off and the supply to 0.1 A at the cell sum + 0.2 V after a charge, or + 0.4 V otherwise, never above 16.8 V; it cannot reach the gauge, so the FETs stay as they were), the supply's own OVP and OCP, the load's own Von cut-off, the gauge's protections (COV 4,250 mV, CUV 2,400 mV during training), and F102 in series with PACK+. `off --run-dir <dir>` does what the watchdog does, by hand.

The charge voltage is trimmed from the gauge's cell readings, so the cells sit at 4.200 V despite the drop in the diode and leads. The trim is capped at +100 mV at full current and +44 mV at the end of charge, follows the highest cell and not only the pack sum, and starts from the highest cell's headroom.

## Not yet proven on hardware

- **The CP2112 transport.** Written from Silicon Labs AN495. `probe` is its first test.
- **Proven 2026-12-19 on P0 board 1 through the EV2400:** SBS word reads, a word write (AtRate, restored), MAC 0x44 block reads (DeviceType 0x4500, firmware 2.08 build 50), and `dfcheck`: 0 of 769 parameters differ from the TRM defaults, so the address map is right. Every value also matches BQStudio's export (`docs/production/bringup-logs/board1-fresh.gg.csv`) apart from BQStudio's display scaling. Data flash writes are still unproven.
- **The calibration formulas.** From TI SLUA734, checked only against the simulation, which was written from the same formulas. Each result is range-checked against the factory default before it is written, and the raw data's byte order is detected from the data (the TRM is ambiguous).
- **The instrument drivers.** Written from the makers' manuals. To check on day one: whether the UDP6942B's USB port is a test instrument or a serial port, and that the DL3000 really stops sinking below Von with the PC unplugged (its "Von latch" option must be off).
- **Calibration on P0 board 1 (2026-12-20), what hardware showed.** `cal voltage` is good: the cells read within 2 mV of a DMM. **Do not trust `cal current` or `cal board-offset` as built; fix them before boards 2 and 3.**
  - `cal current` came out about 0.5 % below what normal-mode `Current()` needs, twice (charge-direction reference against the supply, then discharge against the DL3021A): Current() then read 2 A as about 1,988 mA. The factory CC Gain (3.58422) read -1,998.6 mA at a true -1,997.6 mA (0.05 %) and was put back. The tool's CAL-mode gain math (raw counts minus (CC Offset + Board Offset) / samples) does not match the firmware's normal-mode path on this board.
  - `cal board-offset` wrote -133 (CC Offset 159), and is suspect for the same reason. With it, Current() still reads about +2.4 mA at a true -97.4 mA. Left in place on board 1 for now.
  - Log: `docs/production/bringup-logs/board1-cal-current.txt`.
  - Calibrate current in the discharge direction against the DL3021A's meter (the standard method). The UDP6942B's CC output was within 0.1 % of the load, but its meter reads 2.5-4 mA low in CV and shows only its setpoint in CC, so don't use its meter as the reference.
  - **The UDP6942B sinks about 280 mA from the pack** when its output is off or set below the pack (its own meter shows 0). The run script, the watchdog and `off` now keep it on (see "The supply is never switched off"); proven in the simulator only.
  - **CUVC trips on charge** at low state of charge with the default Ra table (grid 14 = 658 mOhm): at 2 A it needs min cell - 2 A x 0.66 Ohm <= 2.4 V. It clears within seconds of the current stopping.
- **The simulated gauge's learning rules** are a simplification of SLUA903. The real gauge decides when Update Status moves; the run waits for it, rests up to 2 h longer if it has not moved, and stops if it still has not.

## Predicting a discharge before it ends

```
.\.venv\Scripts\python.exe -m monolith_gauge predict --run-dir runs/board1-chem1 --anchor 0.096:3.438 --svg runs/board1-chem1/predict.svg
```

It reads `log.csv` only, so it is safe beside a live run, and takes about 10 s. It prints the Ah and Wh out so far, the predicted totals at the cells and at the load, a range, the clock time the step should end, and the time the measured curve should tell the fits apart (run it again then).

The prediction is not a linear stretch of the mAh so far. It fits a model of the cell's open-circuit voltage built from the two electrodes' published curves (NMC811 against graphite-SiOx, Chen et al. 2020, plus extra silicon at three shares) to the discharge so far, the constant-current part of the charge before it, and the rested voltages before and after that charge. Then it runs the model down to the step's cut-off with the resistance it measured, rising near empty. The docstring in `predict.py` has the detail.

The bottom of the curve is still ahead while a discharge runs, and the electrode curves alone cannot place it. A rested voltage measured below the start of the charge pins it: `--anchor AH:V` gives one, AH below the rest before the charge. For board 1 that is 3.438 V at 0.096 Ah below (the start of rehearsal 1, 2026-12-20 02:27Z; rehearsals 1 and 2 then put 96 mAh in before the 3.537 V rest that started the ChemID charge).

## Not automated

- Programming the ChemID and exporting the golden image (BQStudio only; TI offers no scripting for either).
- Uploading the log to TI (needs a myTI login).
- Arming PF_EN, FUSE_EN and the Enabled PF bits, and sealing. These stay a deliberate manual step after the run.
- Packs 2 to 5 from the golden image. Next piece of work, once pack 1 has produced one.
