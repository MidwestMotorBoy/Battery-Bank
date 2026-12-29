# Drop benchmark: today's pack against the flat pack (2026-12-22)

Goal: a fair ranking of the two designs, and the weak spots of each. No result has been checked against a real drop yet, so the absolute numbers are only estimates.

## What stays the same in both models
- Solver: OpenCourant, full 3D explicit, on Logan's PC. Same version, material data, damping, contact settings, friction, mesh sizes and floor.
- Board: the current script-built board, with the same part models. The board file is not edited.
- Mass: each pack keeps its own real mass. Don't equalise it.
- Drop: 1 m onto a rigid floor, 4.43 m/s, run past the rebound peak.
- Peaks: the same filter for both, with the filter named next to each number.

## Geometry
- Today's pack: current master. Run 9 from 2026-11-11 is out of date, because the board, the USB-C bores, the cap posts and the board columns have changed since. Run it again.
- Flat pack: this commit. `python3 concepts/export_parts.py OUTDIR` writes every part at its assembled place.

## Runs
| Set | Runs |
|---|---|
| A. Both in MJF PA12 | Back face, board face, narrow side, port end, port-end corner. 5 drops x 2 packs |
| B. Flat pack in printed PETG | The worst two or three drops from A. 38 MPa tensile along the layers, less across them. State the value used |
| C. Finer mesh | One drop per pack, the one with the closest result |

Start with one drop per pack and check before the long batch:
1. Hourglass energy and added mass under about 5 %.
2. Total energy stays level, and the momentum change fits 4.43 m/s plus the rebound.
3. No initial overlap between parts, and the core rests where it should.

## What to compare
- Peak g of the cells and of the board
- Board strain, and strain near the USB-C ports
- Smallest gap from board parts to the wall and to the cells
- Force on each cell
- Plastic strain in the cup, lid, ribs and screw ears
- Force in each screw
- How far the lid lifts at the seal line, over time
- For the flat pack: sideways movement of the ports against the lid, and force on the two pins
- Bumper crush, and floor force

A difference smaller than the change seen in set C counts as a tie.

## Checking the model against reality
Drop a print with dummy cells of the right weight and a small accelerometer, from 0.3 m and then 1 m, onto the same faces. Compare peak g and pulse length with the model. Until that is done, use the numbers for ranking only.

## Result 1: 1 m onto the back face, PA12 (2026-12-23, simulated)
Flat pack at f52082a. In the model only, the holders' thin walls were trimmed (fixed in the parts at aced010) and the gap round the top bumper was evened out.

| | Today's pack | Flat pack (f52082a) |
|---|---|---|
| Peak force on the floor | 6.3 kN | 3.1 kN |
| Peak g, cells | 1,540-1,670 | 730-760 |
| Peak g, board, drop direction only | 1,770 | 720 |
| Peak g, board, all directions | 1,774 | about 1,305 at 1.33 ms, thrown along its length when the lower end slaps down |
| Board strain, worst 1 % at impact | 3,130 microstrain | 3,750 microstrain |
| Board parts that hit the cup | C534 and C531 just reach the wall | C421, C556 (rib feet), L201 (front wall) |
| Lid lift at the rim, peak | not compared | 0.63-0.74 mm for a moment, rim lips not modelled |

Both boards bend past the 1,000-2,000 microstrain used here as the limit for ceramic capacitors. Parts can pass through walls in the model, so it shows that they hit, not how hard, and the flat pack's numbers after the first hit are rough. No finer-mesh check yet, and no real drop to compare with.

### Changes made after it (not simulated yet)
- Rib feet cut back beside C421 and C556: 0.7 mm of room to 1.9 mm, over z 40.4-50.6.
- 0.6 mm pockets in the front wall at L201, L401 and L501.
- Channel for the board's long edges (`lands()`), 0.6 mm away from the board. The cans reach the ribs after about 0.55 mm, so the cells don't push on the board. The front land runs full length only on the -y side, because the radio module fills the other edge.
- Ribs start at z 5.6 instead of 14, so the bottom holder's end of the cells is cradled too.
- The bottom bumper has the port end's outline (it was 2.5 mm shallower on the back and 1.9 mm on the narrow sides). Print the band at about 30 % fill, like the slab.
- Lid lift left as it is until the level bumpers have been simulated.

Checked: no clashes, core slides in, no wall under 0.4 mm. With the board pushed 1.8 mm toward the cells, or 1.2 mm toward the front, no part touches the cup (the lands stop it before that). `drop-fixes.png` shows the sections (`concepts/secfix.py`).

## Result 2: flat pack ede752e, 1 m onto the back (2026-12-23, simulated, PA12)
| | Today's pack | f52082a | ede752e |
|---|---|---|---|
| Peak force on the floor | 6.3 kN | 3.1 kN | 3.4 kN |
| Peak g, cells | 1,560-1,680 | 740-760 | 830-930 |
| Peak g, board, all directions | 1,770 | 1,300 | 1,400 |
| Board strain, worst 1 %, whole run | 3,130 | 3,930 | 4,590 microstrain |
| Board parts that hit the cup | C531, C534 just reach the wall | C421, C556, L201 | none (C544, C424 within 0.05-0.1 mm of the front wall) |
| Lid opening at the rim | not compared | 0.6-0.7 mm | 0.4-0.5 mm |

What went wrong: the two bumpers stick out the same but aren't equally stiff. The port end sank 0.75 mm, the bottom end 3.5 mm, so the pack still tipped. The replay data also shows the bottom of the core moving about 2 mm in the cup in the f52082a run, while the new lands stopped the board's edges at 0.6 mm (about 420 N), which bent the board.

### Changes for the next version (not simulated yet)
- Honeycomb cushions on the flat of the back at both ends, same 9.9 mm height: 24 % fill at the port end, 26 % at the bottom (`back()`). Corners and narrow sides stay solid, now also at the bottom end. The end slabs sit 1.5 mm behind the cushions.
- `concepts/tilt.py`: rigid pack on two bumpers. It gives 0.72 and 3.26 mm for ede752e, against 0.75 and 3.5 mm in the 3D run. For the next version it gives about 1.7 and 2.2 mm, and roughly 80 % less tipping.
- Board-edge lands moved back to 1.6 mm behind and 1.2 mm in front, so they only act as a last stop.
- The wall in front of the board steps out 0.5 mm between the cushions. Overall size is unchanged.
- 2026-12-23: the five lid screw posts now lean back until they are fully inside the wall (they ended in a flat 1.7 mm stub) and have a 2 mm fillet where they meet it. +0.2 g; holes, screws and seal unchanged.
- Trade-off: with the honeycomb, an edge drop on the back corner, tilted 20 deg toward the port end, soaks up less before the hard part lands (about 50 % by eardrop.py, 58 % with a narrower honeycomb).

## Result 3: flat pack ede752e, 1 m onto the board side (2026-12-23, simulated, PA12)
Floor force 2.4 kN, cells 625-730 g, board 704 g, lands level (ends sink 2.98 and 3.17 mm), lid opens 0.2 mm. But the board bends more than in any other run: worst 1 % 7,080 microstrain, single peak 13,570 beside the J501 port, and eight parts (C444, L401, C434, C431, C423, C420, C424, C427) go up to 1.45 mm past the front wall.

Cause: the cells travel further than the cup, by 0.93 mm at the port end and 1.39 mm at the other end (0.55 mm of that is play, the rest is the ribs flexing). The holders ride along and push the middle of the board. Peak forces: rib cradles 645 N, bottom of the ribs 175 N, top holder on the board 414 N, front lands on the board's edges 286 N. The middle of the board moves 2.17 mm further than the front wall.

### Changes (not simulated yet)
- `posts()`: the top holder's two shoulders grow into posts, 4 mm wide and 7.5 mm tall, that end 0.15 mm from the front wall, right behind the rim and the board-face cushion. The holder then pushes on the cup there, and not on the board.
- The boss under each post sits 0.15 mm from the two cans beside it (was 0.3), so the cans push straight into it.
- `seat()`: the bottom 8 mm of the rib cradles sit 0.15 mm from the cans (was 0.4), fading out by 16 mm. Only the cans' bottom ends reach that zone, in the last few mm of sliding in.
- The core still has 0.5 mm of room behind it, so tight parts push it back and don't jam it.
- +0.4 g, 422.7 g in total. Same outside size.

## Result 4: flat pack 85e31c7, 1 m onto the back (2026-12-23, simulated, PA12)
| | Today's pack | ede752e | 85e31c7 |
|---|---|---|---|
| Peak force on the floor | 6.3 kN | 3.4 kN | 4.1 kN |
| Peak g, cells | 1,560-1,680 | 830-930 | 1,018-1,200 |
| Peak g, board, all directions | 1,770 | 1,401 | 1,662 |
| Board strain, worst 1 % / single peak | 3,130 / 4,250 | 4,590 / 7,000 | 3,151 / 3,511 microstrain |
| Sink, port end / other end | not compared | 0.75 / 3.53 mm | 1.75 / 1.45 mm |
| Lid opening, p99 / max | not compared | 0.37 / 0.47 mm | 0.21 / 0.25 mm |

It lands nearly level and nothing on the board hits (closest: C421 0.31, C556 0.32, L201 0.47 mm). But it stops in 1.75 mm, so the jolt went up. The board now bends because its middle sags about 0.6 mm toward the cells.

### Change (not simulated yet)
- The two back cushions stand 2 mm further out (`BEX`), at 21 % fill. `cw2.py` (the tilt model) gives 4.4 kN for 85e31c7, against 4.1 in the 3D run, and about 2.1 to 2.5 kN with the new cushions.
- eardrop.py: an edge drop on the back corner, tilted 20 deg, now soaks up about 70 % before a hard part lands (was 48 %).
- 47.9 mm thick (was 45.9), 423.0 g (+0.3 g).

## Result 5: flat pack 2577626, 1 m onto the board side (2026-12-23, simulated, PA12)
| | ede752e | 2577626 |
|---|---|---|
| Peak force on the floor | 2.4 kN | 2.5 kN |
| Peak g, cells / board | 625-730 / 704 | 662-717 / 979 |
| Board strain, worst 1 % / single peak | 7,080 / 13,570 | 4,082 / 6,201 microstrain |
| Parts reaching the front wall (recounted) | 20 | 15 |
| Holders pushing on the board | 698 N | 325 N |
| Posts on the front wall | none | 755 N |
| Lid opening, p99 / max | 0.16 / 0.23 mm | 0.12 / 0.17 mm |

The posts work, but parts still hit at z 40-58: the board moves 1.5-1.85 mm past the cup and the front wall bends 0.45-0.63 mm toward it, about 2.2 mm in total, with 1.79 mm of room (1.49 at L401 and L501). The bottom end has no posts and moves the most.

### Changes for the next version (not simulated yet)
- `posts_b()`: the bottom holder gets two posts, 3 mm wide and 6.5 mm tall, that pass through the notches in the board's lower corners and end 0.15 mm from the front wall.
- `PANEL` 1.6 (was 0.5): the wall in front of the board steps out 1.1 mm more. Room in front is now 2.9 mm (2.6 at L401 and L501) against the 2.2 mm that was used. It stays 5.5 mm behind the board-face cushions, so the outside size is the same, and the step should stiffen the wall.
- Front lands at 2.3 mm (were 1.2): they held the board's edges with 141 N.
- 423.6 g (+0.6 g).

## Check of the board and screws in the model (2026-12-23)
Logan asked for the board stiffness and the screws to be checked. Both were wrong in Results 1 to 5, so treat every board strain above as provisional.

| | In the runs above | Corrected |
|---|---|---|
| Board | One uniform 1.6 mm sheet, E 22 GPa, D 7,650 N mm | Layered shell with the board's six copper layers (outer 70 um, inner 17.5 um, coverage 53 to 81 % read from the board file), D 11,780 N mm on a test strip against 12,100 in theory |
| Copper | Not modelled | 85 GPa and 200 MPa yield, both scaled by coverage. Assumed, not measured. Dielectric 22.5 GPa (published FR-4: 24 lengthwise, 21 crosswise) |
| Flat pack screws | Holder pads glued to the board, no play, can't lift or let go | One spring screw each: 100 N preload (assumed, aged), pulls only, free to rock, play +-0.4 mm across, +-0.15 mm along the cells for the upper pair and +-0.65 mm for the lower pair |
| Today's board mount | Posts, rails and spacers, push-only contact | Unchanged, it was right |

With the same copper values but 70 to 117 GPa for the copper and 21 to 24 GPa for the laminate, D runs from about 10,700 to 15,000 N mm, so the board was 1.4 to 1.9 times too soft in bending.

In three of the five flat pack runs, 57 to 95 % of the worst 1 % of strain sat within 2.5 mm of a glued screw. From now on the strain is also reported without the 4 mm around each screw, and under each ceramic capacitor.

New run order on the corrected model: 6b549bf board side, 6b549bf back, today's pack back, then narrow side, port end and corner for both packs, then today's pack board side.

