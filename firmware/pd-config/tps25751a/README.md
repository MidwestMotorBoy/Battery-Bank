# TPS25751A configuration bundle (P0, both ports)

Exported 2026-12-05 from TI's USBCPD Application Customization Tool v2.0.2 (desktop), device **TPS25751A**, base firmware **FB09.17.03**. P0 now fits the TPS25751A on U401 and U501 (same footprint, hand-soldered), because the TPS25751D was out of stock and JLC cancelled the preorder. The spec, BOM and bring-up docs still name the D and need updating.

## Files

| File | Use |
|---|---|
| `config_TPS25751A_FB091703_fullFlash.bin` / `.c` | Full EEPROM image (23,616 bytes): LowRegionStart pointer = 0x0800, HighRegionStart pointer = 0x4400, and the patch bundle in both regions. Write it once to a blank EEPROM. |
| `config_TPS25751A_FB091703_lowRegion.bin` / `.c` | Patch bundle only (6,208 bytes, header 0xACE0_0001). Loaded over I2Ct with PBMs/PBMc, and used for region updates. |
| `config_TPS25751A_FB091703_raw.json` | Tool settings file. Re-import it with "Include Advanced Configuration data" ticked to change the configuration. |
| `config_TPS25751A_FB091703_vif.xml` | USB-IF Vendor Info File. |

The loading and EEPROM update method is in [`docs/firmware/tps25751-eeprom-programming.md`](../../../docs/firmware/tps25751-eeprom-programming.md). The C arrays are byte-for-byte the same as the `.bin` files.

## What is configured (checked in the binary)

- Dual-role with a battery charger, 100 W source and 100 W sink. Source PDOs are 5, 9 and 15 V at 3 A, 20 V at 5 A, plus SPR AVS. No USB data, no BC1.2, no liquid detection, TI VID, PID 0.
- Charger BQ25756 at I2C 0x6B. I2C Controller Config Target Address 1 = 0x6B: all the charger's I2C events use target index 1. The tool does not set this when the BQ25756 is picked directly, so check it after any re-export.
- INDPM 0 % over the contract current, VINDPM 10 % under the contract voltage.
- BQ25756 start-up writes: VFB_REG 0x0F (1.534 V; the bring-up doc's target code for 16.80–16.82 V), ICHG_REG 3.25 A (0x0104), ITERM 0.3 A, IPRECHG 0.5 A, REG0x15 = 0x0D (watchdog off, 12 h safety timer).
- IO Config: GPIO3 = fault_input_event_port1 (33, TPD6S300 FLT, interrupt enabled). GPIO6 = output, initial value high (DRV9_OFF, 9 V gate drive off). All other GPIOs are inputs with no event, pull or ADC (they are tied to GND).

## Not in the bundle: MCU firmware writes these at boot (I2Cw passthrough)

The questionnaire has no setting for these, and they would need hand-written entries in the developer-mode I2C event table. The chip defaults are safe for bring-up: the charger takes the lower of ICHG_REG 3.25 A and the 11.8 kΩ pin cap, JEITA only lowers the current, and the gauge backstops reverse current.

| BQ25756 register | Value | Sets |
|---|---|---|
| REG0x18 Pin Control | 0x50 | EN_ICHG_PIN 0 (needed to go above the 4.07–4.45 A pin cap), EN_ILIM_HIZ_PIN 1, DIS_STAT_PINS 1 |
| REG0x1C TS Region Behavior | 0x55 | EN_JEITA 0, other fields at their reset values |
| REG0x62 Reverse Discharge Current | 0x82 | IBAT_REV 10 A, EN_CONV_FAST_TRANSIENT 1 |

TI's charger events write REG0x17 with EN_CHG_BIT_RESET_BEHAVIOR = 1. This has no effect while the watchdog is off.

## Desktop tool note

TI's desktop tool v2.0.2 opens to a blank window on Windows: its bundled Node 22 won't spawn the TI Cloud Agent's `.bat`. On Logan's PC the "USBCPD Tool (fixed)" shortcut works around it with a spawn preload, in `C:\Users\Logan\guicomposer\USBCPD_fix`.
