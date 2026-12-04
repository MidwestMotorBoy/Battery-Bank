# JLC flag on Q401/Q402/Q501/Q502 (SiZ240DT), 2026-12-04

JLC held PCBA order SMT026112964161_Y219: "The selected components for Q401, Q402, Q501 and Q502 are undersized.
Contact between the pins and ground may cause a short circuit." Options offered: A leave off, B replacement part,
C cancel and re-upload, D proceed at own risk.

**Finding: the board and files are right; JLC's library drawing of the part is too small.**

| | Board footprint `Vishay_PowerPAIR_3x3S` | Real SiZ240DT-T1-GE3 | JLC library part for C3289403 |
|---|---|---|---|
| Source | Vishay land pattern doc 78115 (06-Aug-2020) | Vishay case outline doc 76654 | EasyEDA `POWERPAIR-8_L3.0-W3.0-P0.65-BL-EP` |
| Body | — | **3.30 x 3.30 mm** (D/E 3.20-3.40) | **3.0 x 3.0 mm** |
| Lead (L x b) | pads 0.62 / 0.59 x 0.44, x ±1.33 to ±1.95 | 0.32 x 0.40, at the body edge (±1.33 to ±1.65) | 0.32 x 0.40, ±1.18 to ±1.50 |
| Lead on pad | — | 0.32 mm (all of it), 0.30 mm toe beyond | 0.17 mm; 0.15 mm hangs inboard of the pad |
| Lead to paddle pad | — | 0.20 mm (pins 2-4 to D1, same net), **0.27 mm (GND pins 5-7 to SW)** | 0.05 mm (pins 2-4 to D1, same net), **0.12 mm (GND pins 5-7 to SW)** |

LCSC's own product page lists the package as "PowerPAIR-8(3.3x3.3)", which contradicts the 3.0 x 3.0 drawing JLC's
check uses. With the 3.0 mm drawing the GND leads (pins 5-7, S2 of the low-side FET) end 0.12 mm from the SW paddle
pad, which is what JLC's check reads as "pins contact ground" (the drain side is 0.05 mm, but pins 2-4 and that paddle
are both D1). With the real 3.3 mm part the leads sit fully on their pads, 0.27 mm from the SW paddle pad.

Rotation and offset are right: the CPL places them at 180 deg, and Logan's screenshot of JLC's preview shows pin 1 (red
dot) on pad 1 with the pin rows on the two small-pad rows. Position is the footprint origin, which is the package centre.
Our footprint was generated from doc 78115 (pad, paddle and gap sizes as drawn there, within ~0.02 mm).

![Our footprint over Vishay's land pattern page](siz240dt_footprint_vs_datasheet.png)

Our footprint (red) drawn on the land-pattern page of doc 78115 at the page's own scale (the 3.30 mm outline is 966 px
at 400 dpi). Every pad edge lands on the drawn line to within one line width, except the outer edge of pins 5-8: the
page draws those pads 0.62 wide (outer edge at 1.95 mm) but labels them 0.59, and ours follow the label (outer edge
1.92 mm), 0.03 mm shorter toe. Inner edges, paddles and pitch match.

![Device package over our footprint and the land pattern](siz240dt_package_on_footprint.png)

The device package itself (blue): the bottom view from Vishay's case outline (doc 76654, page 12 of the datasheet),
mirrored to top view and scaled to the land-pattern page (both drawings are to scale: 3.30 mm = 600 px and 966 px at
400 dpi). The body edge sits on the 3.30 mm lines, every lead lies inside its pad with the 0.30 mm toe outside the body,
and both paddles sit inside their paddle pads, pin-1 chamfer top-left.

![Real part and JLC's part on the board copper at Q401/Q402](siz240dt_on_board.png)

The real part is drawn from Vishay's case outline 76654 (nominal: leads L 0.32 x b 0.40; paddles E1 2.70 tall, 0.84 wide
on the pin 1-4 side and 0.91 on the pin 5-8 side, gaps K 0.25 / K1 0.35 / K2 0.32). Vishay's own 3D/ECAD model sits
behind an Ultra Librarian sign-in and licence, so it was not downloaded. JLC's part is their EasyEDA mesh.
Board copper from master's `Monolith.kicad_pcb` (`dump_board_q4.py` in Docker kicad/kicad:10.0, then `fig_on_board.py`).

![JLC library part vs real part on the board pads](siz240dt_jlc_vs_real.png)

**Recommended answer: option D**, with the reason, so it is on record. B has nothing to swap to (the part is the right
one, and no 40 V part in this package is stocked at LCSC), C would re-upload identical files, and A leaves four
pre-ordered parts that JLC won't ship, on 3x3 mm parts with two exposed paddles that are hard to fit by hand.

Figure: `fig_jlc_vs_real.py` (footprint .kicad_mod + JLC's EasyEDA mesh from `hardware/Production/3dmodels/source/`).
