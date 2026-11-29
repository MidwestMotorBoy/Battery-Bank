"""Pre-order tweaks 1, 2 and 10 (2026-11-29 review), schematic side. Run in the folder holding the .kicad_sch files
(hardware/Production), once, on the sheets as they were before the tweaks. Record of how the change was made: new
symbols get random UUIDs, so a second run on the old sheets gives the same circuit with other UUIDs, and the board's
R127 footprint is tied to the UUID that is in gauge.kicad_sch now (see pcb_tweaks.py).

1.  R127 10R 0402 from CELL_1N (gauge VSS) to CELL_N (shunt, cell side): the on-board single-point tie TI shows
    (BQ40Z50-R2 datasheet 9.2.2.1.3 / 9.2.2.1.4, SLUA660 2.3 / 2.4, net tie NT1), kept behind the 1N Kelvin wire.
2.  R124 / R126 fitted by JLC, Q104 not fitted instead: R126 + R125 hold the gauge FUSE pin low (datasheet pin 25:
    "If not used, connect directly to VSS") and the F102 heater still has no return during bring-up.
10. TPD6S300 D1 (pin 20) and D2 (pin 19) to GND (datasheet 9.2.2.6: unused Dx pins must be connected to GND).
    usb_port.kicad_sch is used twice, so this applies to U405 and U505.
"""
import re, sys, uuid
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
import schlib

def shift(blk, dx, dy):
    def f(m):
        return '(at %s %s' % (('%.2f' % (float(m.group(1)) + dx)).rstrip('0').rstrip('.'), ('%.2f' % (float(m.group(2)) + dy)).rstrip('0').rstrip('.'))
    return re.sub(r'\(at ([-\d.]+) ([-\d.]+)', f, blk)

def setprop(blk, name, val):
    n = len(re.findall(r'\(property "%s" "[^"]*"' % re.escape(name), blk))
    assert n == 1, (name, n)
    return re.sub(r'\(property "%s" "[^"]*"' % re.escape(name), lambda m: '(property "%s" "%s"' % (name, val), blk)

def sym(s, ref):
    d = [x for x in schlib.symbols(s) if x['ref'] == ref]
    assert len(d) == 1, ref
    return d[0]

def insert_after(s, b, blk):
    return s[:b] + '\n\t' + blk + s[b:]

def wire(p, q):
    return '(wire\n\t\t(pts\n\t\t\t(xy %g %g) (xy %g %g)\n\t\t)\n\t\t(stroke\n\t\t\t(width 0)\n\t\t\t(type default)\n\t\t)\n\t\t(uuid "%s")\n\t)' % (p[0], p[1], q[0], q[1], uuid.uuid4())

def used_pwr():
    u = set()
    for f in ('Monolith.kicad_sch', 'gauge.kicad_sch', 'mcu.kicad_sch', 'power.kicad_sch', 'usb_port.kicad_sch'):
        u |= set(re.findall(r'"(#PWR\d+)"', open(f, newline='').read()))
    return u

# ---------------- gauge sheet ----------------
g = open('gauge.kicad_sch', newline='').read()
assert '"R127"' not in g
pw = used_pwr()
# R127 from R117
d = sym(g, 'R117'); blk = g[d['a']:d['b']]
blk = schlib.new_uuids(shift(blk, 71.12 - 332.74, 97.79 - 190.5))
blk = blk.replace('"R117"', '"R127"')
blk = setprop(blk, 'Value', '10R')
blk = setprop(blk, 'LCSC', 'C25077')
blk = setprop(blk, 'MPN', '0402WGF100JTCE')
blk = setprop(blk, 'Notes', 'On-board tie of gauge VSS (CELL_1N) to the cell side of RS101 behind the 1N Kelvin wire J115 (TI NT1; added 2026-11-29). 0R + no Kelvin wire = TI circuit')
g = insert_after(g, d['b'], blk)
# CELL_N power symbol from #PWR111
d = sym(g, '#PWR111'); blk = g[d['a']:d['b']]
newp = next('#PWR%d' % n for n in range(150, 999) if '#PWR%d' % n not in pw); pw.add(newp)
blk = schlib.new_uuids(shift(blk, 71.12 - 55.88, 101.6 - 137.16)).replace('"#PWR111"', '"%s"' % newp)
g = insert_after(g, d['b'], blk)
# CELL_1N label at R127 pin 1
l = [a for a in schlib.anchors(g, 'label') if a['p'] == (55.88, 96.52) and a['name'] == 'CELL_1N']
assert len(l) == 1
blk = schlib.new_uuids(g[l[0]['a']:l[0]['b']].replace('(at 55.88 96.52 0)', '(at 71.12 93.98 0)'))
g = insert_after(g, l[0]['b'], blk)
# DNP swap
for ref, old, new in (('R124', 'yes', 'no'), ('R126', 'yes', 'no'), ('Q104', 'no', 'yes')):
    d = sym(g, ref); blk = g[d['a']:d['b']]
    assert blk.count('(dnp %s)' % old) == 1, ref
    g = g[:d['a']] + blk.replace('(dnp %s)' % old, '(dnp %s)' % new) + g[d['b']:]
