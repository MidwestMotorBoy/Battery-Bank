# Monolith BLE firmware (P0, CC2340R5MODA)

The pack's Bluetooth firmware: the Monolith GATT from [`docs/app/ble-gatt-spec.md`](../../../docs/app/ble-gatt-spec.md) (protocol 1.1) on TI's BLE5-Stack, for the production P0 board. It is what the iPhone app on the `app` branch talks to.

Started from TI's `data_stream` example (LPF3 SDK 9.23, peripheral only). The TI files under `app/` and `common/` are kept close to the SDK's so SDK updates stay easy to merge. Our code is in `app/monolith/`.

## Status: bring-up stage 3, running on board 2

| Stage | What | State |
|---|---|---|
| 1 | BLE stack on P0's pins, advertising as `Monolith` | runs on board 2 (2026-12-20) |
| 2 | Full Monolith GATT table, pairing window, Settings in flash, Commands | runs; read/notify checked from a PC, writes and pairing not yet |
| 3a | Gauge over I2C: SBS readings, status registers, DAStatus2 temperatures, capacity/cycles/SOH, lifetime data (Pack Life) | runs on board 2 (unconfigured gauge, no cells) |
| 3b | TPS25751 port state, role and contract; cable-attach pairing window | runs; board 2's controllers aren't configured yet, so both ports read FAULT |
| next | Port power (`power_dw`, from the BQ25756 ADC behind the TPS25751s), charge control, ship mode, OTA | not started |

**Two builds.** `MONO_GAUGE=1` (the default) reads the bus; `MONO_GAUGE=0` never opens I2C and shows the stand-in values from `MonoPack_init()` (50 %, 14.8 V, idle, ports detached).

**A `MONO_GAUGE=1` image makes the CC2340 an I2C master** on the bus J302 shares. Never flash it to a board with an EV2400 or BQStudio on J302 (board 1 during gauge work). Use `MONO_GAUGE=0` there.

How the bus data is used (`pack_bus.c` reads, `app_monolith.c` `applyGauge()` / `applyPorts()` maps; sources as in [`docs/app/firmware-interface.md`](../../../docs/app/firmware-interface.md)):

- **Gauge** (0x0B), read only: SBS every second, OperationStatus / SafetyStatus / GaugingStatus / DAStatus2 every 5 s, cycle count, design capacity, SOH, ManufacturingStatus and Lifetime Data blocks 1–5 every 60 s. Everything used is readable sealed. `GAUGE_FAULT` is set from boot until the first full read, and again if the gauge stops answering for 5 s.
- `remaining_dwh` = RemainingCapacity (mAh) × present pack voltage. `time_to_full_min` is to the active limit (`max_soc_pct`, or 100 % with `CHARGE_TO_100_ONCE`), not the gauge's time to 100 %.
- Cell temperatures are TS1–TS4 from DAStatus2. A reading outside −40…125 °C is an open or shorted thermistor and is reported as broken with its fault bit, so **board 2 (no thermistors) shows four cell-sensor faults and `SENSORS_DEGRADED`**. That's expected.
- `gauge_status` bit 7 (IT not learned): GaugingStatus QEN off, or the lifetime QMax-update count is 0. The sealed gauge has no direct "learned" flag.
- SBS `0x4F` SOH: the low byte is taken as % (TRM §14.41); check against BQStudio on hardware.
- **Ports** (0x20 = port 1, 0x21 = port 2), read only: Mode, Status, Power Status every second, plus the active contract when there is a PD contract. A controller that doesn't answer or isn't in `APP ` mode (no configuration loaded) shows as `FAULT`. Contract voltage and current come from the active PDO/RDO (sink) or the partner's RDO and our source PDO (source); without PD, 5 V and the Type-C current. `power_dw` is 0 until port power is measured.
- **Cable attach** on either port opens the 2 min pairing window (spec §6). The "plug and unplug 5 times in 15 s clears bonds" gesture isn't in yet.

## Build and flash

From Git Bash in `firmware/` (tool paths come from `tools.mak`, as for the other builds):

```bash
gmake -C ble monolith                  # builds ble/monolith/freertos/ticlang/monolith_ble.out
gmake -C ble monolith-flash            # flashes P0 over J301 with the target-power .ccxml
gmake -C ble monolith MONO_GAUGE=0     # stand-in build that never opens I2C
```

The flash target always uses `targets/p0_cc2340r53_xds110_target_power.ccxml` and UniFlash's DSLite (see `firmware/README.md` for why). The board's 3V3 must be up; the probe doesn't power it. Switching `MONO_GAUGE` rebuilds what depends on it (`mono_flags.stamp`).

On this PC, Windows Smart App Control has blocked DSLite from loading TI's probe driver (`tixds510cs_dap.dvr`, "An Application Control policy has blocked this file"), on and off since October and every time on 2026-12-20. If you see that, it's the PC, not the board.

### Board 2 check, 2026-12-20

Flashed over J301 (first time with `firmware/tools/cc23_first_flash.ps1 -Image ble/monolith/freertos/ticlang/monolith_ble.out`, since a blank module boots with debug closed; `gmake -C ble monolith-flash` after that). Read from a Windows PC with Python `bleak`: advertises as `Monolith`; services GAP, GATT with Service Changed `0x2A05`, DIS, Battery, Monolith (all ten characteristics); MTU 65; Status notified 5 times in 12 s.

