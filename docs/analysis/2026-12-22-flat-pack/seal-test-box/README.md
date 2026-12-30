# Seal test box, print and test guide (updated 2026-12-28)

The flat pack at full depth, cut down from 105 to 74 mm wide. It holds a real P0 board where the final box will, with no cells. The port openings, snap clips, port cover, double rim lip and lid screws match the real design. It tests the seals only, not strength or heat.

**What changed on 28 December. Don't mix these parts with older files.** The assembly check found two spots that were too tight for a real print. The port cover has more room to roll in, on the cover and on the lid. The holes for the snap clips in the carrier are 0.1 mm wider on each side, and the clips now get a drop of glue. The port gauge, the cup's lips and the soft feet are the same. **Snap clips again on 28 December, 1 PM Chicago time:** their thin leg is 0.2 mm thinner, because its slot had only 0.05 mm of room and a print can lose more than that. If you printed older clips, print only the clips again. The other parts are the same.

**What changed on 27 December. Don't mix these parts with files from before 2:15 PM Chicago time that day.**
- The ring round each port is now 7 x 2 mm, and the port's own red ring comes off first.
- The port cover is stiffer. It has a deep frame round the ports, a slot that takes a short tongue on the lid's front edge, and one short extra screw at the back. The old cover would have lifted about 0.7 mm under the push of the rings.
- Both the O-ring lid and the silicone lid changed to match the new cover.

Two more lids are there to compare: one takes soft silicone, and one has a printed lip with nothing to buy.

## Files
- `port_gauge.3mf`: three small plates with the port openings, about 12 x 31 mm each. **Print this first.**
- `seal_test_box.3mf`: the cup, the O-ring lid, the silicone lid, the board carrier, the port cover, the soft feet and four snap clips (two are spares). The cup, both lids and the port cover are each one object with two parts, "rigid" and "soft".
- `printed_lip_lid.3mf`: the third lid, with the improved printed lip, and its own port cover. Use this cover only with this lid.
- `stl/`: the same parts as separate STLs, in case the 3MF loads without its parts. Load the rigid and soft STL of a piece together and answer Yes when asked to load them as one object with multiple parts.

## Also needed
- Silicone O-rings, 7 mm inside x 2 mm thick, 50A if you can get them. You need two, but buy a small pack. 70A also works, but it pushes about twice as hard on the ports and the cover.
- Optional, for part 2b: one silicone O-ring, 8 mm inside x 1.5 mm thick.
- For the silicone lid: a neutral-cure silicone made for electronics. Don't use bathroom silicone that smells of vinegar, because it can attack copper.
- Nine M2 x 8 screws (four for the board, five for the lid), one M2 x 5 screw with a 5 or 6 mm washer for the back of the port cover, dry tissue, calipers and the Super Lube.

## Print
| Setting | Value |
|---|---|
| Nozzle, layer height | 0.4 mm, 0.2 mm |
| Rigid parts | PETG, dried first. PLA also works for a first fit check |
| Watertight settings for the rigid parts | 5 walls, 100 % fill, nozzle 5 to 10 °C above the preset, flow 5 % above the preset, slow outer wall |
| Soft parts | TPU, the softest your printer feeds well (about 75A to 85A) |
| Lids | As placed, inner face on the bed. A smooth plate matters, because that face is a sealing surface |
| Port openings in the lid | Seam away from the openings, slow outer wall. The O-ring seals on that slope. Use 0.12 mm layers there if you can, so the slope is smoother |
| Carrier | Standing up as placed, with a 5 mm brim |
| Snap clips | Lying flat as placed, PETG or nylon, 100 % fill. Not PLA, because the legs have to bend |
| Seam on the two rim lips | At a corner, not on a straight side, and not the same corner for both |
| Supports | None, except under the port cover: the two screw arms, inside the port window and under the lip at the front edge |

If the soft and rigid parts don't bond, print the soft STLs on their own and glue them in.

## 1. Port gauge, before anything else
| Notches | Funnel | Narrowest opening, as drawn |
|---|---|---|
| 1 | tighter | 11.75 x 5.97 mm, 0.15 mm less room for the ring |
| 2 | the design | 11.75 x 5.97 mm |
| 3 | looser | 11.75 x 5.97 mm, 0.15 mm more room for the ring |

1. Peel the red ring off both ports of a spare board and keep the rings. Measure the bare nose of each port. The drawing says 9.64 x 3.86 mm, give or take 0.15 mm. If you can, measure the groove's width too. I read about 1.1 mm from your photo.
2. Measure the narrowest part of both openings on the plate with two notches. Send me all the numbers, and I'll tell you if the lid needs a change.
3. Slip that plate over the ports, wide side of the holes up. Drop a 7 x 2 mm O-ring round each port. It should lie on the slope by itself, about 1 mm proud and level all the way round.

## 2. Test with the O-rings
Use a spare board, not one you are still running tests on. Nothing may be connected to it: no cells, no cables, no supply.

