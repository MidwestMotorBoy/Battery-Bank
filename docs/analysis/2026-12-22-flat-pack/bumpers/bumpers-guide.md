# Bumpers and side strips (2026-12-29)

The soft outer parts of the flat pack. **You don't need them for the fit or water tests.** Print them for the real drop test, once the box fits and stays dry.

The file loads and slices in Bambu Studio 2.8, in about 2 h 30 min on an X1 Carbon. Nothing here has been printed yet.

| Part in `bumpers.3mf` | What it does | Weight |
|---|---|---|
| Top bumper | Goes round the lid. It grips under the rim, so it needs no glue | About 15 g |
| Bottom bumper | Goes round the floor. Needs glue | About 15 g |
| Two side strips | Protect the narrow sides between the bumpers. Need glue | About 6 g each |

The weights come from the slicer.

## Print
- **Material:** TPU 95A, dried first, for all of them. A softer one squashes flat too early.
- **Slabs and side strips:** 30 % gyroid, 1 wall, 1 closed layer at the top and bottom.
- **Bands and cushions:** 100 % fill with the zig-zag pattern. The default pattern left small holes. The honeycomb is drawn into the part, with walls one line thick (0.45 mm). Look in the sliced preview that these walls are there.
- These settings are stored per part in the file. Check them after loading.
- **Supports:** only the top bumper has them, because its front bar starts 7 mm above the plate. Leave supports off for the rest. Keep the type on "normal (auto)": tree supports crawl into the honeycomb.
- The bumpers print outer face down, the side strips standing up. Use a brim for the strips.

## Fit
1. Glue the bottom bumper on with a flexible glue that sticks to TPU and PETG. Keep it off the vent hole.
2. Glue the side strips onto the narrow sides, between the two bumpers.
3. Close the box, then stretch the top bumper over the lid. It should sit flat, with the ports and all six screws clear.

## Drop test
Use dummy cells of about the real weight (four 21700 cells weigh about 280 g together, the printed dummies are much lighter) and a spare, unpowered board. Never real cells for a first drop.

Then look at the lid's edge on the corner that landed, the edge of the seal groove, both cell holders and the web between the ports, and repeat the water test. On the top holder look round the two plug pockets, on the bottom holder round the front posts. In the simulations thin spots there crack, but nothing comes loose.
