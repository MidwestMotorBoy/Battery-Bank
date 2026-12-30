# Seal test box, print and test guide (updated 2026-12-29)

The same guide opens on a phone at https://claude.ai/artifact/BwFZoQMzfqy53QiyJuyisq (private link).

The flat pack at full depth, cut down from 105 to 74 mm wide. It holds a real P0 board where the final box will, with no cells. The port openings, snap plugs, port cover, double rim lip and lid screws match the real design. It tests the seals only, not strength or heat.

![All parts pulled apart, with their names](pictures/01-overview.png)


**What changed on 28 December, evening.** Everything is PETG and TPU now, and nothing at the holders needs glue. Two soft snap plugs replace the hard snap clips, because the clips broke in the simulated drops. The port cover's holes are 0.2 mm wider all round, so the ports don't bump them in a drop.

**Don't mix these parts with older files.** The three lids, the carrier and the port covers changed. The port gauge, the cup, its rim lips and the soft feet are the same as on the afternoon of December 28.

**What changed on 27 December. Don't mix these parts with files from before 2:15 PM Chicago time that day.**
- The ring round each port is now 7 x 2 mm, and the port's own red ring comes off first.
- The port cover is stiffer. It has a deep frame round the ports, a slot that takes a short tongue on the lid's front edge, and one short extra screw at the back. The old cover would have lifted about 0.7 mm under the push of the rings.
- Both the O-ring lid and the silicone lid changed to match the new cover.

Two more lids are there to compare: one takes soft silicone, and one has a printed lip with nothing to buy.

## Files
- `port_gauge.3mf`: three small plates with the port openings, about 12 x 31 mm each. **Print this first.**
- `seal_test_box.3mf`: the cup, the O-ring lid, the silicone lid, the board carrier, the port cover, the soft feet and four soft snap plugs (two are spares). The cup, the silicone lid and the port cover are each one object with two parts, "rigid" and "soft".
- `printed_lip_lid.3mf`: the third lid, with the improved printed lip, and its own port cover. Use this cover only with this lid.
- `stl/`: the same parts as separate STLs, in case the 3MF loads without its parts. Load the rigid and soft STL of a piece together and answer Yes when asked to load them as one object with multiple parts.

## Also needed
- Silicone O-rings, 7 mm inside x 2 mm thick, 50A if you can get them. You need two, but buy a small pack. 70A also works, but it pushes about twice as hard on the ports and the cover.
- Optional, for part 2b: one silicone O-ring, 8 mm inside x 1.5 mm thick.
- For the silicone lid: a neutral-cure silicone made for electronics. Don't use bathroom silicone that smells of vinegar, because it can attack copper.
- Nine M2 x 8 screws (four for the board, five for the lid), one M2 x 5 screw with a 5 or 6 mm washer for the back of the port cover, dry tissue, calipers and the Super Lube.

## Print
Load PETG as filament 1 and TPU as filament 2. The soft parts are already named and set to filament 2, but check the part list before you print. Supports are already switched on for the parts that need them, so leave them off everywhere else. If you want softer TPU for the rim lips than for the snap plugs, add it as filament 3 and move the lips to it.

The files load and slice in Bambu Studio 2.8. On an X1 Carbon with one nozzle the port gauge takes 12 min, the seal test box 5 h 20 min and the printed-lip lid 1 h 48 min. Your H3C should be faster.

![The parts of seal_test_box.3mf seen from above](pictures/02-print-plate.png)


| Setting | Value |
|---|---|
| Nozzle, layer height | 0.4 mm, 0.2 mm |
| Rigid parts | PETG, dried first. PLA also works for a first fit check |
| Watertight settings for the rigid parts | 5 walls, 100 % fill, nozzle 5 to 10 °C above the preset, flow 5 % above the preset, slow outer wall |
| Soft parts | TPU, the softest your printer feeds well (about 75A to 85A) |
| Lids | As placed, inner face on the bed. A smooth plate matters, because that face is a sealing surface |
| Port openings in the lid | Seam away from the openings, slow outer wall. The O-ring seals on that slope. Use 0.12 mm layers there if you can, so the slope is smoother |
| Carrier | Standing up as placed, with a 5 mm brim |
| Snap plugs | Standing up as placed, with a brim, 95A TPU, 100 % fill. The softer TPU of the lips is fine for a first click test, but the ports would shift more in a drop |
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

   ![Red ring on and off](pictures/04-red-ring.png)


   ![Where to measure the port](pictures/05-measure-port.png)

2. Measure the narrowest part of both openings on the plate with two notches. Send me all the numbers, and I'll tell you if the lid needs a change.

   ![The three gauge plates and the two sizes to measure](pictures/03-gauge.png)

3. Slip that plate over the ports, wide side of the holes up. Drop a 7 x 2 mm O-ring round each port. It should lie on the slope by itself, about 1 mm proud. The two rings touch between the ports, because the gap there is 3.4 mm and two rings need about 3.9 mm, so they may stand a bit higher at that spot. In my calculation the closed cover squeezes them apart again. If one ring climbs on top of the other or won't stay down, send me a photo before you print the lid.

   ![Right and wrong ring position](pictures/06-oring-seat.png)


