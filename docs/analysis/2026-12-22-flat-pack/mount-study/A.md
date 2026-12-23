# Direction A: no metal, plastic posts through the four slots

## Best idea: "valley carrier" with four posts and two click-on clips
**How it works.** One printed bar lies in the valley between the two middle cells. It carries all four posts, so their spacing always matches the board. Its two ends are tongues that sit in tunnels in the top and bottom holders and slide along z. The board drops onto the posts. One printed fork clip per end pushes straight on: its prongs open 0.45 mm and snap into grooves in the posts. With the lid on the bare core, board and carrier find their height together, and an epoxy bead in the gap at each end then sets.

**Files:** `best_idea.png`, `carrier.py`, `check2.py`, `fe2.py`, `stl/`.

**Conductive parts:** none. Plastic to cell 0.13 mm at the closest. Clips touch only solder mask, within 2.3 mm of the hole centre.

**Shorts.** Single fault: no path through the mount. Double fault: none from the mount. If a clip opens, the cup stops it after 0.5 mm (top) or 2 mm (bottom).

**Sizes.** Posts 2.4 x 2.0 mm (upper), 2.4 x 1.7 mm (lower, so heat growth and print scale fit). Grooves 0.5 mm deep each side, neck 1.4 mm. Prongs 1.0 x 1.2 mm, 6.5 mm long, bending strain about 1.6 %.

**z:** float +-0.4 mm top, +-0.8 mm bottom. The beads are only pressed on, so weak glue adhesion to nylon does not matter.

### Load path at the 330 N worst case (estimates, coarse linear stress model; PA12 about 48 MPa in tension)
| Direction | Path | Result |
|---|---|---|
| +x (off the holder) | clip ledge, neck, carrier, tongues, holders | neck 29-35 MPa; ledge pressure 46-54 MPa; carrier 31 MPa max; margin 1.4 on the neck, about 1.0-1.2 on the ledge |
| -x | board on the carrier plates and holder pads, then cells | low stress |
| +z | board edge on the lid | about 5 MPa |
| -z | posts, carrier, bead, bottom holder | posts 40 MPa max, tongue 42 MPa; bead about 7 MPa |
| +-y | posts, plus the top holder's shoulders | posts 40 MPa typical, 68 at a corner (earlier version) |

**The holders needed work too.** Pulling 330 N in +x, the front pads of today's holders hang on a 1.2 mm plate. I added a band over both cell crowns. In my model the top went from 66 mm of movement (it fails) to 2.8 mm at 42 MPa typical, 65 worst. The bottom gives 1.9 mm, 50 typical, 75 worst. It leaves out cells and strips, so trust only the comparison. **This matters for any mount that pulls on these pads, screws included.**

### Clashes
No overlap with cells, strips, cup, gel or board parts; the core slides into the cup. Closest: clip to L502 0.12 mm, clip to cup 0.54 mm, holder to USB solder legs 0.23 mm. The top holder just touches a wire (widen that notch).

### Assembly
1. Fit the carrier between the holders when they go on the cells (before welding if the strips block it).
2. Put slow epoxy in the two gaps; cover each with a strip of Kapton so it can't glue the board.
3. Drop the board on, click on two clips.
4. Put the lid on, let it set, take it off, solder the wires.

**Rework:** snip the clips (0.12 g each, print spares), lift the board. The posts stay at the right height for next time. The carrier itself does not come out.

**Printing:** MJF is the right process for the carrier. In PETG it must lie on its side so lines run along the posts; the grooves then need support and come out rougher. Print clips with three jaw heights, keep the tightest.

**Buy:** epoxy, Kapton tape. **Extra weight:** 2.9 g printed, minus the screws and nuts.

**What could go wrong:** a groove printed 0.2 mm shallow loses 40 % of its ledge; 0.1-0.2 mm of play may rattle; epoxy set at the wrong height means a new carrier.

**Scores:** safety 10, strength 6, ease 7, tolerance 7, rework 8.

## Runner-up: same carrier, heat-staked tips
Melt each tip into a 4 mm head with a soldering iron. Full 4.1-4.8 mm2 post, head pressure about 11 MPa, twice the margin. But that is 200+ C about 2.5 mm from small parts, and rework means cutting the heads off. Scores: 10 / 8 / 5 / 8 / 4.

## Rejected
| Variant | Why |
|---|---|
| Posts grown on both holders | Upper needs +-0.3 mm: 1.6 mm thick at most. Lower needs about +-0.6: 1.0 mm, 2.4 mm2, 35 MPa in tension before any groove |
| Split post with snap barbs | 0.3 mm overlap per side: 69 MPa, gone with a 0.2 mm print error |
| Quarter-turn cap | Overlap only 0.35 mm per side |
| One-sided hook, slide to lock | Off-centre pull: about 130-150 MPa in the neck |
| Glued caps | About 120 N on paper, but adhesion to PA12 is uncertain |
| Two post blocks on holder rails | Rails hang free: 5.5 mm movement, 177 MPa |

## Biggest doubt
The clip ledge: 0.45 mm of overlap per side, at the edge of what a 0.4 mm nozzle or MJF repeats, with little margin at 330 N. This overlap also breaks the brief's 0.8 mm rule. Print one post and clip and pull it: it should hold 85 N, better 130.
