# Monolith BLE firmware (P0, CC2340R5MODA)

The pack's Bluetooth firmware: the Monolith GATT from [`docs/app/ble-gatt-spec.md`](../../../docs/app/ble-gatt-spec.md) (protocol 1.1) on TI's BLE5-Stack, for the production P0 board. It is what the iPhone app on the `app` branch talks to.

Started from TI's `data_stream` example (LPF3 SDK 9.23, peripheral only). The TI files under `app/` and `common/` are kept close to the SDK's so SDK updates stay easy to merge. Our code is in `app/monolith/`.

## Status: bring-up stage 2 (stand-in data)

| Stage | What | State |
|---|---|---|
| 1 | BLE stack on P0's pins, advertising as `Monolith` | done (built, not yet flashed) |
| 2 | Full Monolith GATT table, pairing window, Settings in flash, Commands | done (built, not yet flashed) |
| 3 | Real data: gauge (SBS / MAC over I2C), TPS25751 port status, cable-attach pairing window | not started |

**The pack values are stand-ins** (`pack_model.c`, `MonoPack_init()`): 50 %, 14.8 V, 3.70 V per cell, idle, both ports detached. Cell temperature slots say "not fitted" (board 2 has no NTCs), the gauge die says 25.0 °C, and board slots 5–9 say "not fitted" (P0 has no TMP1075s since rev A8). Pack Life says "not recorded". Only `uptime_s` is real.

**This image never opens I2C**, so it can't collide with an EV2400 or BQStudio on J302. Stage 3 will, so stage-3 images must not go on a board with an adapter on its gauge bus.

## Build and flash

From Git Bash in `firmware/` (tool paths come from `tools.mak`, as for the other builds):

```bash
gmake -C ble monolith          # builds ble/monolith/freertos/ticlang/monolith_ble.out
gmake -C ble monolith-flash    # flashes P0 over J301 with the target-power .ccxml
```

The flash target always uses `targets/p0_cc2340r53_xds110_target_power.ccxml` and UniFlash's DSLite (see `firmware/README.md` for why). The board's 3V3 must be up; the probe doesn't power it.

## What it does

- **Advertising** (spec §2): flags + Battery Service `0x180F`; scan response with the complete name `Monolith` and the Monolith service UUID. TI's default advertising interval for now (spec's idle 1–1.25 s is a later power task).
- **GATT** (`monolith_gatt.c`): Battery Service, TI's Device Information Service, and the Monolith service with all ten characteristics including Debug Log (dev build). Service Changed (spec's OTA note) is left to TI's Generic Attribute service; check in nRF Connect that it lists 0x2A05.
- **Notifications** (`app_monolith.c`): Status on change at most 1/s and every 5 s as a heartbeat (the app gives up after 15 s), with Battery Level and Ports; Ports also on change; Temperatures on change at most every 5 s attached / 60 s idle, and at once on a fault change; each characteristic is sent once as soon as a phone subscribes. A value longer than MTU − 3 is cut to fit, so the heartbeat continues at the default MTU.
- **Reads** are answered from a copy the application task updates once a second, so they are never half-updated.
- **Settings** (spec §4.5): whole 8-byte record, every field range-checked, `0x80` and no change on a bad write; saved in flash (NV item `BLE_NVID_CUST_START`) with a CRC-16, defaults on a bad record. Writes need an encrypted link.
- **Commands** (spec §4.6): all nine answered within the same tick. `CHARGE_TO_100_ONCE`, `TRIP_MODE`, `CLEAR_BONDS` (erases after the link drops), `RESET_MCU` (300 ms after the result), `OPEN_PAIRING`, `CLEAR_SENSOR_FAULTS` and `IDENTIFY` (log line only: P0 has no LED) work. `ENTER_OTA` and `SHIP_MODE` check their argument and state as the spec says, then answer `REFUSED_STATE` with `detail` `0xFF00` = "not in this build".
- **Pairing** (spec §6): LE Secure Connections only, Just Works, bonding, up to 4 bonds. Pairing is accepted only while the window is open: no bonds yet, 2 min after `OPEN_PAIRING`, and (dev builds, `MONO_PAIRING_AFTER_BOOT`) 2 min after every reset, so a phone that lost its bond can pair again by resetting the board. The cable-attach window comes with stage 3.
- **Idle drop** (spec §7): a link with no subscriptions for 60 s is dropped.
- **Pins**: the same safe states as `boards/p0.syscfg` (CHG_INH high, EN_5V1/2 low, 3V3_SLEEP high, IRQ_N input); log on UART0 TX DIO18 → J301 pin 6, 115200 8N1.
- **Board init**: SysConfig's LaunchPad external-flash shutdown is turned off. With the MHA package it bit-bangs DIO21 (3V3_SLEEP), DIO18, DIO16 and DIO15 at boot and then leaves DIO21 unconfigured. The NoRTOS P0 builds still have it.

Memory: about 190 KB flash of 500 KB, 54 KB RAM of 64 KB (40 KB of it the FreeRTOS heap).

## Checking it

1. **nRF Connect** (or LightBlue) on the phone: `Monolith` appears with the Battery Service. Connect, read Protocol Version (`DDE70101`): `01 01 00 01 00 02 xx xx` (protocol 1.1, firmware 0.1.0, hardware 2 = production, build number). Subscribe to Status (`DDE70102`): 36 bytes, every 5 s. Write Settings `5F 00 14 01 1E 00 00 00`: the phone pairs first. Write `3B 00 14 01 1E 00 00 00` (59 %): rejected with error `0x80`.
2. **The iPhone app**: it finds the pack, connects and shows the stand-in values; Settings › Developer shows the raw records and the Debug Log.
3. **UART log** on J301 pin 6 (needs a 3.3 V USB-UART adapter's RX on pin 6, GND on pin 5).
