# Assembly check of the flat pack (2026-12-28, geometry 30d969d)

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

Fixed by changing the steps, not the parts: hold the clip heads up with a fingertip (8 mm wide fits, b3.py) while the lid clicks on; start the back lid screws before the port cover; put in the short screw first; leave the button beside TS2 out until TS2 is soldered; tape the wires up; glue three bumper pieces. In the test box the clip heads sit in a shaft, so the carrier goes upside down onto the lid and a thin rod (up to 3 mm) pushes the clips in.