### Small screw test (2026-12-23, simulated)
One holder and the board, 100 N per screw: preload holds (80 to 131 N before impact), the board slides at about 80 to 100 N and stops at the real play, and 1,000 N of pull lifts it less than 0.01 mm. The 0.95 mm of PA12 under each nut gives way early: 0.01 to 0.02 mm at 100 N, up to 0.12 mm at 200 N and still growing, so 300 N could not be run. That model has no stiff nut, so it is a little pessimistic.

Looking at that joint in CAD showed a worse problem: a standard 1.6 mm M2 nut in the old pocket overlaps the cell behind it by up to 0.4 mm. The nuts were never drawn, so the clash check missed it. The fix (`nuts()`, `screws()`, `nutlands()` in flat2.py):
- Thin nut, 4 x 4 x 1.2 mm (DIN 562), M2 x 4 screw, 0.3 mm washer (DIN 433). Nut to the largest cell: 0.17 mm.
- 0.8 mm of plastic under the nut (two 0.4 mm lines), and a square nut, which bears on about 30 % more area than a hex one.
- Lands above and below each nut that the middle cells reach after 0.05 mm, so the holder takes the cell's load and not the nut.
- Tighten lightly: about 0.05 N m, which is roughly 100 N.

## All-plastic board mount (2026-12-23), replaces the screws and nuts
Logan saw the metal screws next to the cells as a short-circuit risk and asked for a group of agents to work on it. That was right, and not only because of the cells: an M2 head at y -8.6, z 14 sits on solder mask over both PACK_P and GND, and the two upper heads sit over VBUS and GND. Five agents worked on separate angles, two more attacked the combined design. All said: no metal.

| Option | Result |
|---|---|
| **Pegs through the slots, soft caps, box closes it in** | Chosen. No metal, no tools, support right at the slots |
| Printed keys and hooks at the four corners | Works, but the board bends about twice as much, or more, in a simple plate model |
| Glass-filled nylon M2 screws | No metal, but hard to buy, nuts must be sanded, snap at about 0.1 N m |
| Steel screws boxed in by plastic | Needs 2.8 mm behind the board, there is 2.2 |
| Silicone, hot melt, heat staking, push rivets | Too short, weak when warm, or can't be reworked |

Built that way first (up to 6ec7561, picture: `board-mount.png`): 4 pegs, 4 caps, 2 dots, 2 shims, all loose. In the plate model (330 N outward, compare only): four screws 1,550 microstrain at C431 / C434, caps alone 3,425, caps and dots 750.

**Fewer parts (2026-12-23, evening).** Logan doesn't want added parts, so the 12 loose pieces are now 4. Geometry in `concepts/mount.py`:
- Four soft TPU buttons replace the pegs and caps. They push in from the front, through the board's slots, and grip behind the holder's 0.8 mm plate. The head is the old cap, without its bore. Nothing has to be fitted before the welding any more.
- Two soft columns on the floor pad replace the shims. They push the board up against the lid with about 11 N each (5 to 17 N over +-0.35 mm, E 26 MPa), and the shelf stops the board after 0.35 mm if a plug is pushed hard. The lid sets the height by itself. Same idea as the posts in PR #81.
- The two dots print with the cup, no glue.
- Round, wider dots (2026-12-23, 9 PM): the tips were flat, 2.4 mm wide and 0.2 mm short of the inductors. They are now part of a 4 mm ball on a 4.4 mm post and touch L401 / L501 with 0.1 mm of light squeeze. Plate model, 330 N outward: C431 / C434 fall from 1,020 to 650 microstrain with the core centred and from 650 to 290 with the core against the front wall, board travel from 0.64 to 0.47 mm and 0.31 to 0.15 mm. With the dot 0.2 mm too short 590, too long 510. Still force on each inductor over print scatter: 3 N typical, under 33 N for 99.9 % (E 34 MPa).
- The lower guides end at z 8.65. Before, a low board would have sat on them, so the thinnest shims could not have worked.
- `mountmc.py`: 96 % of builds fit on stock print settings (was 88), tuned over 99, nylon service 96.
- Compared with screws and glue in `mount-study/glue-compare/`. Buttons stay; real check is the board-side drop.
- Lower guides (2026-12-23, 10 PM): the push tests showed them yielding in a sideways push. The room for the soft column left only 0.6 mm of plastic behind the guide. The columns sit 0.6 mm further out now, so it is 1.2 mm.
- Not simulated: the buttons are softer sideways than the pegs, so the shoulders and guides must take the side load alone.

Other shorts the study found, worst first, that the mount doesn't fix (nothing stops these: they bypass the FETs and the fuse):
1. Nickel strip on a + end against its own can edge: insulating rings. The flat pack notes didn't mention them.
2. Neighbouring cans: 0.5 mm apart, but each can move 0.3 mm: the holders now carry strips in the valleys, 0.1 mm from each can, so two cans stop 0.26 to 0.28 mm apart in the model (cans from 21.55 to 21.85 mm). Before, the plastic let them touch. No paper or pads: Logan wants no added parts (2026-12-23).
3. The 4P wire in the wrong thermistor hole shorts all four cells: check against the hole map, PACK- first, PACK+ last.
4. Wire ends on the back: a 0.8 mm printed wall on the holders now stands between every joint and the cells, with 1.25 mm left for the wire ends. Tall back parts (C456 0.93 mm, C521 0.97 mm from a can): two layers of Kapton tape on the cells.

Not simulated yet. To check in the drop: gap at C456 / C521 and the PACK+ joint to the cans, strain at C431 / C434, wall travel against the 2 mm of peg room, stress in the lower guides.

## Result 6: flat pack 47f599d, 1 m onto the back face (2026-12-23, simulated, PA12, old board model)
| | Today | 85e31c7 | 47f599d |
|---|---|---|---|
| Peak force on the floor | 6.3 kN | 4.1 kN | 2.0 kN |
| Peak g, cells | 1,560-1,680 | 1,018-1,200 | 631-650 |
| Peak g, board | 1,770 | 1,662 | 1,093 |
| Board strain, worst 1 % / single peak | 3,130 / 4,250 | 3,151 / 3,511 | 2,526 / 2,682 microstrain |
| Ceramics above 1,000 / 2,000 / 3,000 microstrain, of 111 | 111 / 46 / 4 | 102 / 34 / 12 | 68 / 15 / 0 |
| Lid opening, worst 1 % / peak | - | 0.21 / 0.25 mm | 0.17 / 0.21 mm |

Lands level (2.62 and 2.52 mm of sink) and nothing hits. Closest to a cell: C421 0.35, C556 0.36, C456 0.45, C521 0.49 mm. The board's middle sags 0.44 mm. This run still has the soft board and the glued screws, so use the strains for comparing only.

### Mount push test (af0f01e, small model, 330 N on the board, 2026-12-23)
- Outward: caps 62 to 78 N each, dots 66 N each, board moves 0.4 to 0.7 mm, wall to peg tip 1.73 mm at least, no damage.
- Sideways: board moves 0.7 to 0.8 mm. Shoulders and guides carry 249 N, but the lower guides yield (32 % plastic strain at worst) and the pegs take 104 N. The holders are cut out in this test, without the cells and cup ribs beside them, so it reads too soft.
- Fix: the guides are 4.4 mm tall instead of 3.2, and each lower post now leans on the cup's rib after 0.2 mm, so a side hit goes into the cup.
- Repeat with the new lower guides (51e45a3): the new block carries 100 N and the loaded lower guide bends 0.32 mm instead of 0.72. At the port end the shoulder still bends 0.48 mm, more than the pegs' 0.3 mm play, so the pegs take 84 N.
- Second fix: the upper shoulders now also lean on the cup's wall after 0.2 mm, over about 22 mm2 per side at 0.3 mm of travel.
- Repeat with 3a152bb: the port end moves 0.53 mm instead of 0.72 and the shoulder bends 0.12 mm instead of 0.48. Part of that gain comes from the test itself, because more of the holder was kept and held at its cut edge. The new block carried only 4 N, so it is not proven. The narrow-side drop is the real check.

## Result 7: today's pack onto its back, corrected board (2026-12-23)

Same drop as Result 1, only the board model changed (real copper layers instead of one soft plate). Simulated, 1 m, PA12. This is the baseline for the new design.

| | Old board model | Corrected board |
|---|---|---|
| Force on the floor, kN | 6.3 | 6.4 |
| Cells, peak g | 1,560 to 1,680 | 1,576 to 1,697 |
| Board, peak g | 1,770 | 1,730 |
| Board strain, max / worst 1 %, µε | 4,248 / 3,132 | 3,699 / 2,493 |
| Ceramics above 1,000 / 2,000 / 3,000 µε, of 111 | 111 / 46 / 4 | 110 / 12 / 0 |

- Worst ceramics: C549 2,848, C431 2,741, C520 2,592, C434 2,556 µε.
- Nothing hits. Tightest on the rebound: L201 0.10, C534 0.15, C423 and C424 0.17 mm.
- Flat pack strains from the old board model must not be compared with this column. They need their own rerun.
- Energy balance 14 %, added mass 0.84 %.
- Solver speed: single precision takes 0.68 of the time. A 0.13 µs step adds too much mass, so it stays at 0.10 µs. A repeat of this drop in single precision has to match before the other drops use it.

## Print tolerances of the plastic mount (2026-12-23, `concepts/mountmc.py`)
Random scatter of print, board and cell sizes, using owners' numbers for Bambu's H2 printers (none exist for the H3C yet). Share of builds where everything fits without sanding:

| | 3a152bb | New |
|---|---|---|
| H3C, stock settings | 27 % | 88 % |
| H3C, tuned with one test print | 99 % | 99 % |
| Nylon from a service | 83 % | 95 % |

Tight spots were the peg feet in their pockets (0.1 mm of room, now 0.2) and the core sliding into the cup (side blocks 0.2, now 0.3; lower cell seats 0.15, now 0.25). The pegs also got slimmer (1.8 mm), so the board still meets the shoulders and guides first.
Cost: in a side hit the core moves 0.1 mm further before the cup catches it.

## Faster solver settings: not used (2026-12-23)
Today's pack onto its back again in single precision: floor force, cell and board jolt within 0.3 %, worst 1 % strain within 0.4 %, gaps within 0.03 mm. C434, one of the parts we watch most, came out 5.6 % higher (2,700 against 2,556 µε), and the limit set beforehand was 5 %. So all drops stay in double precision. It costs about five hours overnight. It also shows that a single part's strain is only good to about 5 %.

## Flat pack 3a152bb, 1 m onto the board side (2026-12-23, simulated, PA12, corrected board, pegs and caps)
| | 2577626 (old board model, glued screws) | 3a152bb |
|---|---|---|
| Peak force on the floor | 2.5 kN | 2.7 kN |
| Peak g, cells / board | 662-717 / 979 | 668-800 / 731 |
| Board strain, worst 1 % / single peak | 4,082 / 6,201 | 1,569 / 2,198 microstrain |
| Same without 4 mm round the slots | 3,657 / 5,322 | 1,013 / 1,687 microstrain |
| Ceramics above 1,000 / 2,000 microstrain, of 111 | 111 / 78 | 0 / 0 (worst C111 900) |
| C431 / C434 | 3,752 / 3,952 | 690 / 650 microstrain |
| Parts reaching the front wall | 15 | 0 |
| Lid opening, worst 1 % / peak | 0.12 / 0.17 mm | 0.13 / 0.16 mm |

Everything changed between the two columns counts, the board model too, so the gain is not from the mount alone. Mount: caps 119 N upper and 95 N lower at most, dots 35 N each, wall never reaches a peg, ports move -0.03 to +0.26 mm.

Found, and what was done:
- The two middle cells hit each other at 1.33 ms with 980 N. 3a152bb had no strips between the cells; 7f80a74 has them, next drop.
  Cause: the cells press forward into round supports that hold each middle cell more on its outer flank, so each is wedged inward with about 95 N (top holder +63 -49, cup rib seats +46, bottom holder +44 -10 N, outer cells 0). The bottom end holds least. Hand estimate for the strips: at a 0.1 mm gap the two cells close at about 0.4 m/s, 11 mJ, so roughly 600 N over four strips of about 7.5 mm2, 20 MPa, under half of what PA12 takes. Check against the 7f80a74 drop. If they fail: longer bottom strips, or more contact on the middle flank.
- Upper pegs came within 0.01 mm of a cell (0.46 at the start). The buttons' tails started at 0.13 mm. They are now shorter: 0.46 mm.
- L201 came within 0.12 mm of the corner of a wall pad. The pad is cut short there: 0.98 mm at rest, before 0.82.

Weight: back wall, ribs and lid carry little in this direction (p99 8, 17, 22 MPa; PA12 yields near 40 to 48). Decide after the back, narrow-side, port-end and corner drops.

