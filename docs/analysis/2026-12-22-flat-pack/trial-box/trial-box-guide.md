# Full-size trial box (2026-12-23, new port cover, lid and holders 2026-12-27)

**Files from before December 28 are out of date, for every part except the pad under the cells.** The assembly check found spots that were too tight: the port cover rolls in with more room, the snap clips have looser holes and get glued in, and the soft dots in the cup moved out of the way of the buttons. **Snap clips again on 28 December, 1 PM Chicago time:** their thin leg is 0.2 mm thinner, because its slot had only 0.05 mm of room and a print can lose more than that. If you printed older clips, print only the clips again. The other parts are the same. What changed before that, on December 27: The port cover is stiffer now, with a short extra screw at the back, and the lid has a tongue that fits into it. The old cover would have lifted off the port rings. The cup and its rim lips are from December 27, 9:20 PM: the groove under the lips has thicker walls at both narrow ends and at the two outer valleys on the back, because those walls broke or nearly broke in the simulated narrow-side drops. Print the cup and the lips from the same file set, because the groove changed with them. The seal test box has the new cover and lid too.

The real flat pack box at full size, to build once with dummy cells before any real cell goes in. Print the seal test box first: it's quicker, and it tells you which port opening fits.

The holders and cup are sized for Linkdata 70P cells (21.35 +-0.15 x 70.8 +-0.2 mm). BAK 65E cells are wider and need the older version (529af6c).

Nothing here has been printed or opened in Bambu Studio yet. Times are from PrusaSlicer with generic settings.

| File | What's in it | Time |
|---|---|---|
| `trial_box.3mf` | Cup with its two soft rim lips and two soft dots, lid with the soft collars for its two snap clips, port cover with its soft pad, soft pad under the cells with its two columns | About 5 h 40 min for the cup, 1 h for the lid, 30 min for the rest |
| `../quick-prints/dry_run_core.3mf` | Both holders, four dummy cells, four snap clips (two spare), six soft buttons (two spare) | About 4 h |

The bumpers aren't in here. Their size can still change with the drop runs.

## Print
- Same settings as the seal test box: PETG and soft TPU, 0.4 mm nozzle, 0.2 mm layers, 5 walls, 100 % fill. Plain PLA is fine if you only want to check the fit.
- The cup prints open side up, with no supports. The lid prints inner face down on a smooth plate.
- The port cover prints upside down together with its soft pad. Turn supports on for this piece only: under the two screw arms, inside the port window and under the lip at the front edge. All three are easy to reach.
- The bottom holder needs supports too, 3 mm high under its plate.

## Build it
1. Run a 1.6 mm drill bit (1/16 inch also works) through the screw holes by hand, because small holes usually print too tight for M2. Go 9 mm deep in the cup's five holes and only 2.9 mm in the lid's boss behind the ports, which is closed at the bottom.
2. Follow the build steps on the [3D page](https://claude.ai/artifact/Rx1D29BBRCYbDvk4nPZB47), with dummy cells and a spare, unpowered board.
3. Put the soft pad in the cup, columns up, click the lid onto the core, then slide the core in. The two snap clips have to be glued into the top holder before the cells go in, with a drop of superglue at each head. Put a second small drop round the thick leg where it comes out of the top. Without it the clips bend in a drop and the ports slide further. Without glue the lid pushes them down instead of clicking on. The core should slide in by hand. If it sticks, look for rub marks on the blocks beside the board and on the back corners near the floor, and sand those.
4. Take the red ring off both ports. Drop a lightly greased silicone O-ring (7 x 2 mm) into the funnel round each port. Start the three back screws and leave them a turn loose. Press the front of the lid all the way down and hold it. Put the port cover's lip under the front edge of the cup, then roll the back of the cover down until it sits flat. The lid's front edge slides into the slot in the cover. Press on the back of the cover and fit the M2 x 5 with a 0.8 mm thick washer in the hole behind the ports first. Use no longer screw there. Then fit the two front screws. The five lid screws are M2 x 12, with a 6 mm washer under each head. Tighten them all a little at a time.

## What to write down
- Whether the port cover rolls in by hand, and whether it then holds the lid down without a gap. The lip has 0.15 mm of play.
- Where it stuck, and what you had to sand.
- How hard the two middle cells push into the holders. They go in tighter than the outer two on purpose: small ridges on the rib behind the board press on them (my estimate is about 35 N per ridge, five ridges per cell).
- Whether the board's top edge touches the lid once the box is closed.
- How hard the soft buttons go in, and whether they hold the board while you solder.
- Whether the board rattles when you shake the closed box.
- Whether both USB-C plugs click in fully.

For the real pack, get the two holders in nylon (PA12) from a print service. Don't order them yet. The nylon top holder will have the two snap clips built in, so there's nothing to glue, but I'm still changing the gaps round the clips so a service can print them. In PETG both cracked in the simulated 1 m corner drop. PETG or PLA is fine for this trial.
