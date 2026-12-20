# TPS25751 EEPROM programming — firmware reference
_From TI app notes SLVAFL1 (EEPROM Update Over I2C, Oct 2024) and SLVAFV8A (EC loads a patch bundle, Jul 2025). Written 2026-10-11 for the STM32WB; hardware section updated 2026-10-24 for the CC2340 and P0. The method is unchanged._

## Hardware this assumes (Monolith)
- Two TPS25751As (TPS25751ADREFR, since 2026-12-05; the design began on the TPS25751D, which is pin-identical but takes a different bundle) on the CC2340R5MODA's single I2C bus (I2Ct; I2C0 on DIO6 / DIO8): USB1 at 0x20, USB2 at 0x21 (ADCIN straps, SafeMode). Gauge BQ40Z50-R2 at 0x0B on the same bus.
- Each TPS25751 has its own EEPROM (ST M24512-DFMC6TG) at 0x50 on its own controller bus (I2Cc), shared with its BQ25756.
- Both TPS25751 I2Ct_IRQ outputs and the gauge BTP are wire-ORed onto one IRQ_N line (DIO11). On an interrupt, read INT_EVENT on both controllers to see which one asserted it (Ready-for-Patch and CMD1-complete).
- The CC2340 is flashed over SWD on the J301 Tag-Connect. The pack is not potted; once it is sealed in the cup, updates come over Bluetooth.

## Two image files from TI's USBCPD Application Customization Tool (web GUI)
Use the **2.x** tool (2.0.0, March 2026, added the TPS25751A) and pick **TPS25751A** as the device, with the BQ25756 as its charger (the tool lists it for the A, SLUUDH4 table 3-14). The 1.x tool has no A, and a TPS25751D bundle is not for this part. Both ports take A bundles.
_The P0 bundle (TPS25751A, exported 2026-12-05) is in [`firmware/pd-config/tps25751a/`](../../firmware/pd-config/tps25751a/README.md), with the BQ25756 registers the MCU still writes at boot._
- **Full Flash binary**: the complete EEPROM image, region pointers and both regions. Must be written the very first time so the region headers are correct. Up to 32 KB.
- **Low Region binary**: just the patch bundle (config + FW patch). Used for loading over I2Ct (PBM) and for later EEPROM updates. TI's example is 0x2C80 = 11,392 bytes. Export as a C array and compile it into the MCU firmware.

## EEPROM memory map (fixed by TI)
| Address | Contents |
|---|---|
| 0x0000 | LowRegionStart pointer (0x0000_0800 when valid, 0 when erased) |
| 0x03FC | LowAppConfigOffset |
| 0x0400 | HighRegionStart pointer (0x0000_4400 when valid, 0 when erased) |
| 0x07FC | HighAppConfigOffset |
| 0x0800 | Low region patch bundle (Header_ID 0xACE0_0001) |
| 0x4400 | High region patch bundle (Header_ID 0xACE0_0001) |

Each region holds up to 0x3C00 = 15 KB. The layout uses exactly 32 KB (256 Kbit); the 512 Kbit part just has an unused upper half.

## Boot behavior
- The controller reads the Low region header first, then the High region; at most two attempts, then it aborts.
- On abort (or no/blank EEPROM): BOOT_STATUS (0x2D) is updated, INT_EVENT.ReadyForPatch asserts, MODE (0x03) reads "PTCH", and it waits forever for the host to load a patch (PBM) or send GAID.
- SafeMode: the sink path stays off until a configuration is running.

## Running a 4CC command (all FLxx, PBMx, GAID)
1. If it takes input, write the input to DATA1 (register 0x09).
2. Write the 4 ASCII characters to CMD1 (register 0x08).
3. Wait for CMD1 to read 0x00000000 (success) or "!CMD" (0x21 0x43 0x4D 0x44, failure). Poll every ~10 ms or use the CMD1-complete interrupt.
4. On success, read the output from DATA1.
- Register writes use SMBus block format: [addr][reg][byte count][data…]. Reads: [addr][reg] restart [addr+R] → byte count, data.

## Loading a patch over I2Ct (PTCH → APP), SLVAFV8A
1. Wait for I2Ct_IRQ low (Ready for Patch), confirm MODE = "PTCH".
2. Set the interrupt mask (0x16) to enable CMD1 Complete; clear interrupts (0x18, write 11 × 0xFF).
3. DATA1 = bundle size (4 bytes, little-endian), burst target address (0x30), timeout in 100 ms units (TI recommends 0x32 = 5 s; TRM SPMU379A 6.5.1). Read DATA1 back to confirm (500 µs between write and read).
4. CMD1 = "PBMs". Wait for IRQ; CMD1 must clear and DATA1 byte 0 (PatchStartStatus) must be 0 (4/5/6 = bad size/address/timeout).
5. Plain I2C writes of the Low Region binary to address 0x30, in bursts up to 4095 bytes, 500 µs between bursts (the pointer auto-increments across bursts).
6. Clear interrupts, CMD1 = "PBMc", wait for IRQ, CMD1 clear.
7. Wait 20 ms, read DATA1, then MODE must read "APP ".
- Load the two controllers one at a time (both use burst address 0x30).

