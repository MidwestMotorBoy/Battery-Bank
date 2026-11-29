# Ground-up layout experiment

An experimental, script-built re-layout of the Monolith P0 board.

**Which board is which (2026-11-13).** The experiment branch was merged to `master` in PR #66, Logan chose on
2026-11-10 to keep it there, and on 2026-11-13 he chose it as the design. `hardware/Production/Monolith.kicad_pcb`
on `master` is therefore this board (after the second fix pass, commit dd34285), called the script-built board in
the rest of the repo. A cleaned-up version of it (cleanup pass of 2026-11-11) is in open PR #68 (branch
`claude/project-thread-ploune`); it reaches `master` only if that PR is merged. The earlier hand-routed board, which
Logan approved on 2026-10-30, is the same file at commit `8dd9eb6`
(`git show 8dd9eb6:hardware/Production/Monolith.kicad_pcb`) and is history. This file is the record of the
experiment as it ran: in the tables below "current board (master)" still means that hand-routed board, as it was
when the comparison ran, and the verdicts ("still build his board first") predate Logan's decision.

**Redone for this board on 2026-11-13:** the renders, plots and layers PDF in `docs/hardware/`
(`docs/hardware/board_pictures.py`), the board data in the mechanical model (a KiCad STEP export through
`hardware/mechanical/board/board_from_step.py`; all 129 enclosure checks pass), the model pictures, the viewer and
the STEP set. **Not yet done:** a review in KiCad (the board has been checked by script and solver only), the order
package (`../jlc/ORDER-NOTES.md`; the hand-routed board's package is in `../retired/jlc-hand-routed/`), and reruns of
the drop and thermal studies in `docs/analysis/` with this board's part positions and copper.

The schematic, project file, design rules, stack-up, outline, holes, USB-C connectors, wire pads, NTCs, antenna
module, the back-side parts and L401/L501 are unchanged, so the board drops into the same cup. Every other part was
placed again and all copper was drawn again.

## Pre-order tweaks (2026-11-29)

Nine small fixes from the 2026-11-29 pre-order review, made on the board of the clean-up pass below with one script
for the schematic and one for the board. One resistor is new (R127), three parts moved or turned (C451, C551, C313),
52 track segments and 6 vias went, 37 segments, 4 vias and 2 small zones came. The record, the pictures and the
checks are in [`preorder/README.md`](preorder/README.md).

| | Before (after the clean-up pass) | After |
|---|---|---|
| Footprints / track segments / vias | 289 / 2598 / 949 | 290 / 2583 / 947 |
| DRC errors / unconnected / parity / warnings | 0 / 0 / 0 / 17 | 0 / 0 / 0 / 9 |
| 16 power path resistances, hot loops, coupling | | unchanged (port 2 5 V buck loop 0.392 to 0.387 nH), see `preorder/README.md` |

## Track clean-up pass (2026-11-17)

After the straightening pass below, the tracks still met in blobs, overlapped, changed width inside a run and left
pads at odd angles. This pass redraws the track segments in place so that every end is exactly on the end it joins,
on a via centre or on a pad centre, every piece is at 0, 45 or 90 degrees, nothing lies on top of anything, and a
run has one width. Only track segments changed; every net joins the same pads and vias. The record, pictures,
checks and what is left are in [`clean1/README.md`](clean1/README.md); the tools are in `clean1/tools/`.
It is on branch `claude/project-thread-ywc27l`, which also holds the straightening pass, and reaches `master` only if
that branch is merged.

| | Before (after the straightening pass) | After |
|---|---|---|
| Track segments | 3430 | 2598 |
| Track ends that only touch by overlapping copper | 550 | 24 |
| Pieces of one net on each other or crossing without a node | 86 | 0 |
| Segments off the 45 degree grid | 629 | 5 (the RF path, not touched) |
| Width changes in the middle of a run | 103 | 16 (forced necks on power and gate-drive tracks) |
| Nets drawn in one width, of 149 | 74 | 126 |
| DRC errors / unconnected / parity / warnings | 0 / 0 / 0 / 22 | 0 / 0 / 0 / 17 |
| Pads, vias, zones, rule areas, outline | | identical (`boarddiff.py`) |
| Path resistance, Kelvin taps, loops, coupling | | unchanged within 0.01 nH on the hot loops and 0.6 mV on coupling, see `clean1/README.md` |

## Straightening pass (2026-11-16)

A pass over the signal tracks of the board above that takes out kinks, staircases, jogs and small detours **in
place**. It is not a re-route: every net keeps its pads, branches, vias, layers and widths, and no part, via, zone
outline or rule moved. It is on branch `claude/project-thread-4819o2` and reaches `master` only if that branch is
merged. The record, numbers and pictures are in [`kink1/README.md`](kink1/README.md).

| | Before (master b254c5e) | After |
|---|---|---|
| Track segments on the board | 4366 | 3430 |
| Segments shorter than 0.2 mm | 1196 | 732 |
| Bends, the 149 nets routed as tracks | 3152 | 2195 |
| Track length, all tracks | 3560.2 mm | 3490.4 mm |
| Nets changed | | 63 (165 runs drawn again) |
| DRC errors / unconnected / parity / warnings | 0 / 0 / 0 / 22 | 0 / 0 / 0 / 22 |
| Pads, vias, zones, rule areas, outline | | identical (`topocheck.py`, `boarddiff.py`) |
| Path resistance, Kelvin taps, hot loops, gate loops, coupling | | unchanged or better, see `kink1/README.md` |

**The tool.** `straighten.py` reads a board dump (`dumpgeo.py`) and cuts every net on every layer into *runs*: the
track between two fixed points. Fixed points are track ends, T-junctions (also a track ending on the middle of
another, and two tracks of a net crossing), vias, pads, and every place where the width changes. A run is then
pulled tight like a rubber band between its fixed points: between any two corners of the run it tries a straight
piece, the two one-corner shapes and the corner where the two outer directions meet, all at 0, 45 or 90 degrees, and
keeps a replacement only if all of this holds:

- not longer, not more bends, not more total turning, no new corner sharper than 90 degrees, and better in one of them;
- every clearance of the board's rules is met (0.15 mm, 0.25 mm to the high-current class and to its via barrels,
  0.2 mm to holes, 0.25 mm to the edge), or where the old track was already closer, not closer than it was;
