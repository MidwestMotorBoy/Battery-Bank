# Assembly check of the flat pack (2026-12-28, geometry 30d969d, fixes in 039d6dc)

Every step was moved along its path in the 3D model, with the parts at their drawn size. Nothing has been built yet.

| Step | Result | Script |
|---|---|---|
| Nickel onto the holders, from outside | Clear | a1.py |
| All 11 wires into their slots | Clear. Each one lies in from below or above, none has to be threaded | a1.py |
| Board on, with every part on its back | Clear, apart from the crush ribs that are meant to rub (0.06 mm3) | a1.py |
| Soft buttons in | Clear of parts and wires | a5.py |
| Iron at the 11 joints | Reachable from 28 or more of 37 directions. TS2's return is 1.5 mm from the lower right button's head | a2.py |
| Lid onto the core | Clear up to 2 degrees of tilt sideways. The CELL1 and CELL3 wires have 0.07 mm to the lid, and are caught if they sit 0.3 mm beside their slots | a6.py |
| Snap clips | **Nothing holds them up.** Pushing on the lid slides them down and out of the holder. The cells don't stop them, as the old step 2 said | a5.py |
| Module into the cup, onto the soft columns | Finds the columns with up to 0.6 mm of sideways error. TS2 has 0.18 mm to the pad, so the wires need tape | a7.py |
| Port cover | Hooks in only with the front of the lid fully down. 0.15 mm high already jams it, 0.4 mm at the back doesn't matter | a3.py, b4.py |
| Port rings under the cover | First touched at about 10 degrees, when the cover's lip is already caught | b1.py |
| Top bumper | Has to stretch about 4 % over the rim, then it is locked under it | a4.py |
| Bottom bumper and side strips | **Nothing holds them.** They need glue | a4.py |

## Second check, with print errors and taking it apart

Done separately with its own geometry code, sweeping each part along its path. It found spots that are clear as drawn but too tight to print.

| What | Before | 039d6dc |
|---|---|---|
| Port cover rolling in, least room (rollin.py, d2.py) | 0.02 mm | 0.10 mm, and 0.03 mm with the lid's front 0.15 mm high. It doesn't go in with the lid 0.3 mm high |
| Loose snap clips in the holder, per side | 0.05 mm | 0.15 mm, and glued in. The nylon holder has them in one piece (mount.holder_nylon), with the gap round the thick leg filled up to the top of the holder |
| Lower buttons past the cup's soft dots | 0.8 mm overlap | 0.25 mm clear |
| Pulling the pack out by the lid: drag of the buttons, against 24 to 32 N of hold in the clips (estimates) | 22 to 33 N | 7 to 11 N, plus 3.4 N of weight |
| Lid beside the two top wires | 0.23 mm | 0.34 mm |
| Cover lifts / lid sinks under 30 N per ring (coverfe2.py) | 0.104 / 0.119 mm | 0.105 / 0.121 mm |

Still tight on a printer that isn't tuned: holes 0.4 mm small use up the room of the core in the cup, the board in the shoulders and the port cover, so those spots would need filing. With holes 0.2 mm small the core and the lid are fine, and the port cover only just fits.

The build steps and print guides also changed: drill the screw holes, start the back lid screws before the port cover, put in the short screw first with a 0.8 mm washer, leave the button beside TS2 out until TS2 is soldered, tape the wires up, and glue the bottom bumper and side strips.

**Found in the drops afterwards:** the first version of the one-piece nylon holder (039d6dc) filled the gap round the clips' thick legs only up to 2.65 mm below its top. The legs bent more and the ports slid 0.63 mm in the corner drop, where 30d969d had 0.49. Filled to the top, they slide 0.51 mm (corner) and 0.74 mm (narrow side), the same as before. The lid's better lip opens about 0.03 mm more: 0.51 and 0.57 mm, where new lips follow about 0.65 and aged ones about 0.50. One quick run each, full runs to follow.

**Missed until the afternoon of 28 December: the slot round the clips' thin legs had only 0.05 mm of room front and back.** The table above gives 0.15 mm, which is right for the rest of the clip.
- Trial print: a printed hole can lose more than 0.05 mm, so the leg could stick. The loose clips' legs are now 0.2 mm thinner (flat2.KLC). Holders, carrier and lids did not change.
- One-piece nylon holder: powder-bed services ask for at least [0.5 mm between surfaces printed in one build](https://i.materialise.com/3d-printing-materials/polyamide-mjf/design-guide), so with 0.05 mm the legs would fuse to the holder and the clips would not flex. dd7f590's nylon holder can't be made as drawn. mount.holder_nylon() now keeps 0.5 mm all round the legs. In the drops, a wider slot let the ports slide 0.05 to 0.09 mm further, so this version has to be dropped too.
