# D: Precedents and unusual methods

## What others do
- **Power banks trap the board in plastic.** A 170 W pack uses a plastic frame between board and cells, mounting posts, white adhesive throughout and a mylar sheet inside the metal heat sink ([1](https://www.chargerlab.com/teardown-of-ecoflow-rapid-170w-25000mah-power-bank-ef-hb-002/)). A 30 W pack fixes cells and board in one frame, with potting ([2](https://chargerlab.com/teardown-of-cuktech-10000mah-30w-power-bank-pb100)). A 150 W pack does use screws ([3](https://chargerlab.com/teardown-of-cuktech-no-15-150w-20000mah-power-bank-pb200p)).
- **Tool packs** use a potted board ([4](https://www.sevarg.net/2020/01/18/makita-and-rayovac-battery-pack/)), or a boss on the cell holder with the whole holder on soft mounts ([5](https://patents.google.com/patent/JP2006114424A/en)). That patent uses screws and allows a fit or adhesive instead.
- **E-bike:** two teardowns show coated boards but not the mounting. **Drones:** nothing useful found.
- **Rules:** IEC 62133-2 cl. 5.2 asks for adequate clearance and creepage and for sound connections under foreseeable misuse (read in a test report, [6](https://hardkorr.com/cdn/shop/files/IEC62133-test-report-HKPBATL200C.pdf)). UL 2849 (e-bikes) asks for "reliable physical spacing to prevent inadvertent short circuits" ([7](https://law.resource.org/pub/us/cfr/ibr/inc/ul/ul.s2849.1.2022.pdf)). I could not read UL 2054 or IEC 62368-1. A maker guide suggests 0.2 mm barley paper ([8](https://zbotic.in/battery-insulation-fish-paper-and-barley-paper-guide/)).

## Rejected
| Method | Why |
|---|---|
| Nylon push rivet, RS 304-055 | Fits the slot (2.1 to 2.2 mm hole) but grips only 1.3 to 2.0 mm ([9](https://uk.rs-online.com/web/p/rivets/0304055)). Board plus 0.8 mm of holder is 2.4 mm. Does not lock z. |
| Larger rivet, Essentra 61PR100200 | Needs a 5.5 mm hole, 11 mm head ([10](https://www.digikey.com/en/products/detail/essentra-components/61PR100200/10298632)) |
| Hot melt | Applied at 180 to 230 C ([11](https://mouser.com/datasheet/2/773/TECHNOMELT_PA_6208_N_BLACK_E-EN-1761190.pdf)), beside cells. Craft grades creep near 60 C (judgement). |
| Heat staking | Hot tool within 0.5 mm of parts; destroyed on rework |
| Full potting, structural tape | No rework; tape cannot follow z and sits in the gel gap |
| Gap filler as the mount | Too soft and it creeps |

## Best: soft hats on nylon pegs, with a spring under the board
![section](soft_hats.png)

**How it works.** The holders grow four nylon pegs through the slots. A soft TPU hat pushes onto each peg and rests on the board. The closed cup stands 0.1 mm in front of the hats, so the board is trapped between holder pads and cup. Two TPU rings in the lower corner notches push the board up against the lid. The lid therefore sets z every time, with nothing to adjust or lock.

**Conductive parts:** none.

**Shorts.** Single fault (hat lost, peg broken): no metal is added, so none from the mount. Double fault: a loose board hitting a cell with a back solder joint. A 0.05 mm polyimide sheet on the cans outside the gel guards against that.

**Clash check (CAD).** Zero overlap with cells, parts, gel, cup or wires, and it slides into the cup freely. Hat to nearest part 0.43 mm (0.26 at 0.6 mm z shift; lower right 0.08 at the extreme). One spring ring touches the TS2 wire: route it 0.5 mm aside.

**Loads (all hand estimates, 330 N worst case; PA12 48 MPa tension, about 65 bending, [12](https://fathommfg.com/wp-content/uploads/pdf/FATHOM_MJF_PA_12_Datasheet.pdf))**
| Direction | Path | Stress | Margin |
|---|---|---|---|
| To front | 4 hats (35 mm² on board) to cup | 8 MPa in TPU, squeezes 0.4 mm | about 1 on TPU's 9 MPa tensile |
| To cells | holder pads, about 270 mm² | 1.2 MPa | large |
| Sideways, top | shoulders, 13 mm² | 13 MPa | 3.7 |
| Sideways, bottom | 2 pegs, then new cup pads | 82 MPa if pegs carry 165 N; 35 MPa at a 140 N drop | **0.8** / 1.9 |
| To lid | board edge on lid | 5 MPa | 9 |
| To cup floor | springs and 2 upper pegs (about 150 N), then holder shelf, 39 mm² | 8 MPa on shelf | 5 on shelf, **pegs under 1** |

The cells do not crush the board: the holder posts reach the wall at 0.15 mm, when the hats carry about 10 to 30 N each.

**z and float.** Upper pegs allow 0.3 mm each way, lower pegs 0.6. Springs: about 24 to 60 N nominal, 13 to 86 N over the 0.5 mm cell tolerance. A USB-C plug needs 5 to 20 N ([13](https://cjt.com/ps/USB_TYPE-C_SPEC_CJ-SPEC.pdf)).

**Assembly:** plug in two rings; lay the board on the pegs; solder; push on four hats; slide into the cup; close the lid. No tools, no curing.
**Rework:** pull the hats and lift the board off the gel.
**Print:** pegs 1.0 and 1.6 mm thick; support under pegs in PETG. Hat walls 1.0 mm or more. MJF TPU 88A has 20 % compression set ([14](https://www.protolabs.com/media/1022889/ultrasint-tpu01-datasheet.pdf)).
**Buy:** nothing. **Weight:** +0.6 g plastic, minus the screws.

**What could go wrong:** spring too weak at the low end; pegs snap in a hard drop; board rattles 0.1 mm if hats are short (make them 0.1 mm tight then); the core out of its cup is held by hat friction alone.

Scores: safety 10, strength 6, assembly 9, tolerance 8, rework 9.

## Runner-up: same pegs and hats, silicone instead of springs
Neutral-cure RTV such as CHT AS1701: lap shear 0.3 to 1.1 MPa by surface, copper-safe, 24 h for 3 mm, 7 days full ([15](https://conro.com/downloads/Manuals/CHT-AS1701-Black-Non-Corrosive-Adhesive-Sealant-TDS.PDF)). Put a thin film on the four pads (60 mm² each), set z with the lid, wait a day. At 0.3 MPa it holds about 70 N, so pegs and shelf still take drops. Nylon adhesion is not in the datasheet. It fills any gap and barely creeps. The board comes off with a nylon line. Keep the film on the pads, 3 mm from the gel. No conductive parts, same drop table except z.
Scores: safety 10, strength 7, assembly 5, tolerance 9, rework 5.

## Next
Bend-test printed pegs to 80 N, measure the port seal force, then run the bottom and side drops.

Files: `mount.py`, `check.py`, `draw.py`.
