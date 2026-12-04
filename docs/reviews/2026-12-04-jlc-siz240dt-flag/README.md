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
| Lead to paddle pad | — | 0.20 mm (D1 side), 0.27 mm (SW side) | **0.05 mm** (D1 side), 0.12 mm (SW side) |

LCSC's own product page lists the package as "PowerPAIR-8(3.3x3.3)", which contradicts the 3.0 x 3.0 drawing JLC's
check uses. With the 3.0 mm drawing the lead ends sit 0.05 mm from the D1 paddle, which is what JLC's check reads as
"pins contact ground". With the real 3.3 mm part the leads sit fully on their pads, 0.20 mm or more from the paddles.

Rotation and offset are right: the CPL places them at 180 deg, and Logan's screenshot of JLC's preview shows pin 1 (red
dot) on pad 1 with the pin rows on the two small-pad rows. Position is the footprint origin, which is the package centre.
Our footprint was generated from doc 78115 (pad, paddle and gap sizes as drawn there, within ~0.02 mm).

![JLC library part vs real part on the board pads](siz240dt_jlc_vs_real.png)

**Recommended answer: option D**, with the reason, so it is on record. B has nothing to swap to (the part is the right
one, and no 40 V part in this package is stocked at LCSC), C would re-upload identical files, and A leaves four
pre-ordered parts that JLC won't ship, on 3x3 mm parts with two exposed paddles that are hard to fit by hand.

Figure: `fig_jlc_vs_real.py` (footprint .kicad_mod + JLC's EasyEDA mesh from `hardware/Production/3dmodels/source/`).