## 2. Test with the O-rings
Use a spare board, not one you are still running tests on. Nothing may be connected to it: no cells, no cables, no supply.

1. Peel the red ring off both ports, if you haven't yet, and wipe the grooves clean.
2. Run a 1.6 mm drill bit (1/16 inch also works) through the screw holes by hand, because small holes usually print too tight for M2. Go 9 mm deep in the cup's five holes and only 2.9 mm in the lid's boss behind the ports, which is closed at the bottom. Then run a 2.4 mm bit (3/32 inch) through the five holes in the lid, so the screws pass through without biting. Don't go larger: those screws keep the lid from sliding on the cup in a drop. Then press the two soft snap plugs into the top of the carrier until they click. They need no glue, and left and right are the same. Slide the board between the two shoulders, ports up, with dry tissue behind it. It should fit snugly. If it's tight, shave the small ribs on the shoulders with a knife. Start the four board screws but leave them loose.

   ![Which holes get which bit](pictures/07-drill.png)


   ![Plugs, board, loose screws](pictures/08-board-on.png)

3. Press the lid on until both plugs click. Push the board up until its top edge touches the lid, then tighten the four screws. Lid, board and carrier are now one piece. Lift it by the lid to check that the plugs hold.

   ![Lid on, board up, screws tight](pictures/09-lid-on.png)

4. Drop the soft feet into the cup, flat side down. Slide the whole piece in until it stands on the feet. The ports are on the side without the dent.

   ![Soft feet, pads up](pictures/10-soft-feet.png)


   ![The whole piece slides into the cup](pictures/11-into-cup.png)

5. Drop a lightly greased 7 x 2 mm O-ring into the funnel round each port. Don't push it. It lies on the slope by itself, about 1 mm proud, and touches the other ring between the ports.

   ![The rings go in](pictures/12-orings.png)

6. Start the three back lid screws (M2 x 8) and leave them a turn loose. Press the front of the lid all the way down and hold it: the cover only hooks in when the lid is down. Hook the port cover under the front edge of the cup and roll it down flat. The lid's front edge slides into the slot in the cover. Press on the back of the cover and put in the M2 x 5 behind the ports first, with a 0.8 mm thick washer (a thinner one lets the screw hit the bottom). Use no longer screw there, because that hole is closed at the bottom. Then add the two front M2 x 8 screws. Tighten them all a little at a time, going back and forth across the lid, until it stops on the screw ears. The cover squeezes both rings as it comes down. If it won't sit flat, take it off and look for a ring that has slipped.

   ![Hook the cover in and roll it down](pictures/13-cover.png)


   ![Order of the screws](pictures/14-screw-order.png)


   ![The closed seal, cut open](pictures/15-closed-seal.png)

7. Plug in every cable you use, with nothing on the other end. Each one should click in fully. The port sits 0.35 mm behind the cover, so tell me if a cable doesn't.
8. Unplug the cables. Spray it from every side for 3 minutes with a hose from about 3 m.

   ![Spray from every side](pictures/16-spray.png)

9. Dry the outside before you open it. Note whether the tissue or the board is wet, and where.
10. If it's dry, knock it about: drop it a few times from table height onto the narrow side and the port end, then spray it again. The second spray matters most, because drops are what shift the ports.

   ![Which sides to drop it on](pictures/17-knock.png)


## 2b. Compare it with the port's own ring (optional, same lid)
This tests two seals in one hose test, one on each port.

![Which ring goes on which port](pictures/18-compare.png)


1. J401: keep the 7 x 2 mm ring on the bare port, as in part 2.
2. J501: put the port's own red ring back in its groove and drop an 8 x 1.5 mm O-ring round it.
3. Put a separate piece of dry tissue behind each port, so you can tell which one leaks. Then run steps 1 to 10 of part 2.

Don't use the 8 x 1.5 mm ring on a port without its own ring. It is too loose there.

## 3. Test with the silicone
1. Click the silicone lid onto the carrier and board, as in steps 2 and 3 of part 2. The red rings can stay on for this lid. Keep it out of the cup.
2. Put tape over both USB openings. Fill the gap round each port until it's level with the lid, and push it into the small groove in the wall. The soft lip underneath keeps it out of the box.
3. Peel the tape before it skins over. Let it cure for as long as the tube says, about two days at this thickness.
4. Slide the piece into the cup, fit the port cover and screws, and run steps 7 to 10 of part 2 again.
5. To free the board, cut round the silicone with a thin blade, then pull the lid off the plugs.

![The silicone lid, cut open](pictures/19-silicone.png)


## 4. Test with the printed lip
1. Print the lip with concentric fill, 100 %, and elephant foot compensation on. It's only 3 layers thick, so gaps leak.
2. This lid needs the red rings on the ports, so put them back first. Click the lid on so that the lip bends outward evenly round both rings. Then slide the piece into the cup and fit the port cover that came with this lid. It has no back screw.

   ![Right and wrong position of the printed lip](pictures/20-printed-lip.png)

3. Run steps 7 to 10 of part 2 again.

If a board gets wet, let it dry completely before you power it. If all the lids leak at the same place, look at the rim or the wall. The screws can't let water in, because their holes are outside the seal and closed at the bottom.
