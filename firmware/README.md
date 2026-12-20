# Monolith MCU firmware

Firmware for U301, a TI CC2340R5MODA (BLE, 512 KB flash / 64 KB RAM), on the production P0 board. Until P0 exists it runs on the **LP-EM-CC2340R53 LaunchPad**, which has the same memory. The plan for that phase is [`../docs/devboard/launchpad-cc2340-plan.md`](../docs/devboard/launchpad-cc2340-plan.md). The dev board was skipped on 2026-10-18 and never built; its `devboard` target stays as the template for P0, whose pin map is the dev board's without the LED (DIO12) and the UART RX (DIO20). A `boards/p0.syscfg` is still to write ([`../docs/spec.md`](../docs/spec.md), Firmware). P0's pins are in the notes on `hardware/Production/mcu.kicad_sch` and in the spec's MCU pin table. Design notes: [`../docs/firmware/`](../docs/firmware/).

**Status (2026-10-20, unchanged on 2026-11-13):** no P0 board has been built, so the firmware has only run on the LaunchPad. Tools installed on this machine (CCS 21.0.1, LPF3 SDK 9.23.00.27, UniFlash 9.7.0). The skeleton builds with no warnings: about 10 KB flash and 10.6 KB RAM, 8 KB of it heap. It runs on the LaunchPad: Day 1 (flash and UART log) and plan tests T1, T3, T5 and T6 (TI's `basic_ble`, see [BLE build](#ble-build)) passed on 2026-10-20; results are in the plan.

## Install (once)

Install everything under `C:\ti` (the default). Paths with spaces break TI's build tools.

1. **Code Composer Studio** 21.0.1, installed to `C:\ti\ccs2101`: <https://www.ti.com/tool/CCSTUDIO>. Only two device families are needed: Wireless connectivity, which covers the CC23xx, and MSPM0, for the LP-MSPM0G3519's probe. Unattended install: `ccs_setup_21.0.1.00010.exe --mode unattended --prefix C:\ti\ccs2101 --enable-components PF_WCONN,PF_MSPM0`. It brings:
   - the TI Arm Clang compiler (`ccs/tools/compiler/ti-cgt-armllvm_*`);
   - SysConfig (`ccs/utils/sysconfig_*`);
   - `gmake` (`ccs/utils/bin/gmake.exe`);
   - the XDS110 USB drivers and DSLite, the command-line flasher.
   
   We don't use the CCS IDE to build. It's installed for these tools, and it's handy for single-stepping later.
2. **SimpleLink Low Power F3 SDK** 9.23.00.27: <https://www.ti.com/tool/download/SIMPLELINK-LOWPOWER-F3-SDK>. It installs as `C:\ti\simplelink_lowpower_f3_sdk_9_23_00_27` and also installs SysConfig 1.26.4 at `C:\ti\sysconfig_1.26.4`, which the build uses (the SDK was tested with 1.26.x; CCS 21 ships 1.28.1). Unattended: `--mode unattended --prefix 'C:\ti'`.
3. **UniFlash** 9.7.0, installed to `C:\ti\uniflash_9.7.0`: <https://www.ti.com/tool/UNIFLASH>. Day 1 uses it to check the probe connection and to save the target configuration (`.ccxml`).
4. **Point the build at the tools.** In `firmware/`, copy `tools.mak.example` to `tools.mak`. Then make the three version numbers in it match the folder names that actually exist under `C:\ti`: the SDK, `sysconfig_*` and `ti-cgt-armllvm_*`.
5. **Put gmake on the Git Bash path.** Add this line to `~/.bashrc`, with the version folder fixed to match yours, then open a new Git Bash:
   ```bash
   export PATH="$PATH:/c/ti/ccs2101/ccs/utils/bin"
   ```

Then check the installs. All three commands should print a version:

```bash
gmake --version
```
```bash
/c/ti/ccs2101/ccs/tools/compiler/ti-cgt-armllvm_5.1.1.LTS/bin/tiarmclang --version
```
```bash
ls /c/ti/ | grep simplelink_lowpower_f3_sdk
```

## Build

From Git Bash in `firmware/`:

```bash
gmake
```

The output goes to `build/launchpad/batterybank_launchpad.out`, with a `.hex` and a `.map` next to it. `gmake clean` removes `build/`.

## Flash

**First time (day 1):** follow the plan's section 1 for the probe wiring, then:

1. Open UniFlash, choose device **CC2340R53**, connection **Texas Instruments XDS110 USB Debug Probe**, then click **Start**.
2. Click **Verify** under Settings & Utilities, or just connect. It must read the device.
3. Save the target configuration as `firmware/targets/lp_em_cc2340r53_xds110.ccxml`.
4. Load `build/launchpad/batterybank_launchpad.out` and click **Load Image**.

**After that:**

```bash
gmake flash
```

**P0 (U301 CC2340R5MODA):** `gmake BOARD=p0`, then `gmake BOARD=p0 flash DSLITE=C:/ti/uniflash_9.7.0/deskdb/content/TICloudAgent/win/ccs_base/DebugServer/bin/DSLite.exe`. The `p0` target flashes over J301 (Tag-Connect TC2030-NL) with `targets/p0_cc2340r53_xds110_target_power.ccxml`, which is set to "Target supplied power". Use Uniflash's DSLite: the LP-MSPM0G3519's XDS110 runs firmware 3.0.0.45, newer than CCS 21.0.1's emulation package, and CCS's DSLite fails with error -707 ("xdsicicle could not be located"). **First flash of a blank module:** a fresh CC2340R5MODA comes up with debug closed, and DSLite stops with "Flash loading is currently not supported if debugging is not allowed". Run `powershell -ExecutionPolicy Bypass -File tools\cc23_first_flash.ps1` (add `-Erase` if an older image locked debug). It programs over SACI without connecting the CPU. Our CCFG opens debug, so after that `gmake BOARD=p0 flash` works. First P0 flashed this way on 2026-12-19. SysConfig knows the module as device `CC2340R5MODA` (package MHA, the CC2340R53 memory map), with pin names such as `DIO24_A7`. Never use `targets/lp_em_cc2340r53_xds110.ccxml` on P0: that one has the probe drive 3.3 V into the board's 3V3 rail (measured 2026-10-20). Logs come out on J301 pin 6 (UART_TX on DIO18, UART0 TX, since 2026-11-07; there is no RX), into a 3.3 V USB-UART adapter's RX, with GND on J301 pin 5. Don't plug the gauge cable from J302 into J301. Details: [`../docs/production/p0-bringup-and-training.md`](../docs/production/p0-bringup-and-training.md).

**Dev board (U301 CC2340R5MODA; never built, kept as the template for P0):** same probe, same `.ccxml`, J102 → cable → J301. Power the board from a current-limited bench supply on J104 first (`docs/devboard/bringup-config-checklist.md` §1); the probe must not be the only thing holding up 3V3.

```bash
gmake BOARD=devboard
gmake BOARD=devboard flash
```

Output: `build/devboard/batterybank_devboard.out`. Logs come out on J302 (TX RX G) at 115200 8N1; wire TX/RX/G to the XDS110's UART pins on the LP-MSPM0G3519 (J101 TXD/RXD, XDS side), only with the board's 3V3 up.

## BLE build

`ble/` holds TI's `basic_ble` example (LPF3 SDK 9.23), copied unchanged except for one SysConfig change (LF clock from LF RCOSC, as P0 has no 32 kHz crystal). It is built with TI's own makefile, using the paths from `tools.mak` (plan test T6):

```bash
gmake -C ble          # builds ble/basic_ble/freertos/ticlang/basic_ble.out
gmake -C ble flash
gmake -C ble gui      # opens basic_ble.syscfg in the SysConfig GUI
gmake -C ble clean
```

## What the skeleton does

- It prints a banner and the reset reason on the XDS110 UART: 115200 8N1, on the COM port called "XDS110 Class Application/User UART".
- The red LED blinks at 1 Hz.
- BTN-1 stands in for IRQ_N. Each press logs a falling edge. On the dev board the real IRQ_N is used, and its level is logged once a second.
- On the dev board, `outputsSafe()` drives CHG_INH high, EN_5V1/EN_5V2 low and 3V3_SLEEP high first thing after `Board_init()`.
- **CCFG:** LF clock from LF RCOSC, and the bootloader's pin trigger is off. Both choices are explained in `boards/launchpad.syscfg`.

## Layout

| Path | What |
|---|---|
| `Makefile` | Command-line build in the style of TI's SDK example makefiles. SysConfig generates into `build/<board>/syscfg` |
| `tools.mak.example` | Tool paths. Copy it to `tools.mak`, which git ignores |
| `boards/launchpad.syscfg` | LaunchPad pins (from TI's board file) and CCFG |
| `boards/launchpad_bldr.syscfg` | LaunchPad with the SDK-default bootloader CCFG: the T1 positive control (`gmake BOARD=launchpad_bldr`). Not for normal use |
| `boards/devboard.syscfg` | Dev-board pin map from `docs/devboard/cc2340-pin-budget.md`: DIO12 LED, DIO24 CHG_INH, DIO3/4 EN_5V1/2, DIO21 3V3_SLEEP, DIO11 IRQ_N, UART0 on DIO18/20 (J302 on the dev board), I2C0 on DIO6/8. Every output starts in its safe state. P0 uses the same pins except DIO12 and DIO20, which are spare there, and its UART_TX goes to J301 pin 6 |
| `app/` | Application sources |
| `targets/` | `.ccxml` target configurations saved from UniFlash |
| `ble/` | TI's `basic_ble` example and a wrapper `Makefile` (see [BLE build](#ble-build)) |
| `tools/cc23_first_flash.ps1` | First flash of a blank or locked CC23xx over SACI (P0) |
| `tools/wdt_halt_test.js` | CCS scripting test for plan test T3 (watchdog under a halted debugger) |
| `CLAUDE.md`, `.mcp.json`, `.claude/skills/`, `.theia/` | Generated by CCS 21 for its AI assistant and IDE; not used by the build |

**NoRTOS for now.** The bring-up tests don't need an RTOS. TI's BLE stack for the CC23xx runs on FreeRTOS, so the app moves to FreeRTOS at the BLE step (plan test T6).

## The I2C bus is shared with the gauge adapter

On P0 the CC2340's I2C0 (DIO6/8) is the same wire pair as J302, where the EV2400 (or BQStudio) talks to the gauge. Two masters on it collide: on 2026-12-20 the old build, which scanned every address once a second, ran during a whole night of gauge work on board 1 and the EV2400 then hung with status 8 on every transfer until its USB device was restarted. So:

- `make BOARD=p0` opens I2C but never polls it (the PD_LOAD builds use it once at boot).
- `make BOARD=p0 I2C_SCAN=1` adds the once-a-second scan and gauge reads. Only with no adapter on J302.
- `make BOARD=p0 NO_I2C=1` never opens I2C: SDA and SCL stay inputs with the pull-up SysConfig gives them. Flash this one before any gauge work with an adapter on J302. The UART banner says which build it is.