## Flat pack 7f80a74, 1 m onto the board side (2026-12-23, simulated, PA12, corrected board, soft buttons, strips between the cells)
| | 3a152bb, pegs | 7f80a74, soft buttons |
|---|---|---|
| Peak force on the floor | 2.7 kN | 2.7 kN |
| Peak g, cells / board | 668-800 / 731 | 670-846 / 741 |
| Board strain, worst 1 % / single peak | 1,569 / 2,198 | 1,658 / 2,394 microstrain |
| Ceramics above 1,000 / 2,000 microstrain, of 111 | 0 / 0 (worst 900) | 1 / 0 (C407 1,022) |
| Median ceramic; C431 / C434 | 596; 690 / 650 | 561; 688 / 531 microstrain |
| Least gap between the two middle cells | 0 (980 N hit) | 0.22 mm |
| Parts reaching the front wall | 0 | 0 |

- The strips hold: up to 142 N (bottom, middle pair), 28 to 48 MPa with 0.2 to 3.3 % plastic strain. Little margin against 48 MPa.
- Buttons: 143 N each at the top, 93 N at the bottom. Their tails touched a cell with 5 N; 07fbb07 starts at 0.46 mm in place of 0.13.
- Dots 51 N each, inductor joints 47 N each.
- Stress for weight: as with the pegs. Back wall, ribs and lid carry little in this direction.
- Not in the model: the dots' 0.1 mm squeeze and the columns' 11 N preload.

## Four real M2 screws, e490808, 1 m onto the board side (2026-12-24, simulated, PA12, corrected board)
| | e490808, screws | 3a152bb, pegs | 7f80a74, soft buttons |
|---|---|---|---|
| Peak force on the floor | 2.6 kN | 2.7 kN | 2.7 kN |
| Peak g, cells / board | 722-738 / 1,029 | 668-800 / 731 | 670-846 / 741 |
| Board strain, worst 1 % / single peak, microstrain | 3,209 / 4,232 | 1,569 / 2,198 | 1,658 / 2,394 |
| Ceramics above 1,000 / 2,000 / 3,000, of 111 | 102 / 62 / 3 | 0 / 0 / 0 | 1 / 0 / 0 |
| C431 / C434, microstrain | 3,661 / 3,656 | 690 / 650 | 688 / 531 |
| Parts reaching the front wall | 7 | 0 | 0 |
| Board middle past the cup | 2.38 mm | 0.83 mm | 0.68 mm |
| Middle cells | hit, 1,047 N | hit, 980 N | 0.22 mm apart |

**Not a pure mount comparison.** The screw version has nothing between the middle of the board and the front wall. Pegs and buttons rest on the wall there, and the dots back up the inductors. Most of the gap likely comes from that. With equal surroundings the push tests (`mount-study/glue-compare/`) are the fair comparison: worst ceramic 25 to 32 % lower with the buttons, travel up to 0.4 mm larger.

The upper nuts came within 0.09 mm of a cell (0.16 at the start), the lower ones 0.13 mm. The strain peak is beside J401, not at the screws.

## Flat pack 8132086 against today's pack, 1 m onto the back (2026-12-24, simulated, PA12, same corrected board)
| | Today's pack | 8132086 |
|---|---|---|
| Peak force on the floor | 6.4 kN | 2.0 kN |
| Peak g, cells / board | 1,576-1,697 / 1,730 | 548-654 / 830 |
| Board strain, worst 1 % / single peak, microstrain | 2,493 / 3,699 | 1,350 / 1,756 |
| Ceramics above 1,000 / 2,000 / 3,000, of 111 | 110 / 12 / 0 | 35 / 0 / 0 |
| C431 / C434, microstrain | 2,741 / 2,556 | 1,326 / 1,175 |
| Least room round the board parts | 0.10 mm (L201) | 0.70 mm (C421) |

- Cells stay 0.48 mm apart, button tails 0.32 mm from the cells, no contact. Parts behind the board stay 0.71 mm or more from the cells.
- Lid opening 0.17 mm (worst 1 %), 0.20 mm at the peak.
- The lid's 45 % plastic spot sits next to a node that drifted in the model, so it is not used for sizing.

**Correction (2026-12-24):** today's pack had no contact between C1-C4 and C2-C3 in the model. In this drop its C2 and C3 meet at 0.87 ms. Force, g and board strain above came earlier and stand. The 0.10 mm at L201 came later (1.45 ms), so it does not count until the rerun.

## Flat pack 8132086, 1 m onto the narrow side (2026-12-24, simulated, PA12, corrected board, real board edge): the cells hit each other
| | Today's pack | 8132086 |
|---|---|---|
| Peak force on the floor | 4.6 kN | 3.5 kN |
| Peak g, cells C1 to C4 / board | 3,141, 3,130, 1,984, 1,987 / 2,228 | 1,318, 2,311, 1,769, 1,336 / 1,092 |
| Board strain, worst 1 % / single peak, microstrain | 2,548 / 5,182 | 1,824 / 2,775 |
| Ceramics above 1,000 / 2,000, of 111 | 107 / 0 (worst C103 1,931) | 29 / 0 (worst C115 1,755) |
| Hardest hit between cells | 6.2 kN (C2-C3), 5.9 (C1-C4) | 3.9 kN (C2-C3), 3.5 (C3-C4), 1.1 (C1-C2) |
| Lid opening, worst 1 % / peak | - | 0.44 / 0.56 mm |

- Today's pack: contact between all cells was added for this run. It stalled at 1.81 ms on the rebound; results count up to 1.69 ms, and every peak comes before 1.2 ms.

- No board part hits anything. The board goes 0.50 mm past the cup and leans on its long edge there (202 to 254 N).
- C4 stops at 0.6 ms, the other three keep coming. The short strips yield at 0.4 to 1.0 kN per gap, about half to a third of what is needed.
- **Fix, 2aacb42:** cells 22.75 mm apart (was 22.35), and each holder carries a 0.7 mm wall that reaches 24 mm up between every two cells. Plastic sits right between the cans, thicker to both sides, so the cans can't meet unless they crush it. A hand estimate for a 3.9 kN hit gives a dent of about 0.04 mm. Pack 1.2 mm wider, holders 0.9 g heavier, 2 g less gel. Fit check: 96 % stock settings, 99.5 % tuned.
- A rough 2D model (`mount-study/cell-walls/train.py`) showed why wedges to one side of the valley don't work: the cans push them out and still meet.
- Energy balance 15 % in this run, so trust it less than the others.

## Flat pack 2aacb42, 1 m onto the narrow side (2026-12-24, simulated, PA12, corrected board): the cells stay apart
| | Today's pack | 8132086 | 2aacb42 |
|---|---|---|---|
| Peak force on the floor | 4.6 kN | 3.5 kN | 4.1 kN |
| Peak g, cells C1 to C4 | 3,141, 3,130, 1,984, 1,987 | 1,318, 2,311, 1,769, 1,336 | 1,964, 1,729, 1,264, 920 |
| Peak g, board | 2,228 | 1,092 | 1,048 |
| Board strain, worst 1 % / single peak, microstrain | 2,548 / 5,182 | 1,824 / 2,775 | 1,147 / 3,782 |
| Ceramics above 1,000 / 2,000, of 111 | 107 / 0 | 29 / 0 | 1 / 0 (C443 1,192) |
| Hardest hit between cells | 6.2 kN | 3.9 kN | none, 0.53 mm at least |

- The walls carry up to 2.7 kN per pair of cells. They lose 0.03 mm at the worst moment and 0.01 mm for good. None slips out.
- The peak of 3,782 is on two elements at the lower left mounting slot, in the rebound. The highest anywhere else is 2,552.
- Open: the cup's rim beside the top bumper (x 8 to 13, y 49, z 74 to 75) dents: 2.7 mm3 above 10 % plastic strain, 0.4 mm3 above 20 %. The rim carries the main seal, so this needs a look once the corner drop is in.
- Energy balance 15.5 %, so trust this side less than the others.

## Flat pack 2aacb42, 1 m onto the port end (2026-12-24, simulated, PA12, corrected board)
2.2 kN on the floor, cells 613 to 618 g, board 855 g. Board strain 466 microstrain for the worst 1 %; the highest is 3,034 on two elements at the board's port-end edge. No ceramic above 435. Cells stay 0.70 mm apart. The USB shells move out 0.44 mm and stay 4.4 mm off the floor, the lid 1.6 mm. No cable plugged in. Energy balance 0.8 %. No comparison with today's pack yet.

Next drops: 2aacb42 on a corner, then today's pack on its port end, corner and board side, and its back again with contact between all cells.

## Port-end corner, 2aacb42, 1 m (2026-12-24, simulated, PA12): the lid opens
The solver stopped at 2.15 ms with the pack still going down at 0.6 m/s, so all peaks are "until 2.15 ms".

