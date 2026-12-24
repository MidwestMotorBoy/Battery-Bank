# Board 1: programming the ChemID after TI answers

> **2026-12-24: the pack cell is now the Linkdata INR21700S-70P.** This run was on BAK N21700CX-65E
> cells, so TI's answer is for the BAK cell. Don't program it for 70P packs and don't resume this run
> with the new config: start a new run folder on 70P cells (`research_notes/Linkdata 70P/`, section 5).

This is a plan, prepared 2026-12-21. Nothing in it has been done. Each step that installs software
or writes to the gauge waits for Logan's go.

## Where things stand

- Part 1 of `runs/board1-chem1` is done. The run is paused at step 6, "B6 ChemID from TI".
- The bench is in the safe state, verified 2026-12-21 03:05 CT with `monolith_gauge probe`:
  - load input off;
  - supply on at the cell sum (11.16 V), 0 mA;
  - gauge CHG and DSG FETs off (XCHG, XDSG), FET_EN cleared;
  - Safety and PF clear;
  - ChemID still the default 0x1210.
- The files for TI are in `tools/gauge/runs/board1-chem1/gpcchem-variants/`. Upload both, fresh30
  first and then filled, as two separate GPCCHEM runs. Note the ChemID and max deviation from each.
- Installed: Battery Management Studio (bqStudio) **1.3.101**, in `C:\ti\BatteryManagementStudio`.
- `C:\Users\Logan\Downloads\ChemUpdate1288.zip` is on the PC.
  - SHA-256 checked 2026-12-21: `71ca19992830ca75cc121cb69acbb0ba5cb937e3af4104c6bb61431d38167413`.
- The **1.3.127 installer is not on the PC yet**. Downloading it from ti.com needs Logan's yes.

## Steps

1. **Decide the ID.** If the two TI reports name the same ChemID, use it. If they differ, take the
   one with the lower max deviation and tell the coordinator before going on. Note the ID and the
   deviation in the bring-up log.
2. **Keep the PC's adapter DLLs.** `tools/gauge` reaches the EV2400 through
   `C:\ti\BatteryManagementStudio\bq80xrw.dll`, and the installer may replace it. Copy both DLLs
   aside first, for example to `C:\Users\Logan\Documents\ti-dll-backup-20261221\`. Current
   hashes:
   - `bq80xrw.dll` (68,608 bytes): `efa9d56c10c066ad089267848225aa52f6ce42e686ead48a68b515e58d1a7ae7`
   - `bq80xusb.dll` (51,200 bytes): `11f6c453023d4f6c05a8b58d79f889f79ef0af60726d89ca24e3c7f653473628`
3. **Install bqStudio 1.3.127** over 1.3.101 (needs Logan's go, and the download first). Then
   check the two DLLs' hashes again.
   - If either changed, run the read-only `monolith_gauge probe`.
   - If the probe fails, put the saved copies back.
4. **Load the chemistry update.** In bqStudio, use Help > Update Chemistry and pick
   `ChemUpdate1288.zip`. Close bqStudio and open it again so the new list loads.
5. **Program the ID** (needs Logan's go).
   - No other program may hold the EV2400: the run is paused, so it doesn't.
   - In bqStudio's Chemistry panel, select the ID from step 1 and program it.
   - Don't touch the Commands panel, Write All or Import.
   - Stop on any unexpected dialog.
   - Close bqStudio when done, so it lets go of the EV2400.
6. **Read back** with `.\.venv\Scripts\python.exe -m monolith_gauge probe`, which only reads. The
   ChemID line must show the new ID, and Safety and PF must be clear.
7. **Check the training profile.** Programming a chemistry rewrites the gauge's chemistry tables
   and may move other values.
   - Run `.\.venv\Scripts\python.exe -m monolith_gauge config diff --profile training`, which only
     reads, and list every line that differs.
   - Expected: nothing, or only chemistry-owned values. The run's own step "B6 re-check data flash
     after the ChemID" writes the training profile back when it resumes, so that's when anything
     differing gets corrected.
8. **Resume** (Logan launches):
   `.\.venv\Scripts\python.exe -m monolith_gauge run --run-dir runs/board1-chem1 --confirm chemid`.
   - The run refuses to go on if the ChemID still reads 0x1210.
   - It then re-checks the data flash, enables gauging, and starts the learning cycle (Part 2).
   - The learning-cycle rests now end as soon as the gauge reports its update (minimum 30 min,
     the fixed time as the ceiling).
   - Part 2 can wait for the decision between a bench pack and a welded pack. If it waits more than
     a couple of days, give the cells a storage charge first: they are sitting at empty.
