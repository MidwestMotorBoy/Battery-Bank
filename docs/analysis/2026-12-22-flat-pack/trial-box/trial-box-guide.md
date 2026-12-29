# Full-size trial box (2026-12-23, new port cover, lid and holders 2026-12-27)

**What changed on 28 December, evening.** Everything is PETG and TPU now, and nothing at the holders needs glue. Two soft snap plugs replace the hard snap clips, because the clips broke in the simulated drops. The top holder now ends beside the two outer cells, and a soft ring sits on each of those instead. The port cover's holes are 0.2 mm wider all round, so the ports don't bump them in a drop.

**Don't mix these parts with older files.** The cup, rim lips, lid, port cover, cell pad and holders all changed. Only the two dots in the cup are the same as on the afternoon of December 28.

The real flat pack box at full size, to build once with dummy cells before any real cell goes in. Print the seal test box first: it's quicker, and it tells you which port opening fits.

The holders and cup are sized for Linkdata 70P cells (21.35 +-0.15 x 70.8 +-0.2 mm). BAK 65E cells are wider and need the older version (529af6c).

The files load and slice in Bambu Studio 2.8. Times are for an X1 Carbon with one nozzle, so your H3C should be faster. Nothing here has been printed yet.

Load PETG as filament 1 and TPU as filament 2. The soft parts are already named and set to filament 2, but check the part list before you print. Supports are already switched on for the parts that need them, so leave them off everywhere else. If you want softer TPU for the rim lips than for the rest, add it as filament 3 and move the lips to it.

| File | What's in it | Time |
|---|---|---|
| `trial_box.3mf` | Cup with its two soft rim lips and two soft dots, lid, port cover with its soft pad, soft pad under the cells with its two columns | 6 h 30 min |
| `../quick-prints/dry_run_core.3mf` | Both holders, four dummy cells, four soft snap plugs (two spare), two soft rings for the outer cells, six soft buttons (two spare) | 3 h 40 min with supports |

The bumpers and side strips have their own folder, `../bumpers`. You don't need them for a fit or water test, only for a real drop test.

## Print
- Same settings as the seal test box: PETG and soft TPU, 0.4 mm nozzle, 0.2 mm layers, 5 walls, 100 % fill. Plain PLA is fine if you only want to check the fit.
- The cup prints open side up, with no supports. The lid prints inner face down on a smooth plate.
- The port cover prints upside down together with its soft pad. Turn supports on for this piece only: under the two screw arms, inside the port window and under the lip at the front edge. All three are easy to reach.
- The bottom holder needs supports too, 3 mm high under its plate. The top holder needs them only in the two shallow pockets round the plug holes, 0.65 mm high.
- The snap plugs print standing up, with a brim. The soft rings print flat. Both are drawn for 95A TPU, like the buttons.

## Build it
1. Run a 1.6 mm drill bit (1/16 inch also works) through the screw holes by hand, because small holes usually print too tight for M2. Go 9 mm deep in the cup's five holes and only 2.9 mm in the lid's boss behind the ports, which is closed at the bottom. Then run a 2.4 mm bit (3/32 inch) through the five holes in the lid, so the screws pass through without biting. Don't go larger: those screws keep the lid from sliding on the cup in a drop.
2. Follow the build steps on the [3D page](https://claude.ai/artifact/Rx1D29BBRCYbDvk4nPZB47), with dummy cells and a spare, unpowered board. After the nickel, lay a soft ring on each outer cell, with its tab in the shallow pocket of the top holder. Push a soft plug through each tab into the holder until it clicks.
3. Put the soft pad in the cup, columns up, click the lid onto the core, then slide the core in. The lid clicks onto the two soft plugs. Lift the core by the lid to check that they hold. The core should slide in by hand. If it sticks, look for rub marks on the blocks beside the board and on the back corners near the floor, and sand those.
4. Take the red ring off both ports. Drop a lightly greased silicone O-ring (7 x 2 mm) into the funnel round each port. Start the three back screws and leave them a turn loose. Press the front of the lid all the way down and hold it. Put the port cover's lip under the front edge of the cup, then roll the back of the cover down until it sits flat. The lid's front edge slides into the slot in the cover. Press on the back of the cover and fit the M2 x 5 with a 0.8 mm thick washer in the hole behind the ports first. Use no longer screw there. Then fit the two front screws. The five lid screws are M2 x 12, with a 6 mm washer under each head. Tighten them all a little at a time. Check now and then that they're still tight: in the simulated corner drop, loose lid screws let the rim seal open 0.62 mm instead of 0.52 mm.

## What to write down
- Whether the port cover rolls in by hand, and whether it then holds the lid down without a gap. The lip has 0.15 mm of play.
- Where it stuck, and what you had to sand.
- How hard the two middle cells push into the holders. They go in tighter than the outer two on purpose: small ridges on the rib behind the board press on them (my estimate is about 35 N per ridge, five ridges per cell).
- Whether the board's top edge touches the lid once the box is closed.
- How hard the lid clicks onto the soft plugs and comes off again, and whether the plugs stay in the holder. If they are too tight or too loose, tell me which, and I'll change the beads.
- How hard the soft buttons go in, and whether they hold the board while you solder.
- Whether the board rattles when you shake the closed box.
- Whether both USB-C plugs click in fully.

For the real pack, print the two holders in PETG on your H3C, with 5 walls and 100 % fill. Don't use PLA there, because it softens at about 60 °C and sits right on the cells. PETG or PLA is fine for this trial.
