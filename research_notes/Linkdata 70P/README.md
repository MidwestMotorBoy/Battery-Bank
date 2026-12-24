# Linkdata INR21700S-70P: design impact (adopted 2026-12-24)

Logan adopted this cell in place of the BAK N21700CX-65E on 2026-12-24, using published information only (no supplier contact, no NDA). The board doesn't change. The gauge chemistry work has to be repeated on the new cells.

## Sources

- **Sheet:** Linkdata's one-page product data sheet, posted with [Mooch's bench test](https://www.e-cigarette-forum.com/threads/bench-test-results-linkdata-70p-40a-60a-7000mah-21700.996042/) (2026-12-04). It is watermarked and undated, so it is linked here and not copied into this public repo. A longer drone datasheet exists; we don't have it.
- **Mooch 70P / Mooch 65E:** the same tester's results for the 70P (two cells) and for the [BAK 65E](https://www.e-cigarette-forum.com/threads/bench-test-results-bak-65e-%E2%80%9Cgrade%E2%80%9D-a04-25-4a-6350mah-21700.995812/) (two cells, 2026-11-08). Same method, so they compare directly.
- **Sellers** (read 2026-12-24): [CH-AmpX](https://ch-ampx.com/product/linkdata-inr21700s-70p-7000mah-21700-cell-40a-continuous-60a-with-80c-cutoff-170a-pulse-10s/) $19.78, in stock; [DIY500AMP](https://diy500amp.com/products/linkdata-70p-21700-lithium-ion-battery-cell) $22.95; [Becell](https://www.becellbattery.com/shop/linkdata-inr21700s-70p-7000mah-40a-battery/), wholesale, no price.

## The cell

| Item | Linkdata 70P | BAK 65E |
| --- | --- | --- |
| Capacity, rated / typical | 6860 / 7000 mAh | 6350 / 6500 mAh |
| Measured capacity | 7156, 7214 mAh | 6542, 6568 mAh (Mooch); 6577 mAh (our C/10 run on board 1) |
| Nominal voltage | **3.5 V and 24.5 Wh printed on the cells**; the one-page sheet says 3.6 V | 3.5 V |
| AC resistance, limit / measured | ≤ 5.5 / 4.97, 4.98 mΩ | ≤ 8 / 5.09, 5.36 mΩ |
| DC resistance, measured | 10.40, 10.72 mΩ (sheet: ≤ 18 mΩ, 10 s at 1C, 50 %) | 9.44, 11.44 mΩ |
| Charge | 4.20 V, 7 A standard, 14 A max, cell surface −10 to 60 °C. Mooch: 5 A or less in a pack | 3.175 A standard, 12.7 A max, 0 to 45 °C |
| Discharge | 2.5 V, 40 A (fan-cooled), cell surface −30 to 80 °C. Mooch: 30 A in still air | 2.5 V, 19.05 A, −20 to 60 °C |
| Size | Ø21.35 ± 0.15 × 70.8 ± 0.2 mm (largest measured 21.37 × 70.79) | 21.7 × 71.0 mm max (21.58 × 70.88) |
| Mass | 70.8 ± 1.5 g | ≤ 75 g (73.1 measured) |
| Cycle life | ≥ 60 % after 400 cycles at 7 A / 7 A | ≥ 80 % after 501 at 3.175 A / 6.35 A |

Not published: an absolute maximum charge voltage, a temperature-stepped charge table, and storage limits.

## 1. Flight limit

- As printed on the cells: 4 × 24.5 Wh = **98.0 Wh**. By rated capacity it is 96.0 Wh. Both are under the FAA's [100 Wh](https://www.faa.gov/hazmat/packsafe/lithium-batteries) limit.
- The one-page sheet shows a wrap printed 3.6 V / 25.2 Wh, which would make 100.8 Wh. **Buy cells printed 3.5 V / 24.5 Wh**, and keep a photo of the wrap.
- What a new pack really delivers down to 2.5 V per cell is close to 100 Wh (about 99 Wh integrated from the 1 A graph).
- The margin is 2 %, so don't raise the charge voltage or fit a larger cell.

## 2. Most of the extra energy sits below 3.0 V per cell

The gauge's production empty point (Term Voltage) was 12.0 V, which is 3.0 V per cell. The 70P holds more of its charge below that than the 65E does. Pack energy, integrated from points read off Mooch's graphs (`energy.py`; it matches his published 5 A figures to 0.5 %):

| Empty point | 70P at 1 A | 65E at 1 A | 70P at 5 A | 65E at 5 A |
| --- | --- | --- | --- | --- |
| 3.0 V per cell (before) | 83 Wh | 82 Wh | 77 Wh | 74 Wh |
| **2.8 V per cell (config now)** | 92 Wh | 87 Wh | 86 Wh | 82 Wh |
| 2.5 V per cell | 99 Wh | 92 Wh | | |

At the old setting the new cell adds only 1 to 3 Wh. Moving the empty point to 2.8 V per cell adds another 8 to 9 Wh, and it stays above the sheet's 2.5 V end voltage. The config now has Term Voltage 11,200 mV, CUV 2,600 mV and Shutdown Voltage 2,500 mV.

This was Claude's pick on 2026-12-24, not Logan's, and it hasn't been written to any gauge. To go back to 3.0 V per cell: 12,000 / 2,800 / 2,700 mV, which is gentler on the cells and leaves about 83 Wh at 1 A. No published test says how much cycle life the deeper empty point costs.

## 3. Short circuit at PACK_P

The 10-23 study used BAK's 8 mΩ limit and got about 400 A. Cells of both types really measure about 5 mΩ, so that study was low for the BAK cells too. Like for like, the 70P raises the short current by about 3 %, not by a quarter. `short_circuit.py` redoes the sum with the BSC007N04LS6's own thermal curve (Diagram 4) and gate curve (Diagram 7), which also closes the two graph checks left open on 10-23. Pack at 50 °C, SCD1 at 133 A and 61 µs, cells held at 4.2 V:

| Case | Current | Q102 rise | Q102 peak | F102 I²t |
| --- | --- | --- | --- | --- |
| 65E at its 8 mΩ limit | 411 A | 50 K | 100 °C | 25 A²s |
| 65E measured (5.2 mΩ) | 565 A | 73 K | 123 °C | 45 A²s |
| **70P measured (4.98 mΩ)** | **583 A** | **75 K** | **125 °C** | **47 A²s** |
| 70P measured, gauge detects at its 160 µs limit and Qgd is at maximum | 583 A | 94 K | 144 °C | 95 A²s |
| 70P lowest reading seen (4.46 mΩ), 6 mΩ for the rest of the loop | 679 A | 91 K | 141 °C | 63 A²s |
| 70P measured, and the gate driver is also at its slowest limit (300 µs fall) | 583 A | 175 K | 225 °C | 183 A²s |

- **Q101 / Q102: keep.** The FET limit is 175 °C. The heat comes from the turn-off, about 49 µs at up to 2.5 kW. The worst point, 292 A at 8.4 V, sits about on the 100 µs line of the safe operating area (25 °C case), and the turn-off lasts half that.
- **The last row fails**, and it does with the BAK cells too (219 °C). It stacks every gauge limit at once, so it is unlikely, but it can't be ruled out on paper. The P0 short test has to show the real gate fall time. If it is slow, the fix is the PNP turn-off circuit in `../protection-fets/options.md`, on a later board.
- **SCD1 delay:** 0 µs instead of 61 µs cuts F102's I²t from 47 to 28 A²s and Q102's rise by about 4 K. Still worth trying on P0; the config stays at 61 µs.
- **F102: keep.** Its datasheet does give a breaking rating: **50 A** at 36 V. It can't be relied on to break a 580 A short; the FETs do that job. This was already so with the BAK and FEB cells. A normal trip doesn't melt it: its curve needs about 270 A²s at 150 A, the fastest point shown. Its proven repeat pulse is 28 A²s (75 A for 5 ms), so many hard shorts could age it.
- **RS101 (1 mΩ): keep.** 47 mJ per trip.
- **Gauge sense pins:** a 583 A short puts 0.58 V across RS101, past the ±0.3 V limit on SRP / SRN. The 100 Ω series resistors hold the pin current to a few mA. It was 0.57 V with the BAK cells, so nothing changes.
- **Do the P0 short test on the welded pack.** The bench holders add about 25 to 30 mΩ per cell, which would hide most of the current.

The model assumes a 150 nH loop, 8 mΩ outside the cells and FETs, and a 15 µs detection time. None of these is measured.

## 4. Charging

- Keep 4.55 A (0.65C): under the 7 A standard rate and under Mooch's 5 A for cells in a pack.
- Keep the 0 to 45 °C ramp. The sheet's −10 to 60 °C has no current for each temperature, and DIY500AMP says not to charge below 0 °C without the maker's protocol.
- Keep COV at 4.25 V. The sheet's "special capacity" lines charge to 4.4 and 4.5 V at the cost of cycle life, so the 4.35 V second-level protector stays suitable.

## 5. Gauge

- `tools/gauge/config/monolith-p0.yaml`: capacity 7,000 mAh, energy 9,800 cWh, Qmax start 7,000 mAh, ChemID discharge 700 mA (C/10), learning discharge 1,400 mA (C/5), discharge backstop 8,000 mAh. The old 7,200 mAh backstop would have aborted a good run: one tested cell gave 7,214 mAh.
- **The 2026-12-20 ChemID run was on BAK cells.** Whatever TI answers is for the BAK cell. Don't program it for 70P packs. Look for the 70P in bqStudio's chemistry list first; if it isn't there, run B0 to B5 again on 70P cells in a new run folder.
- Board 1 still holds the BAK values, so apply the config with `--initial` once more before that run. Gauging was never enabled on it, so no learned values are lost.

## 6. Fit and heat

- Up to 0.5 mm smaller in diameter than the 65E's maximum, and 70.6 to 71.0 mm long. In the cup, a 1 mm EVA ring gives no preload under about 70.85 mm, so most of these cells need 1.5 mm. The flat pack's holders are being checked in the enclosure work.
- Heat: the thermal model uses 14 mΩ per cell; both cells measure about 10.5 mΩ, so it stays on the safe side. The 70P is about 3 % lighter than a measured 65E, so it warms slightly faster. No rerun needed for the cell change alone.

## 7. When the cells arrive

- Wrap printed 3.5 V / 24.5 Wh, all from one lot.
- No rust: one of Mooch's six cells was covered in light rust, and another tester had one too.
- AC resistance within 1 mΩ, voltage within 10 mV, and a capacity check: his two cells were 58 mAh apart.
- Diameter and length of every cell, for the holders and the foam.