| Record | Read | Meaning |
|---|---|---|
| Protocol Version | `01 01 00 01 00 02 cd 01` | protocol 1.1, fw 0.1.0, hw 2, build 461 |
| Status | 57 mV, cells 57/0/0/0 mV, SOC 0, flags `0x2208` | no cells on the gauge's BAT side; SENSORS_DEGRADED, PAIRING_WINDOW (no bonds), LOW_SOC; GAUGE_FAULT clear |
| Temperatures | cells 1–4 `0x7FFF`, gauge die 18.6 °C, fault mask `0x000F` | no thermistors fitted, as expected |
| Ports | both `FAULT` | port 1 controller in `PTCH` mode (no configuration loaded); port 2 doesn't answer at 0x21 |
| Gauge Health | FCC 145, design 4400 mAh, SOH 91 %, status `0xAB` | factory gauge data flash; FETs off, UNDERTEMP, CELL_UV, not learned |
| Pack Life | not recorded (LF_EN off) | factory gauge |

The first image crashed one second after boot: `applyGauge()` put a 212-byte snapshot on the BLEAppUtil task's 1 KB stack and the stack-overflow hook fired (found by halting the core: PC in `AssertHandler`, LR in `vApplicationStackOverflowHook`). Fixed by making the snapshot static and giving that task 1.5 KB.

## What it does

- **Advertising** (spec §2): flags + Battery Service `0x180F`; scan response with the complete name `Monolith` and the Monolith service UUID. TI's default advertising interval for now (spec's idle 1–1.25 s is a later power task).
- **GATT** (`monolith_gatt.c`): Battery Service, TI's Device Information Service, and the Monolith service with all ten characteristics including Debug Log (dev build). Service Changed (spec's OTA note) is left to TI's Generic Attribute service; check in nRF Connect that it lists 0x2A05.
- **Notifications** (`app_monolith.c`): Status on change at most 1/s and every 5 s as a heartbeat (the app gives up after 15 s), with Battery Level and Ports; Ports also on change; Temperatures on change at most every 5 s attached / 60 s idle, and at once on a fault change; each characteristic is sent once as soon as a phone subscribes. A value longer than MTU − 3 is cut to fit, so the heartbeat continues at the default MTU.
- **Reads** are answered from a copy the application task updates once a second, so they are never half-updated.
- **Settings** (spec §4.5): whole 8-byte record, every field range-checked, `0x80` and no change on a bad write; saved in flash (NV item `BLE_NVID_CUST_START`) with a CRC-16, defaults on a bad record. Writes need an encrypted link.
- **Commands** (spec §4.6): all nine answered within the same tick. `CHARGE_TO_100_ONCE`, `TRIP_MODE`, `CLEAR_BONDS` (erases after the link drops), `RESET_MCU` (300 ms after the result), `OPEN_PAIRING`, `CLEAR_SENSOR_FAULTS` and `IDENTIFY` (log line only: P0 has no LED) work. `ENTER_OTA` and `SHIP_MODE` check their argument and state as the spec says, then answer `REFUSED_STATE` with `detail` `0xFF00` = "not in this build".
- **Pairing** (spec §6): LE Secure Connections only, Just Works, bonding, up to 4 bonds. Pairing is accepted only while the window is open: no bonds yet, 2 min after `OPEN_PAIRING`, and (dev builds, `MONO_PAIRING_AFTER_BOOT`) 2 min after every reset, so a phone that lost its bond can pair again by resetting the board. A cable plugged into either port also opens it (`MONO_GAUGE=1`).
- **Idle drop** (spec §7): a link with no subscriptions for 60 s is dropped.
- **Pins**: the same safe states as `boards/p0.syscfg` (CHG_INH high, EN_5V1/2 low, 3V3_SLEEP high, IRQ_N input); log on UART0 TX DIO18 → J301 pin 6, 115200 8N1.
- **Board init**: SysConfig's LaunchPad external-flash shutdown is turned off. With the MHA package it bit-bangs DIO21 (3V3_SLEEP), DIO18, DIO16 and DIO15 at boot and then leaves DIO21 unconfigured. The NoRTOS P0 builds still have it.

Memory: about 195 KB flash of 500 KB, 55 KB RAM of 64 KB (40 KB of it the FreeRTOS heap). Task stacks: BLEAppUtil 1.5 KB (TI default 1 KB was too small), I2C bus task 1.5 KB.

## Checking it

1. **nRF Connect** (or LightBlue) on the phone: `Monolith` appears with the Battery Service. Connect, read Protocol Version (`DDE70101`): `01 01 00 01 00 02 xx xx` (protocol 1.1, firmware 0.1.0, hardware 2 = production, build number). Subscribe to Status (`DDE70102`): 36 bytes, every 5 s. Write Settings `5F 00 14 01 1E 00 00 00`: the phone pairs first. Write `3B 00 14 01 1E 00 00 00` (59 %): rejected with error `0x80`.
2. **The iPhone app**: it finds the pack, connects and shows the pack's values (stand-ins in a `MONO_GAUGE=0` build); Settings › Developer shows the raw records and the Debug Log.
3. **UART log** on J301 pin 6 (needs a 3.3 V USB-UART adapter's RX on pin 6, GND on pin 5). A `MONO_GAUGE=1` build logs `Gauge online: <mV>, <%>` within a few seconds, or `Gauge not answering (I2C status n)`, and `Port n PD controller: mode …` for a port controller that isn't running its configuration.
4. **Against a meter**: pack voltage at the supply terminals and the cell taps should match Status within the gauge's calibration. Don't attach BQStudio to check: it would share the bus with the CC2340.
