# How to hold a circuit board in a 4-cell battery pack without any short-circuit risk

## The product
A personal 14 V (16.8 V max), ~90 Wh USB-C power bank. Four 21700 lithium-ion cells lie side by side in a row. Two printed end holders sit on the cell ends. The circuit board (43.2 x 74.35 x 1.6 mm, parts on the front only, plus some solder joints and pads on the back) lies flat in front of the two middle cells. This "core" slides into a cup, and a lid closes the port end. Must survive a 1 m drop on any side. IP65 target. Printed in MJF PA12 nylon (final) or PETG on a 0.4 mm nozzle (home version); soft TPU is available. One person assembles it by hand. A few packs will be made.

## The problem to solve
Today four steel M2 screws go through four slots in the board into steel nuts in the holders. The owner sees this as a short-circuit concern and wants better ways to mount the board. The owner is right:
- The nut sits 0.17 mm from a steel cell can. A can is its cell's negative terminal, under a thin shrink wrap.
- The board has copper very close to the holes, under solder mask only. Distances are from the hole centre (facts.txt has the full list). At the hole y -8.6, z 14 on the front: a PACK_P track (pack plus, 16.8 V, very high fault current) at 1.58 mm, GND at 1.60, a shunt sense track at 1.62. At the two upper holes: port VBUS (up to 20 V) within 1.6 to 1.9 mm on the back and the front, next to GND at 1.6. At y 8.6, z 14: CELL_P and GND at 1.6 mm on the back. An M2 head is 1.9 mm in radius and its washer 2.25, so ONE metal head or washer that wears through the solder mask could bridge pack plus to ground with no other fault.
- 0.8 mm of nylon under a nut creeps and squeezes above about 100 N of clamp force.

## Hard rules
1. The circuit board can NOT change: not the holes, copper, parts or outline.
2. All printed parts may change (holders, cup, lid, extra printed parts). A little more weight is fine.
3. The board's USB-C ports press against soft seals at the lid. While the lid is on the bare core, the board's height (z) is set by the lid, then fixed. So the mount needs about +-0.3 mm of adjustment along z, or some other way to set it, and must not creep afterwards. Distance between the two holders varies by about +-0.5 mm with cell length, so the lower pair must float along z.
4. Eleven wires are soldered on the front of the board after it is mounted or while it's mounted. The board should be removable without destroying the pack (reworkable) if possible.
5. Gel fills parts of the 2.15 mm gap between the board and the two middle cells. Heat path stays.
6. Fewer, simpler steps and less tolerance sensitivity are high priorities. Avoid special tools and jigs.
7. No thin printed features under 0.8 mm where they carry load. MJF tolerance about +-0.2 to 0.3 mm, a tuned FDM print about +-0.1 to 0.15 mm.

## Geometry (mm). x points from the cells to the board front, y across, z along the cells (ports at +z)
- Cells: axes at x 11.625, y +-11.175 (middle two) and +-33.525, radius up to 10.925, z 6.3 to 77.4. The front of the middle cells is x 22.55 at y +-11.175. At y 8.6 it's x 22.24, at y 6.6 x 21.55, at y 0 there is a valley down to about x 13.
- Board: back face x 24.7, front face x 26.3, |y| up to 21.6, z 4.3 to 78.65. Its lower corners are notched: nothing at |y| above 16.6 below z 9.1.
- Four slots in the board: centres y +-8.6, z 14 and 68, each 2.6 mm across (y) by 2.2 mm along z. Not plated.
- Nearest front parts to the hole centres: 2.5 to 2.9 mm (facts.txt), so about 2.3 mm is the largest radius for anything on the front, and only if it's an insulator.
- Cup front wall: inner face x 30.1, or 31.2 in the panel between the cushions. Tallest front parts are about 3.0 mm (x 29.3).
- The holders reach the board's back with pads at |y| 6.5 to 11.3: bottom z 7.6 to 24, top z 57 to 78. The top holder also has shoulders beside the board's long edges (|y| 21.75 to 23.2, z 70.65 to 78.6) and posts from those shoulders to 0.15 mm from the front wall. The bottom holder has posts through the lower corner notches.
- The cup has "lands": edges that stop the board 2.3 mm in front and 1.6 mm behind, only as a last stop.
- `flat2.py` in your folder builds everything with manifold3d (fholder(top), cup2(), lid2(), fcells, PCB via box(XB,XF,...), nuts(), screws(), BP = hulls of board parts). Import it from inside your folder. joint_now.png shows the present joint, cut at z 68.

## Loads
- In a 1 m drop (simulated, not measured), the board with parts weighs about 20 g plus gel and sees 700 to 1,700 g: 140 to 330 N in total over the mounts, for about 1 ms. Direction can be any. In a drop onto the board side the cells and holders also press on the board from behind with 300 to 700 N, until the holder posts reach the front wall.
- Sliding along z or y: the present joint slides at 80 to 100 N per 4 screws, then the shank stops it in the slot.
- Temperature 0 to 60 C, 5 years of light vibration in a backpack.

## What each idea must state
Name; how it works in 3 to 6 sentences; every conductive part it needs and its distance to cells and copper; how a short could still happen (single fault and double fault); load path in the 6 drop directions with numbers (area, stress, margin; label estimates); how z is set and the float handled; assembly steps; can it be taken apart; print concerns; parts to buy (with exact standard or size); extra weight; what could go wrong; your honest score out of 10 for safety, strength, ease of assembly, tolerance, and rework.

## Working rules
Work only in your own folder under /tmp/mount. Don't change the repository, other folders or anything on a remote service. Don't post or send messages anywhere. In web searches use generic engineering terms only: no names, project names or personal details. The machine has few cores: keep every command under a minute. Take about 10 to 15 minutes. Write your result to REPORT.md in your folder (under 900 words) with at least one clear section sketch or CAD cut (PNG) of your best idea, drawn to scale with the numbers above, and check it for clashes with cells, board parts and cup. Return a summary under 350 words: your best idea, the runner-up, the key numbers, and the biggest doubt.

## Added
- A second measurement of the copper with finer steps gives: GND 1.4 mm from the hole centre at three holes, PACK_P 1.6 mm at y -8.6, z 14; VBUS 1.8 mm at both upper holes.
- The older pack had no metal here: 1.8 x 2.0 mm PA12 posts went through these slots, with plastic spacers in front, and the cup kept the board on. The slots were made for that.
- With 4 agents sharing 4 cores, run one process at a time.
