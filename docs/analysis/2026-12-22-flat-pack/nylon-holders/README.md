# The two nylon holders of the flat pack (fallback only)

**Don't order these.** Since the evening of 28 December 2026 the holders are PETG, printed on the H3C. They stayed in one piece in the simulated 1 m drops. Keep these files only in case the PETG ones break in real life. They also belong to an older lid with holes for hard clips, so they need new files before an order.

For a print service, one of each per pack:

| File | Size | Weight |
|---|---|---|
| `top_holder_with_clips_PA12.stl` | 29.0 x 89.9 x 42.7 mm | 6.6 g |
| `bottom_holder_PA12.stl` | 29.0 x 89.9 x 28.3 mm | 3.9 g |

- **Order them after the printed dry-run core fits.** It has the same bores and slots, so a change shows up there for the price of some PETG.
- **Units** are millimetres. **Material:** PA12, powder-bed (MJF or SLS). No carbon or glass filling: carbon can conduct, and these parts touch the cells.
- The top holder has the two snap clips in one piece. Their thin legs have 0.5 mm of room all round, the least a powder-bed service asks for between surfaces of one part. **When the part arrives, blow the powder out of these two slots and check that both legs spring back when you push them about 0.5 mm toward the thick leg.** If one is stuck, don't build with it.
- Some spots are 0.5 to 0.6 mm thin, so the service may flag thin walls. They carry no load.
- Expect about 0.3 mm of error either way. The small ribs that hold the board are meant to be shaved with a knife if it sits too tight.

Made by `concepts/export_nylon.py`. Checks: `concepts/nylonchk.py` (clashes, way in, narrow gaps) and `concepts/beamfe.py` (how far the bar behind the ports bows). Simulated drops of this version (84753bd) are in `drop-benchmark-plan.md`.