- it stays in the same channel: the area between the old and the new path holds no pad, via, hole or track, so the
  run still passes every obstacle on the same side and the branches at a junction keep their order;
- it enters no rule area, and puts no more track inside a drawn power pour of another net than before;
- the pours it crosses keep every connection (free room test at the pour's clearance plus half its minimum width).

Among shapes that save the same length (within 0.05 mm) it takes the one that moves the track least. The width
of a run never changes, because a width change is a fixed point. `straighten_apply.py` then removes and adds the
track segments in KiCad and refills the zones.

**Nets it never alters** (they are obstacles only; the list is `PROTECT` at the top of `straighten.py`): the net
classes HighCurrent, Power, GND, Kelvin and GateDrive (PACK_P, the cell taps, VBUS, PPHV, the switch nodes, the
rails, every sense tap, the gate drives); every net with a pour; every net with a track on a ground-plane layer
(In1, In4); the USB data pairs; the RF path; EN_5V1 and the other nets that fix pass 2 moved on the coupling
solver's word (port 1 I2CC_SCL, port 2 SBU_FLT, TS4, the two charger feedback nets); and the two gate-driver
supplies DRV_SUP. Two of these were learned in this pass: straightening port 1 I2CC_SCL took it from 4.0 to 17.5 mV
per switch edge, and straightening DRV_SUP raised its pick-up from the switch nodes by up to 3.5 fF.

**To run it again** (KiCad 10 in Docker, python 3 with shapely on the host):

```
./straighten.sh /tmp/kink            # dump, straighten, apply + refill, full-rule DRC, topocheck, pourcheck, boarddiff
                                     # options are passed on: --only=regex --skip=regex --maxmove=mm --protect=file.json
cp /tmp/kink/out/Monolith.kicad_pcb ../Monolith.kicad_pcb      # only after the checks below
cd compare
PCB=/tmp/kink/out/Monolith.kicad_pcb TAG=new python3 tidy.py; python3 tidycmp.py kink new
./runfix.sh /tmp/kink/out/Monolith.kicad_pcb new; python3 gmerge.py new; python3 cmpsum.py kink new
```

`straighten.sh` writes nothing in the repo. On the board as committed it finds nothing more to do (0 runs).
`topocheck.py` fails (exit 1) if a pad, via, zone, rule area or the outline differs, a protected net changed, a new
segment is off the 45 degree grid, or a net's track graph, joined pads, widths or layers differ. `pourcheck.py`
lists pour area, pieces and lost links per pour; DRC does not see a pour that lost an island. `cmpsum.py` puts the
solver results of two tags side by side; a line that moved is the finding. `kinkpic.py` and `sigpic.py` draw the
pictures.

**Not redone for this board:** the order package in `../jlc/` (made 2026-11-14 from the board before this pass; its
copper gerbers no longer match, while no part, hole or via moved, so BOM, placement and drilling are the same):
rerun `../jlc/make_package.sh` before ordering. The renders and layer plots in `docs/hardware/` also show the
board before this pass. No person has reviewed the result in KiCad.

## Second fix pass (2026-11-10, evening)

The board is now the third version. The second pass took the four open items of the first fix pass
(commit ffb0dde): the charger feedback pins, four other signals over 10 mV per edge, the sense pairs, and the two
long tracks in the In4 ground plane. Three were closed and the fourth was tested and left.

| Check | Current board (master) | Ground-up, first version | After fix pass 1 | After fix pass 2 |
|---|---|---|---|---|
| DRC errors / unconnected / parity | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| DRC warnings | 16 | 20 | 23 | 22 (12 narrow connections, 9 silkscreen, 1 text height) |
| Vias / ground vias | 862 / 232 | 875 / 202 | 960 / 219 | 949 / 219 |
| Charger hot loops, four | 0.54 to 0.67 nH | 0.66 to 1.03 nH | 0.50 to 0.56 nH | 0.50 to 0.56 nH |
| Gate-drive loops, sum of eight | 49 nH (3.0 to 8.6) | 72 nH (5.0 to 14.1) | 44 nH (3.3 to 8.0) | 44 nH (3.3 to 8.0) |
| Coupling from all switch nodes into signals | 0.36 pF | 2.43 pF | 0.53 pF | 0.39 pF |
| Signals that take over 10 mV from one edge | 2 | 14 | 8 | 2 |
| Charger feedback pins, step per edge, port 1 / port 2 | under 0.1 / under 0.1 mV | 41 / 204 mV | 24 / 17 mV | 1.2 / under 0.1 mV |
| Area enclosed by the five sense pairs | 46 mm² | 74 mm² | 74 mm² | 29 mm² |
| Kelvin tap error, four charger resistors | within 0.58 % | within 1.18 % | within 1.04 % | within 0.95 % |
| Highest current in one via | 2.6 A, 0 over 3 A | 4.3 A, 8 over 3 A | 2.3 A, 0 over 3 A | 2.3 A, 0 over 3 A |
| Vias under the two gap-filler pads | 141 and 139 | 86 and 77 | 134 and 125 | 133 and 122 |
| PACK_P to the stage, port 1 / port 2 | 1.94 / 1.35 mΩ | 2.64 / 1.59 mΩ | 2.40 / 1.36 mΩ | 2.42 / 1.38 mΩ |
| Ground return, port 1 / port 2 | 1.60 / 1.53 mΩ | 1.91 / 1.80 mΩ | 1.44 / 1.30 mΩ | 1.42 / 1.27 mΩ |
| Copper loss at 100 W, half charge, port 1 / port 2 | 469 / 415 mW | 490 / 416 mW | 435 / 359 mW | 435 / 358 mW |
| Signal track cut into the ground planes | 34 mm | 0 mm | 258 mm | 258 mm |

What was done:

- Feedback pins: R418 moved 0.6 mm and its via 1 mm; R518 moved 5.1 mm towards U503 so the port 2 feedback net runs
  on F only, 8 mm, with no via. These are the only two parts that moved. Cup fit checked again: 0 failed checks.
- EN_5V1, port 1 I2CC_SCL, port 2 SBU_FLT and TS4: each was one via or a short stretch beside switching copper.
- Sense pairs: port 1 input pair as a stack (ACP_F on In2 over ACN_F on In3, 40 to 7.4 mm²), port 2 input pair with
  ACN_F on F following ACP_F on In2 (13 to 0.6 mm²), port 2 input minus tap from the other side of the pad
  (+1.04 to +0.95 %). The port 2 battery pair (10 mm²) and the gauge pair (6.5 mm²) could not be tightened without
  moving parts.
- EN_5V2 (78 mm) and SDA (56 mm) stay on In4. Their path is free on In3 for 60 and 45 mm (`lfree.py`), the rest is
  where nine east-west In3 tracks cross the centre column, and there is no legal via site between y 101 and 107
  (U506, C531 on F, C211 on B). The only complete signal-layer route runs through the port 1 charger stage and the
  2 mm gap that joins the two halves of the In2 PACK_P plane. An east-edge In4 route would be about 70 mm per net
  with a 14 to 17 mm east-west slot across the port 1 input return. In4 is unchanged: 258 mm, 28 crossing nets (the
  new one is port 1 ACN_F on In3, which also lies over the CHG_INT and PPHV tracks for 3.3 mm).

Two side effects, both found by the solvers in `compare/` and not by DRC, the open-connection check or the plane
check:

- A new ACN_F via at (106.05, 107.3) sat in a 0.85 mm neck of the B.Cu PACK_P bus. Port 1 PACK_P went from 2.6 to
  4.5 mΩ on the 0.05 mm grid; the 0.1 mm grid bridged the cut-out. Repaired in `hand3/s12.json` (no via, ACN_F stays
  on In3).
- The new EN_5V1 hop on In2 at U404 closed the last gap in the In2 PACK_P plane between U404's input vias and the
  vias of its bulk capacitor C444. The net stayed in one piece through other layers, so nothing flagged it; the
  hot-loop solver showed C444's loop going from 1.45 nH to not connected inside the solver box. Repaired in
  `hand3/s13.json` (hop on B.Cu); C444 is now at 0.95 nH and port 1 PACK_P at 2.42 mΩ.

Rules that follow: check new vias as well as new tracks against pour necks (`ml.py` and `vsite.py` treat plane pours
as free space); after every edit near power copper run `RES=0.05 python compare/k/pk.py` and the hot-loop solver and
compare the per-capacitor list with the run before; `piecepic.py` draws the pieces of a plane in different colours.
Do not start two `dk.sh` commands at the same time: the first to finish stops the Docker daemon of the other.

Hand specs and helpers of this pass are in `hand3/`: `s1` to `s6b` for the signals, `p1in_*` and `mk_pair.py` for
the port 1 input pair, `s9` to `s13` for the pairs and the two repairs, each applied with `step.sh`. Some steps in
between were one-off commands, so `hand3/` is a record and not a one-command rebuild; the board file is the
reference. New tools: `lfree.py` (where a track could change layer unchanged, and what blocks it), `piecepic.py`,
`netpath.py`, `zoomf.py`, `pathfill.py`, `seglib.py`, `cyd.py`, `ml.py --corridor`.
DRC report: `results/drc_groundup_fix2.json`. Picture: `results/layers_fix2.png`.

## First fix pass (2026-11-10, afternoon)

The first version (commit 6aaa778) lost the detailed comparison on everything that depends on where fast edges run.
A targeted fix pass reworked the gate drives, the 100 nF capacitors and vias at the pack-leg FETs, the layer-change
and gap-filler vias, and the slow signals that ran beside switching copper. That second version is commit ffb0dde. Same placement except four 0402 capacitors (C430, C438, C530, C538), so the cup fit is unchanged.

| Check | Current board (master) | Ground-up, first version | Ground-up, after the fix pass |
|---|---|---|---|
| DRC errors / unconnected / parity | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| DRC warnings | 16 | 20 | 23 (13 narrow connections, 9 silkscreen, 1 text height) |
| Vias / ground vias | 862 / 232 | 875 / 202 | 960 / 219 |
| Charger hot loops | 0.54 to 0.67 nH | 0.66 to 1.03 nH | 0.50 to 0.56 nH |
| Gate-drive loops, sum of eight | 49 nH | 72 nH | 44 nH |
| Coupling from switch nodes into signals | 0.36 pF | 2.43 pF | 0.53 pF |
| Signals over 10 mV per switch-node edge | 2 | 14 | 8 |
| Highest current in one via | 2.6 A | 4.3 A | 2.3 A |
| Vias under the two gap-filler pads | 141 and 139 | 86 and 77 | 134 and 125 |
| PACK_P to the stage, port 1 / port 2 | 1.94 / 1.35 mΩ | 2.64 / 1.59 mΩ | 2.40 / 1.36 mΩ |
| Ground return, port 1 / port 2 | 1.60 / 1.53 mΩ | 1.91 / 1.80 mΩ | 1.44 / 1.30 mΩ |
| Copper loss at 100 W, half charge, port 1 / port 2 | 469 / 415 mW | 490 / 416 mW | 435 / 359 mW |
| Minutes at 100 W before the derate, port 1 | 5.0 | 5.2 | 5.3 |
| Signal track cut into the ground planes | 34 mm | 0 mm | 258 mm |

What it cost: 258 mm of 0.15 to 0.2 mm signal track on In4 in six nets (EN_5V2 78.0, SDA 55.5, port 1 TS 44.9,
port 1 PPHV sense 36.7, port 1 CHG_INT 35.5, port 2 TS 7.0), mostly down the centre column between the two power
stages and only 8.9 mm of it within 3 mm of a board edge. 27 nets on In3 and B cross one of those slots (2 on the
current board). In1 has no track. `in4fig.py` and `in4cross.py` produce the picture and the crossing list.

Still behind the current board after this first pass (see the second pass above for what changed): six signals
besides the charger TS pins took over 10 mV per edge (EN_5V1 28,
port 1 I2CC_SCL 26, port 2 SBU_FLT 25, port 1 FB 24, TS4 23, port 2 FB 17 mV), the five sense pairs enclose 74 mm²
against 46 mm², the port 2 input sense tap reads +1.04 %, port 1 PACK_P is 2.40 against 1.94 mΩ, and three more vias
sit in 0402 pads. Weaknesses 1, 2 and 3 in the list below are reduced, not gone; the others are unchanged.

How the fix pass was built (all from the first version, `new/c11`): `build_e.sh` (lift, gate drives by
`hand2/gate.py`, capacitor moves, stage vias by `hand2/stagev.py`, layer-change vias by `viapick.py`), then the
router with `--avoid` (other nets pay to run near switching copper), then hand specs `hand2/*.json` applied one at a
time with `step.sh` (hand edit, full-rule DRC, plane-island check and copper dump in one go). `ml.py` searches a
legal link with exact clearances, `vsite.py` tests a via site, `gp.py` plans an In4 hop, `nearsw.py` lists victims
near switching copper, `at.py` and `zoom.py` show what is at a point. `dk.sh` starts a Docker daemon for one
command only.

Two lessons from this pass:

- The first fix board passed DRC, the open-connection check and the plane check with two real faults in it: three
  hand-drawn tracks cut the port 1 PACK_P bus (2.6 to 27.8 mΩ) and four added vias touched the battery sense taps
  (+2.2 and +2.7 %). Only the copper and Kelvin solvers in `compare/` showed them. Run those after every change in
  a power stage, not at the end.
- When the coupling solver flags a signal, run it again with `WHERE=<net suffix>`: it prints where on the victim
  the charge lands. Every hot spot here was a via beside switching copper, and moving that via 0.3 to 1 mm fixed it.

Pictures: `results/layers_fix.png` (F, In2, In3, In4, B). DRC report: `results/drc_groundup_fix.json`.

## Result of the first version (2026-11-10, commit 6aaa778)

| Check | Ground-up board | Current board (master) |
|---|---|---|
| KiCad DRC with the project rules | 0 errors, 0 unconnected, parity 0 | 0 errors, 0 unconnected, parity 0 |
| DRC warnings | 20 (10 narrow connections, 9 silkscreen, 1 text height) | 16 (15 silkscreen, 1 text height) |
| Cup fit, `board_checks()` in `monolith_cup.py` | 26 of 26 pass | 26 of 26 pass |
| Tracks / vias / track length | 5099 / 875 / 3733 mm | 2007 / 862 / 2609 mm |
| Summed copper loss of the 16 solver cases | 1.04 W | 0.99 W |

Copper resistance, same solver and cases as the 2026-10-30 review (`docs/reviews/2026-10-30-routed-board/tools/run2.py`),
port 1 / port 2 in milliohm:

| Path | Ground-up | Current |
|---|---|---|
| PACK_P, Q102 to battery sense resistor | 2.64 / 1.59 | 1.94 / 1.35 |
| CELL_P, fuse to Q101 | 1.48 | 1.30 |
| CELL_P_RAW, J112 to fuse | 0.16 | 0.25 |
| CELL_N, J108 to shunt | 0.20 | 0.32 |
| VBUS, connector to TPS25751 | 1.97 / 1.84 | 1.22 / 1.11 |
| AC_SNS_N, sense resistor to Q401/Q501 | 0.96 / 0.85 | 2.88 / 2.65 |
| BAT_SNS_P, sense resistor to Q402/Q502 | 0.58 / 0.58 | 0.62 / 0.53 |
| PPHV, TPS25751 to sense resistor | 0.18 / 0.17 | 0.37 / 0.33 |
| GND, shunt to Q401/Q501 source | 1.91 / 1.80 | 1.60 / 1.53 |

So the experiment is level with the hand-routed board on loss, not better. Before signal routing the same
pours measured about 0.72 W. The difference went into plane fragmentation, see the first two caveats.

Routing discipline (`crr.py`, the checker from the pcb-layout skill), ground-up / current:
off-direction segments on In2 and In3 1478 / 366, tracks on the GND plane layers 0 / 16, non-GND zones on
the GND plane layers 0 / 3, via rows that slot a plane 65 / 52, signal vias with no GND via within 1 mm
301 / 43, outer-layer signal runs over 15 mm 12 / 1, parts inside the fan-out ring of dense ICs 94 / 134.

Pictures: `results/layers.png` (four routing layers), `results/render_top.png`.

A detailed comparison (hot loops, gate loops, loss at each load, thermals, Kelvin taps, switch-node coupling) is in
`compare/README.md`.

## Known weaknesses of the first version

1. The In2 PACK_P plane and the In3 3V3 plane were cut into pieces by signal routes and are held together
   by link tracks (0.5 mm for the regulator feeds, 0.2 to 0.3 mm for 3V3). The In2 plane no longer shares
   current with the B.Cu PACK_P bus, which is why PACK_P is worse than on the current board.
2. The shunt's ground end (RS101 pad 2) has three vias, about 3 A each at 9 A. Signals routed under the pad
   leave no room for more. Ground resistance to the buck FETs is about 20 % higher than on the current board.
3. Inner layers are not Manhattan. The router was allowed any direction on In2 and In3, and most signal vias
   have no ground via beside them. The loop, coupling and thermal comparison in `compare/` shows the cost:
   gate loops 49 % more inductance, charger hot loops 20 to 60 % more, and 14 signals that take over 10 mV from
   a switch-node edge against 2 on the current board.
4. Vias sit in pads at C409.1 (PPHV), U301.5, C549.2, RS101.2 and several ground pads.
5. Kelvin pairs were auto-routed and are not tightly paired. Port 1 FSW is 0.15 mm wide.
6. C449 and C549 are about 4 mm from the TPS25751 PPHV pins.
7. Port 1 REGN and HIDRV1 stay 0.2 mm wide on In2 around x 104 to 111, y 102 to 106, because wider tracks
   split the PACK_P plane there.
8. Two ground vias pass through the VBUS pours and the PACK_P bus (C507.2 and C416.2).
9. Silkscreen: 14 reference designators are hidden where no free spot was found.
10. The 10 narrow-connection warnings are thin pour necks at the U401/U405/U505 ground pins, one PACK_P plane
    neck, and width steps on CHG_G and port 1 ACN_F.

## How it was built

All scripts run with KiCad 10's Python inside the `kicad/kicad:10.0` Docker image (`kc` is the wrapper).

1. Placement: `place*.py`, `placelib.py`, `run.py` write `placement.json`; `apply_place.py` moves the parts.
   `mechcheck.py` re-poses the per-part meshes of the hand-routed board (`hardware/mechanical/board/monolith_board_handrouted.npz`) and runs
   `board_checks()`, so the cup fit is tested without a STEP export.
2. Old copper is stripped (`strip.py`), power pours, vias and Kelvin taps are drawn by `cu.py`, `copper.py`
   and `add_copper.py`.
3. Signals: `router.py`, an A* router on a 0.05 mm grid over F, In2, In3 and B (`route1n.sh`). It knows the
   0.25 mm high-current spacing rule, fine-pitch escapes and ground stitching (`--stitch`).
4. Plane connectivity: `isl.py` finds copper groups that are cut off from the main body of GND, 3V3 and
   PACK_P. KiCad only reports those as a zone-to-zone airwire. `isloop.sh` routes a link for each.
5. Hand fixes: `hand/*.json` applied with `handadd.py` (fixed copper ids in `hand/keepu.txt`), `lift.py`,
   `cpnet.py`, `movefp.py`. Helpers for tight spots: `viascan.py`, `viaok.py`, `placescan.py`, `zoom.py`.
6. Finishing: `dedupe.py`, `widen.sh` (power and gate-drive tracks toward their class width, backed off where
   DRC objects), `wreset.py`, `pinfix.py` (gauge pins), `silk.py`, then `drc.sh` in a clean project copy.

Things that cost time and are worth knowing before touching this again:

- DRC only applies `Monolith.kicad_dru` when the board file is called `Monolith.kicad_pcb` and sits beside
  its project file. pcbnew's Python only loads net classes when `<board>.kicad_pro` sits beside the board.
- Any new inner-layer route can split a plane. Run `isl.py` after every routing change.
- A track widened across a via of another net makes pcbnew re-net that via on the next load. `widen.py`
  now records the nets and puts them back.
- Removing a "dangling" track can remove a live route that has a short stub. Trim the stub instead.
- Ground vias have to exist before signal routing. Adding them afterwards displaces routes.