1. Peel the red ring off both ports, if you haven't yet, and wipe the grooves clean.
2. Run a 1.6 mm drill bit (1/16 inch also works) through the screw holes by hand, because small holes usually print too tight for M2. Go 9 mm deep in the cup's five holes and only 2.9 mm in the lid's boss behind the ports, which is closed at the bottom. Then push two snap clips, one left and one right, up through the top of the carrier from below, until their heads stop. The wrong one doesn't go in. **Fix each one with a drop of superglue at its head and let it dry.** Put a second small drop round the thick leg where it comes out of the top. Without it the clips bend in a drop and the ports slide further. Keep glue off the thin leg. Without glue the lid pushes the clips back down instead of clicking on. Slide the board between the two shoulders, ports up, with dry tissue behind it. It should fit snugly. If it's tight, shave the small ribs on the shoulders with a knife. Start the four board screws but leave them loose.
3. Press the lid on until both clips click. Push the board up until its top edge touches the lid, then tighten the four screws. Lid, board and carrier are now one piece. Lift it by the lid to check that the clips hold.
4. Drop the soft feet into the cup, flat side down. Slide the whole piece in until it stands on the feet. The ports are on the side without the dent.
5. Drop a lightly greased 7 x 2 mm O-ring into the funnel round each port. Don't push it. It lies on the slope by itself, about 1 mm proud and level all the way round.
6. Start the three back lid screws (M2 x 8) and leave them a turn loose. Press the front of the lid all the way down and hold it: the cover only hooks in when the lid is down. Hook the port cover under the front edge of the cup and roll it down flat. The lid's front edge slides into the slot in the cover. Press on the back of the cover and put in the M2 x 5 behind the ports first, with a 0.8 mm thick washer (a thinner one lets the screw hit the bottom). Use no longer screw there, because that hole is closed at the bottom. Then add the two front M2 x 8 screws. Tighten them all a little at a time, going back and forth across the lid, until it stops on the screw ears. The cover squeezes both rings as it comes down. If it won't sit flat, take it off and look for a ring that has slipped.
7. Plug in every cable you use, with nothing on the other end. Each one should click in fully. The port sits 0.35 mm behind the cover, so tell me if a cable doesn't.
8. Unplug the cables. Spray it from every side for 3 minutes with a hose from about 3 m.
9. Dry the outside before you open it. Note whether the tissue or the board is wet, and where.
10. If it's dry, knock it about: drop it a few times from table height onto the narrow side and the port end, then spray it again. The second spray matters most, because drops are what shift the ports.

## 2b. Compare it with the port's own ring (optional, same lid)
This tests two seals in one hose test, one on each port.

1. J401: keep the 7 x 2 mm ring on the bare port, as in part 2.
2. J501: put the port's own red ring back in its groove and drop an 8 x 1.5 mm O-ring round it.
3. Put a separate piece of dry tissue behind each port, so you can tell which one leaks. Then run steps 1 to 10 of part 2.

Don't use the 8 x 1.5 mm ring on a port without its own ring. It is too loose there.

## 3. Test with the silicone
1. Click the silicone lid onto the carrier and board, as in steps 2 and 3 of part 2. The red rings can stay on for this lid. Keep it out of the cup.
2. Put tape over both USB openings. Fill the gap round each port until it's level with the lid, and push it into the small groove in the wall. The soft lip underneath keeps it out of the box.
3. Peel the tape before it skins over. Let it cure for as long as the tube says, about two days at this thickness.
4. Slide the piece into the cup, fit the port cover and screws, and run steps 7 to 10 of part 2 again.
5. To free the board, cut round the silicone with a thin blade, then pull the lid off the clips.

## 4. Test with the printed lip
1. Print the lip with concentric fill, 100 %, and elephant foot compensation on. It's only 3 layers thick, so gaps leak.
2. This lid needs the red rings on the ports, so put them back first. Click the lid on so that the lip bends outward evenly round both rings. Then slide the piece into the cup and fit the port cover that came with this lid. It has no back screw.
3. Run steps 7 to 10 of part 2 again.

If a board gets wet, let it dry completely before you power it. If all the lids leak at the same place, look at the rim or the wall. The screws can't let water in, because their holes are outside the seal and closed at the bottom.

## The two port rings touch in the middle (12-29)

Found while drawing the guide's pictures. The bare noses are 3.36 mm apart and two free cords need 3.90 mm, so two loosely laid rings touch between the ports and may stand up a little there. No earlier model had this. `pictures-src/mid.py` repeats the 2-D squeeze with a wall halfway between the ports (both rings symmetric): with the cover closed each cord fits within 1.63 mm of its nose, so it no longer needs the other ring's side, and it presses on the port with 1.41 N/mm instead of 1.33 elsewhere (1.35 against 1.08 with the cover 0.1 mm open, 1.19 against 1.02 with the funnel 0.25 mm looser). Not covered: one ring lying on top of the other. The port gauge shows that before the lid is printed.