# notes
old1 = "1. CELL_N = cell 1 negative at the PACK- power wire J108 (RS101). CELL_1N = gauge VSS, star-connected only\\n   at the 1N Kelvin wire hole J115 (TI SLUA660 2.3). GND = system ground, on the far side of RS101."
new1 = "1. CELL_N = cell 1 negative at the PACK- power wire J108 (RS101). CELL_1N = gauge VSS, star-connected at the 1N Kelvin\\n   wire hole J115 (TI SLUA660 2.3), with R127 10R to CELL_N as the on-board tie TI draws (note 17). GND = system ground, on the far side of RS101."
assert g.count(old1) == 1; g = g.replace(old1, new1)
i = g.index('16. R124 / R126 are DNP from JLC'); j = g.index('"', i)
new16 = ("16. Q104 is DNP from JLC (2026-11-29; R124 / R126 were until then): with it off the F102 heater has no return, so neither\\n"
         "    U102 nor the gauge FUSE pin can blow the fuse while the pack is wired up, and R126 + R125 hold the FUSE pin low (an unused\\n"
         "    FUSE pin must not float, datasheet pin 25). Fit Q104 by hand only after all seven pack voltages read right at the pads.\\n"
         "17. R127 10R ties CELL_1N to CELL_N on the board (TI ties IC ground to the SRP side of the shunt on the PCB, datasheet 9.2.2.1.4).\\n"
         "    With the 1N Kelvin wire fitted it carries nothing; if that wire opens or is absent (bench), VSS stays within mV of cell 1 negative\\n"
         "    instead of floating a diode drop up through the SRP/SRN pins. Added after the 2026-11-29 pre-order review.")
g = g[:i] + new16 + g[j:]
open('gauge.kicad_sch', 'w', newline='').write(g)

# ---------------- usb port sheet (both ports) ----------------
u = open('usb_port.kicad_sch', newline='').read()
d = sym(u, 'U405')
assert d['pins']['19'] == (105.41, 171.45) and d['pins']['20'] == (105.41, 168.91) and d['pins']['18'] == (119.38, 176.53)
for p in ((105.41, 171.45), (105.41, 168.91)):
    n = [a for a in schlib.anchors(u, 'no_connect') if a['p'] == p]
    assert len(n) == 1
    a, b = n[0]['a'], n[0]['b']
    assert u[a - 2:a] == '\n\t'
    u = u[:a - 2] + u[b:]
w0 = schlib.wires(u)[0]
u = insert_after(u, w0['b'], wire((105.41, 168.91), (101.6, 168.91)))
u = insert_after(u, w0['b'], wire((105.41, 171.45), (101.6, 171.45)))
u = insert_after(u, w0['b'], wire((101.6, 168.91), (101.6, 173.99)))
j0 = schlib.top_blocks(u, 'junction')[0]
u = insert_after(u, j0[1], '(junction\n\t\t(at 101.6 171.45)\n\t\t(diameter 0)\n\t\t(color 0 0 0 0)\n\t\t(uuid "%s")\n\t)' % uuid.uuid4())
d = sym(u, '#PWR9045'); blk = u[d['a']:d['b']]
n1 = next('#PWR%d' % n for n in range(9120, 9999) if '#PWR%d' % n not in pw); pw.add(n1)
n2 = next('#PWR%d' % n for n in range(9120, 9999) if '#PWR%d' % n not in pw); pw.add(n2)
blk = schlib.new_uuids(shift(blk, 101.6 - 119.38, 173.99 - 176.53)).replace('"#PWR9044"', '"%s"' % n1).replace('"#PWR9045"', '"%s"' % n2)
u = insert_after(u, d['b'], blk)
old3 = 'Its SBU and D1/D2 channels are unused (no-connects).'
assert u.count(old3) == 1
u = u.replace(old3, 'Its SBU channels are unused (no-connects); the unused D1/D2 pins are tied to GND (datasheet 9.2.2.6; 2026-11-29).')
open('usb_port.kicad_sch', 'w', newline='').write(u)
print('ok', newp, n1, n2)