## EEPROM commands (TPS25751 must be in APP mode), SLVAFL1
| 4CC | Input | Output | Purpose |
|---|---|---|---|
| FLrd | 4 B address | 16 B of data, no status byte (TRM; confirmed on P0 board 1, 2026-12-20) | Read EEPROM at address |
| FLad | 4 B address | 1 B status | Set write start address |
| FLwd | up to 32 B (TRM SPMU379A 6.5.7) | 1 B status (0xFF = flash busy) | Write at current address, auto-increments |
| FLvy | 4 B region start address | 1 B status | Verify the patch bundle at that address |
| GAID | none | none | Cold reset; reboot from EEPROM |
- Status byte = output byte [1] in TI's example; 0 means OK.
- TI's example waits ~75 µs between FLwd writes.

## Safe update of one region: UpdateRegionOfEeprom(target)
Update the region the controller did NOT boot from (read BOOT_STATUS 0x2D: if region0 error/invalid, update Low; otherwise update High).
1. WriteRegionPointer(target, 0): erase the target's pointer so a half-written region is never booted.
2. FLad(target bundle address: 0x0800 low / 0x4400 high), then FLwd the Low Region binary in 32-byte chunks.
3. FLvy(target bundle address). If it passes, WriteRegionPointer(target, bundle address).
4. WriteRegionPointer(old region, 0) so the next boot uses the new region.
5. GAID to reboot onto the new bundle. Optionally repeat into the other region so both match.
- WriteRegionPointer(p, v): FLad(pointer address 0x0000 or 0x0400) → FLwd(4-byte v) → FLrd(pointer address) and confirm it reads v.
- A power cut at any step leaves at least one valid region.

## Monolith boot flow (MCU firmware)
For each TPS25751 at every MCU boot:
1. Read MODE (0x03). "APP " → read its patch version; if the firmware carries a newer bundle, run UpdateRegionOfEeprom, then GAID.
2. "PTCH" with ReadyForPatch → read BOOT_STATUS (0x2D) for the reason, load the Low Region binary by PBM (→ APP), then repair the EEPROM:
   - Blank EEPROM (first power-up): write the Full Flash image from 0x0000 with FLad/FLwd (or write both regions plus both pointers from the Low Region binary), verify with FLvy, then GAID.
   - Corrupt region: UpdateRegionOfEeprom on the bad region.
3. Dead-battery start (VBUS came up before 3V3): the TPS25751 keeps its VIN_3V3 switch open and runs LDO_3V3 (EEPROM, I2Cc pull-ups) from VBUS until the host clears the dead-battery flag (tps25751 §8.3.2; TRM 4CC "DBfg"). Once 3V3 is up, check the flag and send DBfg, or the controller resets when the cable is pulled.
4. Log the result over Bluetooth.
- First-time programming time estimate: ~32 KB in 32-byte FLwd commands ≈ 1,000 commands; at ~10 ms per command handshake that's ~10–15 s per port.

## P0 bring-up loader (`firmware/app/tps25751_load.c`)
Checked against TI's TPS25751A TRM (SPMU379A, July 2026) on 2026-12-19. Two builds, flashed over J301 with the P0 `.ccxml`:
- `gmake BOARD=p0 PD_LOAD=check`: reads MODE and Boot Flags (0x2D) of 0x20 and 0x21 and writes nothing.
- `gmake BOARD=p0 PD_LOAD=write`: the same check, and it stops there if either controller is missing. Then port by port (port 2 only if port 1 passed): 'PTCH' → PBMs / 256-byte bursts to 0x30 / PBMc → 'APP '. Then the EEPROM: both region pointers to 0, the Full Flash image written from 0x0000 with its pointers held at 0, FLvy on 0x0800 and 0x4400, the whole image read back with FLrd, then the pointers written and read back. Then GAID, and the controller must return 'APP ' with Boot Flags Patch Config Source = 5 (EEPROM). A controller already in 'APP ' from an EEPROM that matches the image is left alone, so a second run writes nothing.
- Results: UART log, and `g_pdLoad` in RAM (address in the map file) for the debugger: `DSLite memory -c targets/p0_cc2340r53_xds110_target_power.ccxml -r 0x200026D0,29 -o out.bin` (length in 32-bit words).
- **P0 board 1, 2026-12-20:** both ports went 'PTCH' → 'APP ' from the EEPROM. 23,632 B written per port (image plus the pointer writes), full read-back matched, about 20.5 s per port. Boot Flags after GAID 0xC3_A2F0_0018 (EEPROM present, Region 0 tried and valid, Patch Config Source 5). IO Config read back: output enable 0x0040 (GPIO6 only) and interrupt enable 0x0008 (GPIO3), as section 3a asks. The CC2340 was then put back on the plain bring-up image. No GPIO is touched: CHG_INH stays high and EN_5V1 / EN_5V2 low.

## Known limits
- SafeMode can't charge from USB until a configuration runs. On a fresh board, power the first boot from a bench supply on the J113 / J114 load pads (PACK_P / GND). The cell holes don't work: a factory gauge keeps Q101 / Q102 off, so they never reach PACK_P.
- Double fault: pack fully dead AND an EEPROM corrupt means no USB recovery, since the MCU can't run to repair it. Very unlikely given the two-region scheme; accepted.
- Bluetooth firmware updates can carry a new Low Region binary, so PD configuration can change after the pack is sealed.