- The lid lifts 2.74 mm across the ports, and it was still growing. The rim lips can follow 0.65 mm. 51 % of the seal's length was past that. Between the rear screws it lifts 1.08 mm.
- The floor stops the lid's corner, the cells slide on and push it open through the top holder (1,014 N). The two front screws are 68 mm apart and nothing held the lid between them.
- Plastic crushed around all three rear screws (11.8 mm3 of the cup's ears, 22.8 mm3 of the lid past 5 % strain). The screws are rigid ties in the model, so a real lid could open further.
- Cells 551 to 717 g, never closer than 0.67 mm. Board 608 g, worst 1 % 949 microstrain, one ceramic over 1,000 (C443, 1,152). Floor 1.7 kN.

**Correction: the earlier lid numbers in this file were too low.** The check left out the rim across the ports, where the lid opens most. Along the whole seal:

| Drop | Most open | Past 0.65 mm |
|---|---|---|
| 2aacb42 narrow side | 1.36 mm | 0.64 to 2.18 ms, up to 18 % of the length |
| 8132086 narrow side | 1.67 mm | 0.64 to 2.12 ms, up to 20 % |
| 2aacb42 port end | 0.65 mm | never, right at the limit |
| 7f80a74 board side | 0.74 mm | 0.90 to 1.54 ms, up to 4 % |
| 8132086 back | 0.33 mm | never |

### What changed because of it (after 2aacb42)
- The port cover now holds the lid's front edge. It takes over that edge over 73 mm and carries a 44 mm wide skirt with a lip that hooks 1.2 mm under the cup's rim, 0.15 mm of play. No new part: it rolls in lip first (`hookin.py`, no overlap on the way in).
- The lid's two ends got a wider and taller stiff edge (5.5 x 2.8 mm, +1 g), because the cover took part of the old one.
- The rim's outer lower corner is rounded (4 mm radius), where it dented in the narrow-side drop. It stays square at the hook.
- Board-side cushions 0.7 mm thicker at both ends, because the skirt uses 1.6 mm of the cushion in front of the rim.
- Head pockets fit a 5 mm washer: a bare M2 head has about 6 mm2 of plastic under it, the washer has 13.
- Now 48.6 x 105.5 x 91.4 mm, about 427 g.

Linear strength model (`lidfe.py`, 1,014 N from three cells, no floor, no bumpers, compare only): opening across the ports 1.25 mm before, closed now apart from the play. Lid's free corner 3.3 before, 2.8 now. The hook carries about 630 N.

## Port end, both packs, 1 m (2026-12-24, simulated, PA12, corrected board)
| | Today's pack | 2aacb42 |
|---|---|---|
| Floor | 2.0 kN | 2.2 kN |
| Cells | 701 to 723 g | 613 to 618 g |
| Board | 1,288 g | 855 g |
| Board strain, highest / worst 1 % | 2,248 / 1,032 microstrain | 3,034 / 466 microstrain |
| Ceramics above 1,000 | 0 (highest 878) | 0 (highest 435) |
| Least gap between cells | 0.80 mm, still closing slowly at the end | 0.70 mm |

Close on this end. The flat pack's strain peak is one spot at the board's edge by the ports, where it presses on the lid. Lid opening of today's pack was not measured.

## New cell (2026-12-24)
Logan is adopting the Linkdata INR21700S-70P: 21.35 +-0.15 x 70.80 +-0.2 mm, 70.8 +-1.5 g (datasheet as quoted in Mooch's bench test, whose largest two were 21.37 x 70.79 mm with sleeve). The holders were drawn for the BAK 65E, so the smallest 70P would have had 1.25 mm of play. Now sized for it: bores 22.0 mm (0.5 to 0.8 mm of play), printed walls between the cells 0.95 mm instead of 0.7, same gel gap to the board (2.2 to 2.35 mm), last-stop shelf 0.3 mm lower for the shorter cells. 48.3 x 105.2 x 91.4 mm, about 410 g. Every run above this line used BAK-sized cells.

## Port-end corner, 529af6c (2026-12-24; BAK-sized cells, PA12, simulated)
The solver stalled at 1.94 of 3.5 ms, while the pack was still going down at 1.6 m/s, so these are "so far" values, not peaks.

| | 2aacb42 at 1.94 ms | 529af6c at 1.94 ms |
|---|---|---|
| Lid opening across the ports | 2.15 mm | 0.61 mm |
| Lid opening at the back, between the rear screws | 0.70 mm | 0.88 mm |
| Share of the seal past 0.65 mm | 25 % | 10 % |

The hook holds (107 N, 0.21 mm of slip, no plastic strain above 5 %). The back does not: the lid tips up around the three rear screws, 0.18 mm per mm between x 0 and 2, where the washer pockets cut its stiff edge. The cells push on the lid with about 1,000 N, and 58 % of that lands within 8 mm of the rear screws. Cells 558 to 763 g, board 697 g, no ceramic above 1,000 microstrain, cells 0.67 mm apart at the closest.

Fix, not dropped yet: washer seats 1.2 mm thicker, two 2.4 x 2 mm ribs past each rear pocket to x 25, the lid fills the valley beside each rear screw, all five lid screws M2 x 10 (6.1 mm in the plastic, was 5.3 at the back and 4.1 at the front), and a 1.2 mm bevel on the outer top edge of the lid's two ends. Linear strength model (lidfe.py) with the drop's own push pattern, 1,030 N: back opening 0.64 to 0.39 mm, lid stress (99.9 %) 51 to 36 MPa. Thicker seats still (1.6 mm), taller ribs (2.8 mm) and a taller rear edge gave almost nothing more. The model has no plasticity, so use it to compare only. +0.7 g.

### What would crack in PETG
All runs use printed PA12 with no break limit. PETG HF is rated to break at 8.6 % along and 5.1 % across the layers. Spots pulled past 5 % in the finished runs, away from the screws:
- Top holder's 1.2 mm plate over the landing cell in both corner drops: about 5 mm3. It is squashed between cell and lid. A crack there does not free the cell or the seal.
- Cup rim's square lower corner in the 2aacb42 narrow-side drop: 6.8 mm3, peak 48 %. Rounded since 529af6c, not dropped on that side yet.
- The lid's top edge at the landing corner: 2.7 mm3, peak 15 %. Now bevelled.
- The screw ears and the lid at the screws are also past the limit in the corner drops (about 2 mm3 per ear), but the model ties each screw rigidly to the plastic, so those numbers are not reliable.
- Port-end, back and board-side drops: under 1 mm3 in total, all at sharp corners.
Next: the corner drop with the new lid in PA12, then the same drop with a cautious PETG card (E 1,810 MPa, yield 34 MPa, break at 5 %).

## Port-end corner, today's pack (2026-12-24; BAK cells, PA12, corrected board, simulated)
Ran to the end, 3.5 ms. Both pairs of cells across the pack close their 1.40 mm gap and hit: C1-C4 230 N (2.17 to 2.54 ms), C2-C3 340 N (2.37 to 2.75 ms). Floor 2.5 kN, cells 728 to 875 g, board 778 g. Board strain 4,483 microstrain over the worst 1 %, 13,118 at its own port-end corner. Ceramics above 1,000 / 2,000 / 3,000 microstrain: 97 / 37 / 11 of 111. L201 0.17 mm from the wall. Its cap is one glued-on piece in the model, so there is no lid opening to compare.
Don't compare peaks with the flat pack yet: 2aacb42 stopped at 2.15 ms and 529af6c at 1.94 ms, before today's cells touch. The b5a0ab8 run (new lid, 70P cells, screws modelled as a washer ring, a steel shank and a thread) is meant to run the full 3.5 ms.

## Port-end corner, b5a0ab8 (2026-12-24; real-size 70P cells, PA12, simulated)
Ran to 3.07 of 3.5 ms; one spot of the bottom holder (x 9 y 22 z 9) collapsed at 3.06 ms. The pack turned round at 2.17 ms, so the peaks are before that.

| | 529af6c (to 1.94 ms) | b5a0ab8 | Today's pack |
|---|---|---|---|
| Lid opening across the ports | 0.61 mm | 0.59 mm | one glued piece, not measured |
| Lid opening at the back | 0.88 mm | 0.33 mm | |
| Seal past 0.65 mm | 10 % | never | |
| Least gap between cells | 0.67 mm | 0.94 mm | 0, they hit with 230 and 340 N |
| Cells | 558 to 763 g | 619 to 913 g | 728 to 875 g |
| Board | 697 g | 746 g | 778 g |
| Strain, worst 1 % | 663 | 1,363 | 4,483 |
| Ceramics over 1,000 / 2,000 of 111 | 0 / 0 | 9 / 0 | 97 / 37 |
| Floor | 1.9 kN | 2.0 kN | 2.5 kN |

Not only the lid changed: cells are the real 70P size (pack 411.6 g against 428.1 g), and the screws are now a washer ring, a steel shank and a thread instead of a glued patch. Screw pull 426 / 339 / 267 N (back: middle, -y, +y) and 179 / 65 N (front). The model has no thread stripping. Hook 107 N.
Thin spots left: only 0.06 mm of margin at the ports, less once the TPU lips have aged, and the pull on the middle rear screw.

## After the b5a0ab8 corner drop: more room for the seal, stronger screws (2026-12-25, model only)
- Rim lips 2.1 mm tall instead of 1.85, 1.4 mm apart instead of 1.5. They follow the lid 0.90 mm instead of 0.65. They bend, so the push goes from 0.053 to only 0.061 N per mm of lip and the peak strain from 17 to 20 % (rimbend.py, strip model without friction, E 7 MPa assumed). With 21 to 44 % of the squeeze lost to age, 0.50 to 0.71 mm is left. The old lips would keep 0.36 to 0.51 mm.
- Lid screws M2 x 12 with wide 6 mm washers (DIN 9021): 7.6 mm of thread in the plastic instead of 6.1, and 21 mm2 under the washer instead of 13. The 426 N on the middle rear screw then gives 20 MPa under the washer instead of 33. By a hand formula (yield / 1.73 on the thread's outside, 70 % of it filled, first 1 mm of the tip not counted) the hold in PETG HF goes from about 410 to 530 N, and in nylon from about 570 to 740 N. Not tested; a pull test on a printed ear would settle it.
- Lips and screw length hardly change the drop model, so the queued runs stay on b5a0ab8.

## Port-end corner in PETG, first try (b5a0ab8, 2026-12-25)
The solver failed at 1.228 ms of 3.5 on a numerical fault in the port cover (NaN in one lightly loaded element), so there is no answer yet on the lid, rim or hook. Up to 1.22 ms nothing had broken in the cup, rim, ears, port cover or hook. The first crack was the top holder's plate over the outer edge of C4, from 1.02 ms.

Cause of that crack: the recess for the insulating rings (0.25 mm deep, 10.4 mm radius) stopped inside the can's edge (10.675 mm). That left a lip 0.4 mm wide, and the lid presses the plate down onto it. The recess now runs out past the can in both holders, so the plate lands flat on the ring. The model also left out the 0.2 mm ring itself. The rerun uses the changed holders, rings on the cells and another breaking rule.

## Narrow side, b5a0ab8 (2026-12-25; 70P cells, PA12, simulated)
Read to 1.33 of 2.5 ms: the solver stalled on crushed elements in the top holder's plate (x 18-20, y -27 to -25), on the thin lip that 5a1f215 takes away. The pack turned round at 0.83 ms, so the main peaks are in, but the rebound is missing. In 2aacb42 the highest board strain came in the rebound.

| | Today's pack | 2aacb42 | b5a0ab8 |
|---|---|---|---|
| Lid opening, most | not measured | 1.36 mm | 0.50 mm |
| Least gap between cells | 0, hit with 6.2 kN | 0.53 mm | 0.69 mm |
| Highest cell | 3,141 g | 1,964 g | 2,364 g |
| Board | 2,228 g | 1,048 g | 1,261 g |
| Strain, worst 1 % | 2,548 | 1,147 | 1,224 so far |
| Ceramics over 1,000 / 2,000 of 111 | 107 / 0 | 1 / 0 | 4 / 0 so far |
| Floor | 4.6 kN | 4.1 kN | 3.6 kN |

Hook 45 N, screws up to 120 N, no plastic strain above 5 % at a screw. Rim corner at the landing end 4.1 mm3 past 5 % (6.8 before it was rounded).

## Port-end corner in PETG, 5a1f215 (2026-12-25; 70P cells, all four hard prints in PETG HF that can break, simulated)
Read to 1.74 ms, and the pack was still moving down, so this is not a pass yet. The solver broke down in the port cover near a front screw, at the edge of the zone where the material is not allowed to break; cause not known yet.

| Up to 1.74 ms | PETG | PA12 (b5a0ab8), same time |
|---|---|---|
| Lid opening at the ports | 0.40 mm | 0.45 mm |
| Lid opening at the back | 0.17 mm | 0.18 mm |
| Cup, rim, hook, lid | small chips only, none cracked through | no break rule |
| Top holder | cracks in the thin plate over C2 and C3 (from 1.26 ms) | no break rule |
| Bottom holder | cracks at the foot of both front posts (from 1.52 ms) | no break rule |

Both holders were still in one piece. Causes found in the shape: the slot for the CELL1 and CELL3 wires left only 0.17 mm of the top plate, and the 0.95 mm bottom plate met the front posts in a sharp corner.

Changed after this run (not dropped yet): the two wires sit 0.35 mm higher, half in the holder and half in a groove in the lid, which leaves 0.5 mm of plate; sloped webs under the bottom plate beside and behind both front posts; the openings in the top plate have rounded corners. No size or weight change (411 g). All fit checks pass.

Still likely: PETG holders crack in a 1 m corner drop. Next run: holders in PA12, cup, lid and port cover in PETG that can break.

## Board side, b5a0ab8 (2026-12-25; 70P cells, PA12, simulated, full 2.5 ms)
The seal holds and no two cells touch.

| | b5a0ab8 | 7f80a74 (BAK cells) | e490808, real screws (BAK cells) |
|---|---|---|---|
| Lid opening, most (ports / ends / back) | 0.44 / 0.11 / 0.07 mm | 0.74 mm | not read |
| Floor | 1.9 kN | 2.7 kN | 2.6 kN |
| Cells | 597-628 g | 670-846 g | 722-738 g |
| Board | 620 g | 741 g | 1,029 g |
| Board strain, highest / worst 1 % | 2,866 / 1,870 | 2,394 / 1,658 | 4,232 / 3,209 |
| Ceramics over 1,000 / 2,000 of 111 | 6 (highest 1,137) / 0 | 1 / 0 | 102 / 62 |
| Least gap between cells | 0.97 mm | 0.22 mm | 0, middle two hit |

Screws up to 71 N, hook 71 N, no plastic strain above 5 % at screws, hook, ledge or rim corner. The nearest hard part stays 1.16 mm off the floor. Board strain is the one number that got worse than 7f80a74; the peak sits at an upper button slot (y 10, z 68), and it is 1,325 away from the slots.

## PETG corner, 5a1f215: can't be continued
The solver crashes when it reads the 1.6 ms restart file. In the first PETG failure (b5a0ab8) one element in the top of the port cover went from a normal state (1.25 MPa, no damage) to invalid numbers in one step, so that failure was numerical and not a crack or overload. Suspected, not proven: the seam between breakable and unbreakable cover material around the screws. The mixed run on 6e23db3 therefore uses a cover that can't break, and lists where it passes 5 %.

## Narrow side, b5a0ab8, full 2.5 ms (2026-12-25; replaces the reading to 1.33 ms above)
Continued from 1.2 ms without the 22 crushed holder elements that had stopped it. The two runs agree within 1.4 % where they overlap. Energy balance 13.9 %, the loosest of the b5a0ab8 runs.

| | To 1.33 ms | Full run |
|---|---|---|
| Lid opening, most | 0.50 mm | 0.49 mm |
| Least gap between cells | 0.69 mm | 0.69 mm |
| Board strain, highest / worst 1 % | 2,245 / 1,224 | 2,821 / 1,328 (corner y -18, z 78 at 1.86 ms) |
| Ceramics over 1,000 / 2,000 of 111 | 4 / 0 | 15 (highest C444, 1,283) / 0 |

New: a dent of 0.51 mm3 in the inner edge of the cup's back rim beside a rear screw (x 2 to 4, y -21 to -18, z 77.1), from 2.2 ms and still growing at the end. In the replay sections nothing hard touches the rim there and its outline looks unchanged, so what presses on it is not known. C521 comes within 0.72 mm of a cell.

## Port-end corner, 6e23db3, nylon holders with a PETG cup and lid (2026-12-25; simulated)
Cup and lid can break at 5 %; the port cover is PETG that can't break (to avoid the solver fault); holders PA12 without a break rule. Read to 2.50 ms. The pack turns round at 2.19 ms. After 2.58 ms the solver breaks the rim with loose mesh points at over 300 m/s, which is not real, so there is no end state.

**The seal holds, the cells don't touch, and no crack reaches the cup wall, rim or hook.**

| | 6e23db3 mix | b5a0ab8, all PA12 |
|---|---|---|
| Lid opening, ports / back / ends | 0.56 / 0.33 / 0.31 mm | 0.59 / 0.33 / 0.30 mm |
| Chips | lid 3.7 mm3, cup 0.4 mm3 | no break rule |
| Top holder past 5 / 15 % pulled | 3.11 / 0.34 mm3 | 6.26 / 2.44 mm3 |
| Bottom holder past 5 / 15 % pulled | 0.20 / 0.004 mm3 | 0.35 / 0.07 mm3 |
| Cells | 613-1,005 g | 619-913 g |
| Board | 935 g | 746 g |
| Board strain, worst 1 % | 1,076 | 1,363 |
| Ceramics over 1,000 / 2,000 of 111 | 2 (highest 1,348) / 0 | 9 / 0 |
| Least gap between cells | 0.89 mm | 0.94 mm |
| Screws 1-5, pull | 419/332/265/170/56 N | 426/339/267/179/65 N |

The changed holders strain far less, but PETG holders would still crack: the C4 recess edge (36 %), the slot floor over C2 (21 %), the slot edge over C3 (23 %) and a front post (21 %) pass PETG's 5 %. So: **holders in PA12, cup and lid in PETG.** Those spots also pass the 15 % that printed PA12 is rated for across its layers, but they are small.

Weak spots to look at: the lid at front screw 5 (3.86 mm3 past 5 %, up to 26 % pulled; breaking was switched off next to screws) and the port cover within 4 mm of that screw (0.96 mm3, up to 23 %).

The dent in the back rim in the narrow-side drop is most likely the top holder's edge pressing down (12 N at 2.5 ms).

Changed after this run (not dropped yet): lid and port cover have more plastic round the two front screws (1.45 mm round the hole, 0.75 before), and the sharp notches beside each screw are filled. All fit checks pass, 411 g. Next after today's pack: the same mixed corner drop on this version, then the mixed narrow side.

## Today's pack, 1 m onto the board side (12-25)
Corrected board model, BAK cells, 402.2 g, full 2.5 ms, no elements removed.

| | Today | Flat pack b5a0ab8, all PA12 |
|---|---|---|
| Floor force | 4.0 kN | 1.9 kN |
| Turns round at | 0.68 ms | 1.37 ms |
| Cells | 1,111-1,200 g | 597-628 g |
| Board | 1,161 g | 620 g |
| Board strain, worst 1 % / highest | 5,999 / 9,196 | 1,870 / 2,866 |
| Ceramics over 1,000 / 2,000 of 111 | 111 / 103 | 6 / 0 |
| Cells | C1 and C4 hit with 2,053 N from about 0.8 ms | 0.97 mm apart |

L201 and six capacitors reach the wall. Parts have no contact in the model, so the strain next to them may read high.
Today's USB ports slide 0.15 to 0.17 mm sideways in their hard holes in three of the four drops, and end about 0.1 mm off. Their own ring has only about 0.15 mm of squeeze per side.

Next: today's back again with contact between the cells, then the new flat pack 5317f9c (O-rings round the ports, snap clips between lid and holder): mixed corner, narrow side, board side.

## Today's pack, 1 m onto its back, again with contact between the cells (12-25)
Full 2.5 ms, no elements removed. C2 and C3 hit in the rebound from 0.87 ms with 1,186 N; C1 and C4 touch at 2.24 ms (72 N). The peaks are the same as before, because they come first: floor 6.37 kN, cells 1,577-1,697 g, board 1,730 g, strain worst 1 % 2,494, ceramics 110 / 12 of 111 over 1,000 / 2,000. L201 comes within 0.09 mm of the wall. Ports slide 0.13 mm, 0.10 mm left at the end.

Today's pack is now complete on all five sides. Its cells hit each other in four of them (back, narrow side, board side, corner). Next: flat pack aa37c39 (O-rings, snap clips, beam on the top holder) on the port-end corner, then narrow side and board side.

## Flat pack aa37c39, port-end corner, first try (12-25): no answer yet
Mixed materials as for 6e23db3, snap clips in PA12, O-rings in the model. The solver failed at 1.66 ms, still falling at 2.2 m/s: one lid piece beside the rear screw at y +22.75 blew up at 23 MPa with almost no lasting strain. That is numerical, not a crack. It is the third time, always beside a lid screw in a part that may break. Rerun queued with a lid that can't break.

At the same moment (1.66 ms, not peaks), aa37c39 / 6e23db3: ports sideways 0.36 / 0.42 mm, ports down 0.14 / 0.18 mm, lid open at the ports 0.31 / 0.32 mm, lid past 5 % at front screw 5 0.58 / 1.93 mm3, board strain worst 1 % 669 / 548, ceramics over 1,000 0 / 0. Snap clips carry 34 N, almost all through the soft collars; most strain 6.5 % in a tiny spot of a leg; ledge and 1.0 mm roof barely loaded. O-rings add 3 N or less per port (movement only, no preload in the model). The stiffer holder helps little here (0.05 mm), because the holder slides along the row as a whole.

Queue: narrow side (until about 3:30 PM CT), board side (about 5:45 PM), corner rerun (about 9 PM).

## Flat pack aa37c39, narrow side, first try (12-25): no answer yet
Failed at 0.54 ms: the soft O-ring elements turned inside out as the port squeezed them. Model fault, not the design: at a 0.55 mm shift the port's metal still has about 0.4 mm to the lid. All three runs now go without the O-rings and with a lid that can't break; the O-rings' push gets a hand estimate from the port movement. Seen before it failed: ports 0.55 / 0.54 mm sideways and still creeping (b5a0ab8 peaked at 0.58), so the beam doesn't help along the row; about 2 mm3 chips off the cup's outer rim edge, with 2.7 mm of plastic behind it.
New times (CT): narrow side about 4:15 PM, board side about 6:30 PM, corner about 9:45 PM.

## Flat pack aa37c39, 1 m onto its narrow side (12-25)
Run to 1.94 ms, with every peak inside it. No O-rings in the model and a lid that can't break.

- Floor 3.58 kN. Cells 1,228 to 2,449 g, no contact, never closer than 0.70 mm.
- Board 1,211 g, strain worst 1 % 1,542, highest 3,913, ceramics 7 / 0 of 111 over 1,000 / 2,000.
- **Ports slide 0.77 / 0.53 mm sideways** (b5a0ab8 0.58) and up to 0.31 / 0.16 mm down. At the end they are still 0.24 / 0.21 mm sideways and settling. The first snap clips are too soft along the row.
- Lid opens 0.61 mm at the struck end (the outer lip follows 0.65), 0.24 mm by the ports.
- Cup rim chips 2.8 mm3 at the outer edge, with 2.7 mm of plastic left behind it.
- Clips carry 36 N, highest strain 5.8 %. Lid screws pull 129 N at most.

What it changed: the clips now have a solid tongue in a soft collar (about 400 N sideways by hand estimate, first clips 14 to 27 N), and the O-ring lies in a 45 degree funnel. Neither has been dropped yet; the narrow side goes first.

Correction (12-25): the ports' metal did touch in this drop. Measured on the full shapes (`concepts/portroom.py`), aa37c39 leaves only 0.25 to 0.35 mm between a port's metal lip and the port cover, and about 0.55 mm between the port's square corners and the lid. At 0.77 mm they pushed on the cover and lid with up to 58 N and dented the cover's window a little. That contact was in the model, so the other results stand.

Changed for the next drop: the cover's window is 0.65 mm wider than the shell all round, and the lid's opening is square under the funnel. Room for a sideways slide, before / after: lid 0.45 / 0.57 mm, cover 0.28 / 0.61 mm. The funnel and the O-ring's squeeze are the same.

## Flat pack aa37c39, 1 m onto its board side (12-25)
Full 2.5 ms, finished cleanly. No O-rings in the model; lid and port cover can't break.

| | aa37c39 (mixed) | b5a0ab8 (all nylon) |
|---|---|---|
| Lid open at the ports / back / ends | 0.20 / 0.08 / 0.09 mm | 0.44 / 0.07 / 0.11 mm |
| Ports shift toward the front, most / at the end | **0.93 / 0.19 mm** | 0.81 / 0.14 mm |
| Ports shift down, most / at the end | 0.38 / 0.09 mm | 0.48 / 0.10 mm |
| Port metal | touches the lid 0.56 to 1.54 ms, 25 N at most | touches the cover briefly |
| Floor / cells / board | 2.05 kN / 614-663 g / 608 g | 1.92 kN / 597-628 g / 620 g |
| Board strain, highest / worst 1 % | 2,779 / 1,803 | 2,866 / 1,870 |
| Ceramics over 1,000 | 2, worst 1,071 | 6, worst 1,137 |
| Smallest cell gap | 0.97 mm | 0.97 mm |

The clips carry 126 N; their legs and the lid ledge reach about 17 % strain in tiny spots and hold. The 0.65 mm wall between the two openings is squeezed past 5 % (1.5 mm3); in 66e5a15 it is about 1.25 mm. Small chips are possible at the corners of the openings.

66e5a15 has about 0.85 mm of room to the lid and 0.5 mm to the cover in this direction, so its ports may still touch here. The force was low, and what matters for the seal is where the ports end up: 0.19 mm off here, where the O-ring estimate is above 90 %. Its board side is queued after the narrow side.

## Flat pack aa37c39, 1 m onto the port-end corner (12-25)
Full 3.5 ms, no solver trouble. In brackets 6e23db3, which was usable only to 2.5 ms. No O-rings in the model; lid and port cover can't break.

- Lid opens 0.51 mm at the ports (0.56), 0.32 at the back and the ends (0.33 / 0.31). At the end 0.20 / 0.08 / 0.05 mm.
- Ports slide 0.42 / 0.35 mm sideways (0.49 / 0.38); at 3.5 ms 0.31 / 0.26 mm sideways and 0.18 / 0.13 mm low, still settling. They only brush the lid or cover (16 N).
- **New weak spot: the cup splits on the outside at the struck corner, where the 1.33 mm wall starts to flare out to the rim (z about 72).** 13 mm long, 0.55 mm deep at most, at least 0.85 mm left, at 2.7 to 3.2 ms on the rebound. 6e23db3 had the same strain there, but its run stopped earlier. Moderately sure: the break rule also counts squeezing (pessimistic) and ignores print layers, which run along the split (optimistic).
- Screws pull 423 / 331 / 267 / 184 / 76 N, clips 36 N, hook 116 N with 0.21 mm of opening.
- Cells 620 to 993 g, never closer than 0.91 mm. Board 775 g (935), highest strain 3,413 (3,742), ceramics 4 / 0, worst 1,427 (1,348). Floor 1.94 kN (1.91).

Changed since: a 2.5 mm fillet where the wall starts to flare (`RIMF` in flat2.py). It adds no parts. 66e5a15 doesn't have it, so its two queued drops don't test it; a corner drop with the fillet does.

## Flat pack 66e5a15 (stiffer clips, O-ring funnel), 1 m onto its narrow side (12-25): peaks in, resting position open
The solver hung at 1.40 of 2.5 ms; clean to 1.24 ms, and the pack turns at 0.84 ms. Cause: one tiny element in a 0.05 mm step of the clip's pocket, a model fault. In brackets aa37c39.

- Ports slide 0.60 / 0.58 mm sideways (0.77), 0.40 / 0.39 at 1.40 ms and falling (0.50). Down 0.38 / 0.25 mm (0.31 / 0.16).
- Port metal never touches the lid (0.06 mm left) and brushes the cover for 0.1 ms with 13 N (58).
- Lid opens 0.59 mm at the struck end (0.61), 0.25 at the ports, 0.12 at the back.
- Clips carry 320 N (36). **Strained too far: tongue 35 %, and the lid walls beside the collars 52 % in small spots, 0.8 mm3 of it pulled.** The lid can't break in this model, so a crack there would not show.
- Rim chips 2.7 mm3. Cells 1,242 to 2,402 g, never closer than 0.71 mm. Board 1,216 g; its strain was still rising. Ceramics 5 so far, worst 1,403. Floor 3.61 kN.

Changed since: tongue 1.9 mm thick instead of 1.35 (about half the bending stress by hand) and moved outward, so the lid wall between leg and collar is 0.95 mm instead of 0.4. The step in the pocket is gone. The narrow side is rerun with this version, after 66e5a15's board side and 4280d04's corner.

## Flat pack 66e5a15, 1 m onto its board side (12-26)
Full 2.5 ms, ran clean. In brackets aa37c39.

- Lid opens 0.19 mm at the ports (0.20), 0.08 at the back and ends.
- Ports slide 0.93 mm toward the front (0.93), but **end closer to centre: 0.09 mm off and 0.10 mm low (0.19 / 0.09)**.
- They never touch the lid (0.10 mm left; before they did). They touch the port cover on and off from 0.50 to 1.61 ms, 28 N at most, and crush a small spot of its window edge: a likely dent. The cover can't break in the model.
- Wall between the openings: 1.26 mm3 past 5 %, all squeezed (1.55). Corners of the openings: nothing past 5 % (0.21).
- Clips: 168 N on the holder, leg 2.9 %, tongue 11.4 %. Screws pull 84 N at most.
- Cells 631 to 664 g, never closer than 0.95 mm. Board 580 g, worst 1 % 1,815, ceramics 5 / 0, worst 1,128. Floor 2.05 kN.

## Flat pack 4280d04 (rounded corner under the rim), 1 m onto the port-end corner (12-26): no answer on the split yet
Stopped at 2.40 of 3.5 ms: a chip off a front screw's mount left loose points that flew into the rim, a model fault. aa37c39 split at 2.7 to 3.2 ms. In brackets aa37c39.

- Strain in the old sharp corner 4 % (10), in the lower part of the rounding 14 % (9). Volume past 5 % 2.8 mm3 (4.1), still pulled past 5 % 0.55 mm3 (1.59). So the weak spot is smaller and sits 0.7 mm lower, where the rounding meets the 1.3 mm wall.
- Small pits there during the squeeze, 0.3 mm deep at most, at least 1.1 mm of wall left. **These look like a solver fault, not real breaks** (small 10-node elements that collapse at one corner), so no design change follows from them.
- Lid opens 0.55 mm at the ports (0.51), 0.34 at the back. Ports slide 0.36 mm (0.42) and stay clear of the lid (0.08 mm left) and the cover (0.26).
- Clips carry 197 N (36). Tongues and lid walls beside them are strained; 81d8d13 thickens both.
- To check: the top holder's port-end edge near (15, 44, 78), 0.69 mm3 pulled past 15 % on a coarse mesh (0.07).

Next: 81d8d13 narrow side (about 10:40 AM CT), then 81d8d13 on this corner, full 3.5 ms (about 2 PM), which has the same rounding.

## 81d8d13 and the change after it (12-26)

Simulated, 1 m, new lid, PA12 holders and clips, PETG cup and lid that may crack. "GPU" is the solver from the speed study (2 to 3 runs, mean given); its cracking has been checked only against the OpenCourant corner and narrow side runs.

| Drop of 81d8d13 | Solver | Floor force | Board (middle) | Worst 1 % strain | Ceramics over 1,000 / 2,000 | Lid opens | Ports slide, end offset |
|---|---|---|---|---|---|---|---|
| Board side | GPU | 1,967 N | 605 g | 1,888 | 10 / 0 | 0.20 mm | 0.97, 0.08 mm |
| Back | GPU | 2,077 N | 838 g | 1,955 | 80 / 3 | 0.14 mm | 0.53, 0.35 mm |
| Narrow side | GPU; lid also OpenCourant | 3,495 N | 1,269 g | 1,430 | 9 / 0 | 0.633 mm (both) | 0.55, 0.17 mm |
| Port-end corner (3.5 ms) | GPU | - | 886 g | 1,135 | 3 to 4 / 0 | 0.57 mm | 0.30, 0.23 mm |

- **The 2.5 mm fillet did not stop the split under the rim.** It splits in all three corner runs: 0.70 mm deep (0.68 to 0.73), 1.63 mm3, against 0.35 mm and 0.60 mm3 in aa37c39 with the same solver. Not through the 1.3 mm wall. It sits where the fillet ends in the thin wall (z 70.9 to 71.8, x 7 to 20) and starts outside. The meshes differ (finer in the fillet), so only "not better" is safe to say.
- Narrow side: 0.633 mm of lid opening against a 0.65 mm limit is thin.
- Back: the middle of the board swings 0.64 mm past its button heights and the holders no longer catch it. 672913a adds a rib on each holder behind it (trial, 0.9 g).

**Next version: the end walls thicken toward the rim** (`endlobe()` in flat2.py): the outside grows as a parabola over the last 14 mm below the rim, 0 to 2.5 mm, at both ends only. It is 1.6 mm at z 66, 2.6 mm at z 71 and runs into the rim with no thin spot left. +0.7 g PETG, the side bumpers get thinner there. Fit checks pass. Not dropped yet; it also has the holder ribs.

**The ribs of 672913a hardly help (GPU, 1 run, back drop):** worst 1 % 1,846 against 1,955, ceramics 80 / 2 against 80 / 3, middle still 0.61 mm ahead of its button heights (0.64). They carry at most 28 N: the top holder's thin lower end moves 0.21 mm toward the cells with them, and they end where the strain is worst (z 41 to 53).

**Redrawn:** the rib's foot fills the valley between the two middle cells, about 0.2 mm off a 21.35 mm cell, so it leans on the cells. The top one now reaches down to z 39, between C456 and C521. Holders 9.53 g together (7.86 before the ribs). Fit checks pass. Not dropped yet.

**81d8d13 narrow side, OpenCourant, full 2.5 ms (12-26):** lid 0.63 mm at the outer lip at 0.90 ms (inner lip 0.47), limit 0.65; floor 3.62 kN; cells 1,254 to 2,392 g, never closer than 0.69 mm; board 1,268 g, worst 1 % 1,423, ceramics 9 / 0 (worst 1,355). Ports slide 0.55 mm, end 0.17 mm off sideways and **0.40 to 0.43 mm low** (aa37c39 0.24 / 0.13), never touch lid (0.08 mm left) or cover (0.02). The ring's contact on the port is about 0.9 mm below the port's tip, so 0.4 mm low still leaves the ring on the port; whether the pad pushes the ports back up is not covered. Clip area strained about half as much as 66e5a15. Rim chips 3.0 mm3, no split in this drop. The GPU solver gave the same lid opening, board and ceramics.

**Back drop, what bends the middle:** the lid stays behind, the port keys tie the top holder to it with 40 to 60 N, and the holder holds the board's port end back while the middle swings on. In 8132086 (no keys) that hold is gone before the peak. b5a0ab8 (no keys, no beam) and aa37c39 (both) are being run to separate them.

**Cause found (12-26): the shape, not the plastic (GPU, one run each, back drop).** The GPU solver repeats the OpenCourant run of 8132086 (1,350 in both).

| | 8132086, PA12 | 8132086 shape, PETG, today's settings | b5a0ab8 | aa37c39 | 81d8d13 |
|---|---|---|---|---|---|
| Board strain, worst 1 % | 1,350 | 1,289 | 1,921 | 2,075 | 1,955 |
| Ceramics over 1,000 / 2,000 | 36 / 0 | 33 / 0 | 91 / 3 | 94 / 5 | 80 / 3 |
| Holders push the board at z 55 to 65 | 107 N | 120 N | 7 N | 2 N | under 1 N |

So neither the port keys nor the beam cause it. Likely cause (a test with only this gap closed is queued): ad3dbdb took the cells from 21.86 to 21.35 mm, and the holders' arms behind the board now stand 0.15 mm off them instead of 0.03 mm. A real 21.35 mm cell has 0.65 mm of play in its 22.0 mm bore, so the real gap can be anything from 0 to 0.65 mm: the good 1,350 came from a gap that print tolerances can't hold.

**Rib with crush ridges:** the foot in the valley between the two middle cells gets small sharp ridges (three on each side at the top, z 42.5, 51, 63; two at the bottom, z 13, 24). They push both cells to the far side of their bores and flatten. Estimate (`ridgemc.py`, cell +-0.15, prints +-0.2): the rib touches the cells in 95 % of builds, about 35 N per ridge, 80 at most, a cell slides in with about 90 N in all, up to 150. The rib stands 0.12 mm behind the board. Holders 9.54 g together. Fit checks pass.

**873ebf4, first corner drop (GPU, 1 run, 3.5 ms):** the split under the rim is almost gone: 0.18 mm3 and 0.21 mm deep (11 % of a wall that is 2 to 2.8 mm there), against 1.63 mm3 and 0.70 mm (53 % of 1.4 mm). Lid 0.55 mm, ports 0.28 mm, board 866 g, worst 1 % 1,196, ceramics 4 / 0, cells never closer than 0.92 mm.

New find: from 3.31 ms the end cell pushes the thin inner wall of the seal groove outwards (45 to 69 N, near x 13 to 16, y 45, z 76 to 77.5) and breaks a 3 mm wide piece right through. One of three 81d8d13 runs did the same. It holds back no water but backs up the seal lip. **Changed:** at both ends that wall leans back by 0.25 mm over its top 2 mm, so the cell lands on the thick part below, and it is 0.77 mm thick at its foot (0.65) because the groove has no undercut on that side there. Fit checks pass. Not dropped yet.

**873ebf4, narrow side (GPU, 1 run, 2.5 ms):** the lid opens 0.52 mm at most (81d8d13 0.633, limit 0.65) and ends at 0.18. Floor 3,548 N, cells 1,262 to 2,426 g, never closer than 0.70 mm, board 1,269 g, worst 1 % 1,441, ceramics 13 / 0 (9 / 0). Ports slide 0.49 mm, end 0.15 mm off. Rim chips at the floor 2.4 mm3 (3.0), cup ribs 4.8 mm3 (3.5), other cup walls away from the floor 1.6 mm3 (0.3): where these are and whether any goes through the wall is being looked up.

**Correction: the gap between holders and cells is not the cause.** 81d8d13 with that gap closed to 0.03 mm (GPU, 1 run, back): worst 1 % 2,139 (1,955 with the gap), ceramics 88 / 7. The arms then carry 210 N, but only at 0.84 ms, after the board has bent; in 8132086 they carry almost 200 N from 0.54 ms. So the ridges of c490a36 may not help either; its own drop is next. Real suspects, being switched off one at a time: holder on cup, lid sockets and keys on the holder, ports on lid and cover, the walls between the cells. The holders' gaps to the cup are the same in all versions (0.30 to 0.35 mm at the bottom holder's side posts toward the back).

**873ebf4 narrow side, the pieces that broke off:** ribs beside the board (4.8 mm3): the board's edge chips them 0.3 to 0.9 mm deep out of 5 mm, as in 81d8d13, harmless. Outer wall: cell 1 pushes with up to 142 N into the valley next to it near the bottom (x 2 to 3, y -26, z 6 to 8) and the 1.3 mm wall breaks 1.0 mm deep from outside, not through. The mesh there is too coarse to trust (1.1 mm elements); 7f1f9e0 gets a finer one.

**c490a36, back (ridge rib and thicker cup ends; GPU, 1 run, 2.5 ms): the first version that clearly helps.** Worst 1 % 1,668 (81d8d13 1,955, 8132086 1,350), ceramics 57 / 0 (80 / 3), board 745 g (838). Ports slide 0.59 mm, lid 0.13 mm. The peak is still between the big capacitors (z 42 to 53, 0.69 ms). The top ridges carry 20 to 31 N each and flatten 0.08 mm at most; the rib touches the board only briefly with 40 N, so it reaches the board late (0.15 mm gap in the model). How much comes from the cup ends is not separated.

**Ruled out:** the cup stopping the holders (valleys, low sides and side posts switched off: 2,203, no better). No extra air there.

**7f1f9e0 (all changes together), port-end corner (GPU, 1 run, 3.8 ms):** the groove's inner wall **holds**, nothing breaks there (873ebf4: 2.86 mm3, right through). The bevel, a finer mesh and another element type came together, so part of that can be the mesh. Split under the rim 0.14 mm3, 0.21 mm deep. Lid 0.56 mm, ports 0.30 mm, cells 607 to 919 g, never closer than 0.95 mm, worst 1 % 1,188, ceramics 3 / 0. Board's edge chips the ribs beside it, 4.0 mm3.

New with the finer mesh: a crack in the back valley between the end cell and its neighbour near the floor (x 1 to 4, y -25 to -28, z 4 to 11), 7 mm long, from outside, 0.39 of 1.32 mm left, not through. The same spot as in the narrow side drop of 873ebf4. **Changed:** both outer valleys on the back are filled on the outside in one smooth curve up to z 13 and fade out at z 30 (`valfill()`): 2.4 mm of wall at y 28, 3.6 mm at y 26 instead of 1.3. +1.3 g. Fit checks pass. Not dropped yet.

**Back drop, single suspects switched off in 81d8d13 (to 1.0 ms, worst 1 %; 1,955 as built):** walls between the cells 1,955; soft collars 1,973; ports and board edge off lid and cover 1,757; holders off the cup 2,203; holders, collars and ports 2,142; both old cell gaps back 2,053. No single part explains it. Two combinations are next.

**7f1f9e0, narrow side (GPU, 1 run, 2.5 ms): the cup leaks.** That valley wall breaks **right through** on the side away from the floor (y -25 to -30.5, z 3.7 to 11.5, 9 mm long, open from 1.04 ms, from outside inwards). All versions before have the same 1.3 mm wall there; their meshes were too coarse to show it. Otherwise: lid 0.53 mm, cells 1,261 to 2,273 g, never closer than 0.78 mm, board 1,199 g, worst 1 % 1,715 (1,441 in 873ebf4), ceramics 6 / 0, ports slide 0.60 mm and end 0.29 mm off (0.49, 0.15).

**81d8d13 corner, OpenCourant, to 3.00 of 3.5 ms:** confirms the split under the rim: 0.70 mm deep, 0.75 mm left, 12 mm long, not through, from 2.54 ms (aa37c39 0.40 mm at the same time). Lid 0.57 mm, ports 0.29 mm sideways and 0.28 low, never touching lid or cover. Cells 631 to 994 g, never closer than 0.91 mm, board 863 g, worst 1 % 1,181, ceramics 4 / 0. Screw pull up to 426 N. Top holder pulled past 15 % in 0.94 mm3 at its port-end edge (0.07 in aa37c39). Stopped by the run's own watchdog, which took the real split for a fault; four frames near 0.61 ms are lost.

**Back drop, cause (GPU, 81d8d13, to 1.0 ms):** two things together. The board's port end is braked early, by the lid's flat underside level with the board's edge (part of that force is an artefact of the contact model) and by the holder seats beside the top buttons; and the holder arms reach the cells late. With holder valleys free of the cup, arms at the cells, and lid and cover off the board's edge and ports: worst 1 % 1,416 (1,955). The ports themselves touch nothing before 0.8 ms.
Rib tip 0.03 mm behind the board (c490a36 otherwise): 1,481 (1,668 at 0.12 to 0.15 mm), ceramics 56 / 0.
**Drawn, not released:** rib tip 0.05 mm behind the arms' plane (+-0.1 mm expected; 0.1 mm too long bends the board by about 400 microstrain, hand calculation); lid recessed 0.3 mm over the board's top edge except above the pad's two columns.

## Fault in the drop model found 12-26: the board's edge touched too early
In the corner, narrow side and port-end decks of both packs the board's 1.6 mm edge is a strip of thin shell that shares nodes with the board. The contact then takes the board's thickness and the edge acts up to 0.8 mm too early: in 81d8d13 it pushed on the cup's ribs with 0.55 mm still open (246 N on the side, 154 N in the corner). The back decks have no strip, but since 66e5a15 the lid lies exactly level with the board's edge, which gives a false sideways push there.

- **In doubt, being run again:** board strain, board g and capacitor counts on the narrow side, corner and port end (both packs) and on the flat pack's back since 66e5a15; the chips on the ribs beside the board; everything written above about what bends the board on its back.
- **Stand, as far as checked:** the board-side drops, today's pack on its back. Lid opening, cells and cup cracks probably stand; one corner and one side drop are repeated to check that.
- **Fix:** Gap_max_s and Gap_max_m = 0.01 on the edge contacts (recipe: branch claude/project-thread-jxgje2, c59d251, docs/analysis/2026-12-25-drop-speedup/decks/README.md). In a small OpenCourant test the force then starts at 1.29 of 1.3 mm of air. Nothing may start level with the board's edge.

## Results with the corrected board edge (12-26, GPU)
**Back drop, 1 m.** Worst 1 % / highest board strain in microstrain:

| Version | Worst 1 % | Highest | Middle ahead of the ends at 0.72 ms |
|---|---|---|---|
| 8132086 (1 run) | 1,243 | 1,699 | 0.34 mm |
| 81d8d13 (1 run) | 1,760 | 2,815 | 0.56 mm |
| 81d8d13 + lid recess (1 run) | 1,746 | 2,819 | 0.56 mm |
| **5c4ebb7 (3 runs)** | **1,566** (1,548 to 1,576) | about 2,360 | 0.50 mm |

5c4ebb7 otherwise: 49 to 52 ceramics over 1,000, none over 2,000 (worst 1,780); seal opens 0.14 mm; cells 627 to 708 g; back of the cup whole; under 0.5 mm3 broken. Today's pack: 2,493 and 12 ceramics over 2,000 (OpenCourant, to be repeated with the corrected edge only where its deck has the strip).

- The lid recess does not lower the back figure; it keeps the lid off the board until after the peak and stays for that.
- The holder seats by the top buttons are **not** the cause (81d8d13 with valleys and posts free and arms at the cells: 1,641 with seats, 1,688 without). This replaces what is written above.
- One run each on 5c4ebb7: rear lugs and side posts free of the cup 1,500; also both rib tips at 0.03 mm 1,449, but then the narrow top tip itself presses the board with about 115 N. Not taken: about 4 % gain, a looser holder, and nobody has checked it on the side and corner. A wider tip has no room between C456 and C521 (4.8 mm).

**18f3fad, narrow side (1 run, old edge strip):** the thicker valley wall holds, at least 1.28 mm left, no way through. Lid 0.52 mm (0.16 at the end), ports slide 0.60 mm and end 0.30 mm off. Cells 1,270 to 2,308 g. The ports move with the board, which ends 0.14 to 0.18 mm deeper in the holder; to be looked at again with the corrected edge.

**Chosen for release if its side and corner hold: 5c4ebb7.**

**5c4ebb7, narrow side (GPU, corrected edge, 1 run to 2.5 ms and 1 to 6 ms):** cup whole, no way through, the thick valley wall undamaged apart from 0.14 mm3 of scratches. Lid opens 0.55 mm at most, 0.11 at 2.5 ms. Cells 1,575 / 2,196 / 1,758 / 1,293 g, board 1,927 g, worst 1 % 1,573 microstrain, one spot 3,963 at the board's edge (y 21, z 77, no part near it). Ceramics 26 over 1,000, none over 2,000 (worst 1,612).
**The ports** slide 0.92 mm in the lid (18f3fad with the corrected edge: 0.93), more than the 0.55 to 0.60 mm in the older tables, because the old edge contact held the board. The board swings out on its soft buttons while the lid stays within 0.2 mm of its screws and the cup's front wall bulges by 0.4 to 0.6 mm. Followed to 6 ms, both ports come back to the middle: mean from 3 to 6 ms +0.03 / -0.01 mm, still swinging by about +-0.2 mm. Offsets read at 2.5 ms in the older runs were snapshots of that swing.
Not in the model: the O-rings, the screws' preload, friction under the washers and the 0.45 mm of play in the lid's screw holes. Screws carry up to about 106 N sideways each, more than an M2 screw in plastic can hold by friction, so a real lid would move along with the ports.
Tried and dropped: stops on the lid's underside in front of the board (the lid prints on that face) and an arm on the upper buttons over the ports (the wall it leans on bulges too).

**5c4ebb7, corner on the port end (GPU, corrected edge, 3 runs, 3.8 ms):** the cup holds, no way through anywhere. Lid opens 0.60 mm in all three (0.22 at the end; the rim's lips follow about 0.65). Least wall under the rim 2.11 of 2.36 mm (81d8d13: 0.60 of 1.44), groove wall and valleys whole. Ports 0.51 mm at most. Cells 627 / 996 / 871 / 926 g, board 791 g, worst 1 % 851 microstrain, no ceramic over 1,000 (worst 815). Two earlier tries broke off at 1.4 ms on an unfinished copy of the input file and don't count.
**Released 12-26:** 5c4ebb7 as trial box, dry run and design page. The seal test box files are unchanged. Still to come: narrow side and corner in OpenCourant, board side and port end on the GPU, today's pack with the corrected edge.

## Fair comparison, both packs with the corrected edge (GPU, 1 m)
| | Narrow side: today (2 runs) | 5c4ebb7 (2 runs) | Corner: today (2 runs) | 5c4ebb7 (3 runs) |
|---|---|---|---|---|
| Hardest hit between cells | 6,090 N | none, 0.78 mm apart | 710 N | none, 0.94 mm apart |
| Cells, g | 3,064 / 3,112 / 1,985 / 1,938 | 1,575 / 2,196 / 1,758 / 1,293 | 867 / 827 / 692 / 907 | 627 / 996 / 871 / 926 |
| Board, g | 1,796 | 1,927 | 804 | 791 |
| Board strain, worst 1 %, microstrain | 2,245 | 1,573 | 5,100 | 851 |
| Ceramics over 1,000 / 2,000 | 61 to 66 / 0 | 26 / 0 | 94 to 97 / 31 to 32 | 0 / 0 |

These replace the older narrow-side and corner figures of today's pack (2,548 microstrain and 107 ceramics; 4,483 and 97 / 37). The flat pack isn't better at everything: its board sees 7 % more g on the narrow side, and in the corner drop two of its cells see more g than today's. Broken plastic can't be compared, because the cups are different materials.

**5c4ebb7, narrow side in OpenCourant (to 1.78 of 2.5 ms, after the pack had left the floor at 1.58 ms):** agrees with the GPU over the same window. Lid 0.60 mm in both, same moment and place (0.90 ms, x 12, y 47), read on the lid's own seal line. An earlier 0.55 for this drop used an old line. Ports 0.93 mm. Cells within 1 g, board 1,930 g, worst 1 % 1,444 (GPU 1,459 to 1,466 in that window, 1,570 over the whole drop). The back valley cracks on the inside about 0.24 mm deep in both programs, 2.5 mm or more of wall left, not through. The run stopped because a loose mesh point from that crack flew through a cell; a full-length repeat is queued.
**Corner, lid read again on the right line:** 0.61 mm at most (port side), above 0.60 for 0.07 ms. Ends 0.29, between the rear screws 0.33.
**Board side (GPU, 2 runs):** holds. Worst 1 % 1,379 / 1,365 microstrain, ceramics 4 and 3 over 1,000, none over 2,000 (worst 1,113). Cells 625 to 657 g, board 591 g. Lid 0.22 mm on the port side (ends not measured properly). Ports 0.77 mm in the lid, 0.1 mm at the end; the ports come within 0.11 mm of the cup's front wall, no part of the board touches it.
**Port end:** the GPU solver now agrees with OpenCourant there too (within 0.1 %, runFL_port). 5c4ebb7 follows.

## 5c4ebb7 from all five sides (GPU, corrected edge, 1 m)
| Side | Runs | Lid opens at most | Board strain, worst 1 % | Ceramics over 1,000 / 2,000 | Cup |
|---|---|---|---|---|---|
| Back | 3 | 0.14 mm (old line) | 1,566 | 49 to 52 / 0 | whole |
| Narrow side | 4 | 0.60 mm | 1,570 to 1,575 | 25 to 26 / 0 | no crack through, 2.5 mm left at the back valley |
| Corner on the port end | 5 | 0.60 to 0.61 mm | 841 to 894 | 0 / 0 | no crack through |
| Board side | 2 | 0.22 mm (old line) | 1,365 to 1,379 | 3 to 4 / 0 | whole |
| Port end | 2 | 0.11 to 0.16 mm | 539 to 543 | 0 / 0 | no crack through |

The rim's lips follow about 0.65 mm. Not in the model: screw preload, play in the lid's screw holes, O-rings.

**5c4ebb7, corner in OpenCourant (usable to 3.10 of 3.5 ms, pack turned round at 2.17 ms):** agrees with the GPU. Lid 0.61 mm at 2.1 ms (GPU 0.60 to 0.61), least wall under the rim 2.15 mm (2.11), ports 0.52 mm (0.51), cells 644 / 984 / 842 / 912 g, board 865 g (782 to 834), worst 1 % 935 microstrain (841 to 894), no ceramic over 1,000 (highest 894). Under the rim it only chips, 0.25 mm deep. To watch: 30 mm3 of the lid's edge at the struck corner past 5 % strain (dent), and 0.8 mm3 torn on an inner rib near the cup's floor by cells 3 and 4 (coarse mesh, may not be real). The run ended because loose points from a chip at a front screw ear (26.3, 39.5, 76.2) flew through the pack.

**81d8d13 with the corrected edge (GPU):** narrow side lid 0.63 mm, corner lid 0.64 mm (0.57 with the faulty edge), under the rim 0.68 of 1.40 mm left.

So both hardest drops of 5c4ebb7 are confirmed in both programs.

**Today's pack, port end, corrected edge (GPU, 2 runs):** cells 695 to 701 g, board 1,420 / 1,318 g, floor 2.0 kN, worst 1 % 1,002 / 916 microstrain, no ceramic over 1,000 (highest 903), cells don't touch within 2.5 ms (0.68 mm). 5c4ebb7 there: 625 / 634 / 632 / 619 g, 895 g, 2.6 kN, 539 to 543 microstrain, highest ceramic 396.
Replays of 5c4ebb7 from all five sides are on the replay page (back, board side and port end from the GPU program).

## 27 December 2026: lid readings corrected, five sides repeated

A fault in the GPU solver left some faces out of contact in models above about 2.1 million nodes. It is fixed, and all five drops of 5c4ebb7 were repeated. Figures moved by 1.5 % or less (corner cells up to 4 %).

The earlier "lid opens 0.60 / 0.61 mm" was read on the outer groove wall only. Read at each lip (largest opening, simulated, 1 m):

| Side | Inner lip, mm | Outer lip, mm |
|---|---|---|
| Corner by the ports | 0.67 to 0.75 | 0.44 to 0.50 |
| Narrow side | 0.56 to 0.58 | 0.60 to 0.63 |
| Board side | 0.48 | 0.20 |
| Back | 0.18 | 0.17 |
| Port end | 0.18 | 0.18 |

Limit used: 0.65 mm for a new lip, 0.50 mm for an aged one (estimate). With new lips at least one lip stays shut on every side. With aged lips both let go on the narrow side for about 0.55 ms over 18 mm, and the outer lip is at its limit in the corner. Lid screws with preload and slip are still to be run.

**Later on 27 December, lid screws that hold a preload and can slip (friction 0.2, 0.45 mm play in the holes), one run each.** Largest opening, inner / outer lip:

| Drop | Stiff screws | 100 N preload | 30 N preload |
|---|---|---|---|
| Corner by the ports | 0.75 / 0.50 | 0.74 / 0.49 | 0.73 / 0.49 |
| Narrow side | 0.56 / 0.57 | 0.54 / 0.57 | 0.52 / 0.54 |

The narrow side's earlier 0.58 / 0.63 came from a run without all nodes and is replaced. Aged lips there are both past 0.50 mm for 0.58, 0.40 and 0.18 ms. The rear screws slide 0.36 to 0.56 mm in their holes, and the lid stays up to 0.45 mm shifted in the cup at the end of the corner runs. How far that moves the port seals is still to be read. Largest screw pull 463 N (rear middle). Small chips at the top of the rim in the corner, up to 0.27 mm3, 0.47 of 1.20 mm left. A second OpenCourant corner run to 1.9 ms agrees within 1 % on the board. The board's edge catches on the bottom holder at the lower button hole in 1 of 2 OpenCourant and 1 of 9 GPU runs: keep 865 g and 935 microstrain for design.

## 27 December 2026, afternoon: 61508ef, the new port ring and port cover, all five sides

1 m, simulated, GPU solver, stiff screws, one run each, 2.5 ms (corner 3.5 ms). 5c4ebb7 in brackets. The bare port is in the model, the silicone ring itself is not.

| | Corner by the ports | Narrow side | Board side | Back | Port end |
|---|---|---|---|---|---|
| Floor, kN | 2.0 (2.0) | 3.6 (3.6) | 2.15 (2.02) | 2.09 (2.09) | 2.69 (2.65) |
| Cells, highest, g | 1,000 | 2,180 | 688 (657) | 715 (707) | 640 (634) |
| Board strain, worst 1 % | 895 (854) | 1,427 (1,570) | 1,304 (1,363) | 1,575 (1,546) | 576 (535) |
| Ceramics over 1,000 / 2,000 | 0 / 0 | 28 / 0 (32-34 / 0) | 4 / 0 (6 / 0) | 60 / 0 (50-52 / 0) | 0 / 0 |
| Lid opening, inner / outer lip, mm | 0.69 / 0.47 (0.75 / 0.50) | 0.56 / 0.58 (0.56 / 0.57) | 0.49 / 0.22 (0.48 / 0.20) | 0.19 / 0.19 (0.18 / 0.17) | 0.18 / 0.17 (0.18 / 0.18) |
| Furthest a port slides, mm | 0.49 (0.49) | 0.74 (0.93) | 0.65 (0.76) | 0.63 (0.60) | 0.12 (0.08) |
| Ports off centre in the last 0.5 ms, mm | 0.24-0.41 | 0.33-0.49 | 0.02-0.16 | 0.27-0.41 | 0.04-0.12 |
| Cover off the lid round the ring, most, mm | 0.04 | 0.16 | 0.10 | 0.13 | 0.08 |

No crack through into the pack and no two cells touch on any side. On the narrow side the lip groove's OUTER wall cracks almost through at one spot (15.4, 49.2, 76.4): about 0.1 mm of 1.0 left in all four runs, and the same in 5c4ebb7. The inner wall is whole.

**Where the ports come to rest.** The narrow side again for 8 ms, six screws with 100 N preload that can slip: ports 0.76 mm off at most, 0 to 0.11 mm at 3.5 to 5 ms, then a slow swing up to 0.33 mm, and 0.16 to 0.22 mm in the last 0.5 ms (5c4ebb7 after 3.5 ms: 0.04 to 0.17 on average, at most 0.24). No contact holds them off centre; only a few newtons are left on the board. The ring, which is not in the model, should push back with 11 to 20 N at 0.25 mm (hand formula, 50A). The 7 x 2 ring lets go at about 0.43 mm, so it may open for 1 to 2 ms during the hit and should seal again after it. Lid 0.55 / 0.58 mm.

Small spot to round off in the next version: the inner corner where the port cover's flange meets its frame (23.1, 0.1, 83.1) yields a little in three drops (at most 0.063 mm3 over 5 %).
**Repeats (evening): three runs per side, all close to the first.** Better lip: corner 0.465, narrow side 0.565, board side 0.21, back 0.17, port end 0.17 mm. Narrow side: ports 0.735 to 0.751 mm, 24 to 28 ceramics over 1,000 (highest 1,295). (An earlier note said the groove's outer wall cracked through in 1 of 4 runs. That was measured down the rim's skin, not across the wall.) Corner without the back screw: 0.735 / 0.483 mm against 0.690 / 0.466 with it, so the screw stays. A longer corner run with slipping screws: the ports end 0.06 to 0.12 mm off.

A rounded corner in the port cover (above) is not drawn yet.

## 27 December 2026, night: 30d969d, thicker walls round the rim lips

Only the cup and the root of the soft lips changed. Outer groove wall 1.6 mm instead of 1.2 at both narrow ends (bd5a2a1), inner groove wall 1.25 mm instead of 0.65 to 0.85 at the two outer back valleys, where the rim's inside also leans back 0.25 mm now (30d969d). 1 m, simulated, two normal runs a side plus quick ones; 61508ef in brackets.

| | Narrow side | Corner by the ports |
|---|---|---|
| Inner groove wall left, thinnest | whole (0 of 0.68 at (3.2, -26.8, 76.9)) | 0.55 of 0.62 (0.60 of 0.68) |
| Outer groove wall left, thinnest | 0.33 of 1.40, 0.55 with a finer cup mesh (0.10 of 0.93) | 1.15 of 1.60 (0.68 of 1.00) |
| Lid opening, inner / outer lip, mm | 0.54 / 0.55 (0.57 / 0.59) | 0.70 / 0.47 (0.69 / 0.47) |
| Furthest a port slides, mm | 0.74 (0.75) | 0.50 (0.50) |
| Board strain, worst 1 % | 1,445 (1,429) | 926 (901) |
| Ceramics over 1,000 / 2,000 | 26-30 / 0 (24-28 / 0) | 0 / 0 (0 / 0) |

The bigger rib chip of bd5a2a1's corner run (2.12 mm3 at (16.9, 21.7, 7.6)) did not come back in three runs (0.60). Not run for this version: board side, back, port end, slipping screws. Still the weakest spot: the outer groove wall at x 7 to 17, z 76.4, at the groove's bottom corner. A small radius there may help more than extra thickness.

## 28 December 2026: 84753bd, the final nylon top holder with its clips in one piece

**An earlier table for dd7f590 stood here and is withdrawn.** The slot round each clip's thin leg was 0.05 mm wide, as small as the mesh tolerance, and the mesher filled it. All drops of 039d6dc, dd7f590, d7cea49 and 38d5d0a therefore had legs fused to the holder, fully or in part. A real powder-bed print would have fused them too.

84753bd against 30d969d: the assembly fixes (assembly-check/README.md), 0.5 mm slots round the legs, a deeper and wider bar behind the ports, everything else round the clips solid. 1 m, simulated, normal mesh. The legs are bodies of their own, tied at the root, with contact. PA12 holders, PETG cup, lid and cover.

| | Board side, 2 runs | Narrow side, 2 runs | Corner | Back | Port end |
|---|---|---|---|---|---|
| Compared with | f5374c8 | 30d969d | 30d969d | 61508ef | 61508ef |
| Ports slide, mm | 0.740 / 0.727 (0.795 / 0.774) | 0.695 / 0.802 (0.743 / 0.742) | 0.473 / 0.553 (0.455 / 0.497) | 0.607 / 0.615 (0.621 / 0.629) | 0.154 / 0.145 (0.124 / 0.123) |
| Better rim lip opens, mm | 0.224 (0.222) | 0.566 (0.537) | 0.509 (0.473) | 0.157 (0.172) | 0.182 (0.172) |
| Board strain, worst 1 % | 1,371 (1,587) | 1,675 (1,445) | 847 (926) | 1,535 (1,572) | 519 (576) |
| Ceramics over 1,000, worst | 0, 972 (19, 1,184) | 10-11, 1,427 (26-30, 1,340) | 0, 874 (0, 942) | 62, 1,779 (59-60, 1,771) | 0 (0) |
| Outer groove wall left | | 0.73 of 1.33 (0.33) | 0.98 of 1.58 (1.15 of 1.60) | | |

f5374c8 is the same holder without the deeper bar.

- **Where the port slide comes from:** in the board-side drop the bar behind the ports bowed about 0.3 mm between the clips and pushed the board along. The deeper bar takes about 14 % off that bow (the static check in beamfe.py had promised a third).
- **The clip legs are fine now:** at most 5 % of a slice past 2 % strain, at the root, on the narrow side.
- **Price of the deeper bar:** C403, just below its lower edge, goes from 1,078 to 1,427 on the narrow side. A bevel on that edge near |y| 10 might help, not tested.
- **Compared with 61508ef on the board side** (loose clips, 0.65 mm) the ports slide about 0.09 mm further.
- **Worn rim lips** (about 0.50 mm, estimated) would let go for a moment on the narrow side and are at their limit in the corner. New ones (0.65) hold everywhere.
- Stiffer collars round the clips (KCX = .45) gained nothing on the board side. Not used.
- The holders can't break in the model. After a real drop, look at the bar over the two middle cells (52 MPa in the corner, 0.04 mm3 past 10 % strain) and at the clips.
- The O-rings, the screws' preload and the play in their holes aren't in the model.

## 28 December 2026, night: PETG holders, parts that can crack, final version 066bf26

Up to here the holders were nylon that couldn't break in the model, and the lid and port cover couldn't break either. PETG now breaks at 5 % in every direction (the lid and cover at 8.6 %, the maker's figure along the layers, in the 066bf26 runs). 1 m, simulated, one run per side.

| | Narrow side | Corner | Back | Port end | Board side |
|---|---|---|---|---|---|
| Version | 066bf26 | 066bf26 | 066bf26 | 066bf26 | 066bf26 |
| Both holders in one piece | yes | yes | yes | yes | yes |
| Ports slide, mm | 0.952 / 0.962 | 0.761 / 0.816 | 0.624 / 0.620 | 0.092 / 0.087 | 0.925 / 0.922 |
| Better rim lip opens, mm | 0.550 | 0.522 | 0.141 | 0.171 | 0.180 |
| Board strain, worst 1 % | 1,367 | 904 | 1,642 | 564 | 1,557 |
| Ceramics over 1,000, worst | 11, 1,194 | 0, 839 | 63, 1,853 | 0, 454 | 5, 1,076 |
| Lid | specks at the edge | 5.3 mm3 of chips at the edge | 0.04 mm3 | whole | small tear inside the web between the ports, stops (run to 3.5 ms, about 90 % left) |

- **Holders:** in the corner drop the outer cell slides about 3 mm along its neighbour whatever holds it. A stiff PETG holder that ties them together tears. The top holder now ends beside the outer cells, a TPU ring sits on each, and two TPU plugs replace the hard clips.
- **Lid:** the first corner run with a lid that can break (0c03cd8) split it across the lips, from the underside, because the bumper bent the unsupported plate over the outer cell. The nylon version most likely had the same fault. Three ribs across each end halve the peak stretch there.
- **Groove wall:** the narrow-side drop left 0.3 mm of its outer wall. It cracked from the outside, because the top bumper pressed on it. With 0.7 mm of room in the bumper nothing breaks there. A sloped groove foot alone didn't help.
- **Lid screws:** the lid slid on the cup in its 0.45 mm of screw play. With 0.2 mm the ports settle about 0.24 mm off after a long corner run (78c2fa1), down from 0.42.
- **End pads in the cup** took 0.04 mm off the port slide but opened the better lip 0.05 mm more. Left out.
- **Long corner run (8 ms, slipping screws):** ports settle about 0.13 mm off (0.24 in 78c2fa1, part of the gain could be chance). The better lip opens 0.616 mm instead of 0.522 with fixed screws, so tight screws matter most for the rim seal. The top of the groove's inner wall chips at the landing corner, 0.18 of 0.62 mm left at the top, whole at the foot.
- Possible later: 0.5 mm radius at the inside edge of the port cover's web (23, 0, 82), where it chips a little on three sides.

### Checks of 066bf26 (12-29)

- **Repeats:** corner and narrow side ran three times each. Both lips open together 0.51 mm in the corner and 0.55 to 0.56 mm on the narrow side. Inner lip alone 0.66 / 0.55 to 0.56, outer lip alone 0.52 / 0.59 to 0.60. Ports 0.76 to 0.82 / 0.95 to 0.96 mm. Holders, cup, lid and cover in one piece every time.
- **Second program:** OpenCourant ran the corner and agrees up to 2.05 ms: floor 2,159 against 2,143 to 2,144 N, hardest-hit cell 819 against 818 to 822 g, board 801 against 777 to 780 g, inner lip 0.66 against 0.64 mm, outer lip 0.52 in both, main cracks in the same places. Then its calculation blew up, so the force peak, the widest lid opening and the last cracks rest on the GPU solver alone.
- **Thin spots that crack through without anything coming loose:** five in the corner drop, seven on the narrow side. Top holder: (21, 16.9, 78.1), (5.7, 21, 78.1), (22.6, 21.4, 71.9), (21.5, -21.3, 72.1), (20.1, 19.8, 72.6), (23.1, 11.1, 65.9). Bottom holder: (18.6, 17.8, 6.0), (15.2, 21.3, 5.9), (15.6, -21.5, 6.1), (23.2, 15.1, 8.8). Look there after a real drop.
