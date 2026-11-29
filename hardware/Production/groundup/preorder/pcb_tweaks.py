"""Pre-order tweaks 1-8 and 10 from the 2026-11-29 review, applied to the P0 board in place.

Run inside the kicad/kicad:10.0 container:  python3 pcb_tweaks.py <in.kicad_pcb> <out.kicad_pcb>
Every change is listed below with its coordinates. Zones are refilled at the end.
"""
import sys, pcbnew
from pcbnew import FromMM as MM, VECTOR2I

SRC, DST = sys.argv[1], sys.argv[2]
b = pcbnew.LoadBoard(SRC)
F, B_, IN3 = pcbnew.F_Cu, pcbnew.B_Cu, pcbnew.In3_Cu
G = '/Cells and Gauge/'
P1, P2 = '/USB Port 1/', '/USB Port 2/'
log = []
_removed = []          # keep removed items alive: letting Python free them upsets pcbnew

def P(x, y):
    return VECTOR2I(MM(x), MM(y))

def net(name):
    n = b.FindNet(name)
    assert n is not None, name
    return n

def track(netname, pts, w=0.2, layer=F):
    for (x1, y1), (x2, y2) in zip(pts[:-1], pts[1:]):
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(P(x1, y1)); t.SetEnd(P(x2, y2)); t.SetWidth(MM(w)); t.SetLayer(layer); t.SetNet(net(netname))
        b.Add(t)
    log.append('track %s %s w%.2f %s' % (netname, b.GetLayerName(layer), w, pts))

_via_proto = [t for t in b.GetTracks() if t.GetClass() == 'PCB_VIA' and t.GetWidth(F) == MM(0.45) and t.GetDrillValue() == MM(0.3)][0]
def via(netname, x, y):
    v = pcbnew.Cast_to_PCB_VIA(_via_proto.Duplicate())
    v.SetPosition(P(x, y)); v.SetNet(net(netname))
    b.Add(v)
    log.append('via %s (%.3f,%.3f)' % (netname, x, y))
    return v

def near(a, bb, tol=0.002):
    return abs(a.x - MM(bb[0])) <= MM(tol) and abs(a.y - MM(bb[1])) <= MM(tol)

def rm_track(netname, layer, p1, p2):
    """Remove the one track segment of this net on this layer with these end points (either order)."""
    hit = [t for t in b.GetTracks() if t.GetClass() == 'PCB_TRACK' and t.GetNetname() == netname and t.GetLayer() == layer and
           ((near(t.GetStart(), p1) and near(t.GetEnd(), p2)) or (near(t.GetStart(), p2) and near(t.GetEnd(), p1)))]
    assert len(hit) == 1, (netname, p1, p2, len(hit))
    _removed.append(hit[0]); b.Remove(hit[0]); log.append('rm track %s %s %s-%s' % (netname, b.GetLayerName(layer), p1, p2))

def get_via(netname, x, y):
    hit = [t for t in b.GetTracks() if t.GetClass() == 'PCB_VIA' and t.GetNetname() == netname and near(t.GetPosition(), (x, y))]
    assert len(hit) == 1, (netname, x, y, len(hit))
    return hit[0]

def rm_via(netname, x, y):
    v = get_via(netname, x, y); _removed.append(v); b.Remove(v); log.append('rm via %s (%.3f,%.3f)' % (netname, x, y))

def rm_net_copper(netname):
    n = 0
    for t in list(b.GetTracks()):
        if t.GetNetname() == netname:
            _removed.append(t); b.Remove(t); n += 1
    log.append('rm all %d tracks/vias of %s' % (n, netname))

_FPS = {f.GetReference(): f for f in b.GetFootprints()}   # looked up once: the lookup breaks after a Remove()
def fp(ref):
    return _FPS[ref]

def pad(ref, num):
    ps = [p for p in fp(ref).Pads() if p.GetNumber() == num]
    assert ps, (ref, num)
    return ps

def text(old, x, y, rot=None, h=None, th=None, layer='F.Silkscreen'):
    hit = [g for g in b.GetDrawings() if g.GetClass() == 'PCB_TEXT' and g.GetShownText(False) == old and b.GetLayerName(g.GetLayer()) == layer]
    assert len(hit) == 1, (old, len(hit))
    g = hit[0]
    g.SetPosition(P(x, y))
    if rot is not None:
        g.SetTextAngle(pcbnew.EDA_ANGLE(rot, pcbnew.DEGREES_T))
    if h is not None:
        g.SetTextSize(VECTOR2I(MM(h), MM(h)))
    if th is not None:
        g.SetTextThickness(MM(th))
    log.append('silk %r -> (%.3f,%.3f)' % (old, x, y))

# ---------------------------------------------------------------- tweak 1: R127, on-board gauge ground link
# 10 ohm 0402 from CELL_1N (J115 Kelvin pad) to CELL_N (J108 PACK- pad = cell side of shunt RS101).
src = fp('R117')
r = pcbnew.Cast_to_FOOTPRINT(src.Duplicate(False))
b.Add(r)
r.SetReference('R127'); r.SetValue('10R')
r.SetField('LCSC', 'C25077'); r.SetField('MPN', '0402WGF100JTCE')
r.SetField('Notes', 'On-board tie of gauge VSS (CELL_1N) to the cell side of RS101 behind the 1N Kelvin wire J115 (TI NT1; added 2026-11-29). 0R + no Kelvin wire = TI circuit')
r.SetPath(pcbnew.KIID_PATH('/5f8e2264-136e-4c01-877f-88ca3aa05650/bdab9806-c50b-4883-bcb1-fe447023dc19'))
r.SetPosition(P(89.40, 135.60))          # rot 180 as R117: pad 1 right (to J115), pad 2 left (to J108)
for p in r.Pads():
    p.SetNet(net(G + 'CELL_1N' if p.GetNumber() == '1' else 'CELL_N'))
track('CELL_N', [(88.89, 135.60), (87.90, 135.60)], 0.2)
track(G + 'CELL_1N', [(89.91, 135.60), (90.65, 135.60)], 0.2)
text('1N', 92.75, 135.48, 90)

# ---------------------------------------------------------------- tweak 2: fuse parts
# JLC now fits R124 + R126 (gauge FUSE pin no longer floats); Q104 is the part left off.
fp('R124').SetDNP(False); fp('R126').SetDNP(False); fp('Q104').SetDNP(True)
log.append('DNP: R124, R126 fitted; Q104 DNP')

# ---------------------------------------------------------------- tweak 10: TPD6S300 D1/D2 (pins 20/19) to GND
for ref, x in (('U405', 105.70), ('U505', 97.15)):
    for num in ('19', '20'):
        for p in pad(ref, num):
            p.SetNet(net('GND'))
    track('GND', [(x, 73.30), (x, 72.90), (x, 72.50)], 0.2)

# ---------------------------------------------------------------- tweak 6: GND pins on thin pour necks get a real 0.2 mm link to the exposed pad
track('GND', [(106.30, 78.075), (106.30, 78.90)], 0.2)     # U401.3 ADCIN2 strap
track('GND', [(102.90, 73.30), (103.60, 73.30)], 0.2)      # U405.8
track('GND', [(104.30, 74.70), (104.30, 74.00)], 0.2)      # U405.13
track('GND', [(94.35, 73.30), (95.05, 73.30)], 0.2)        # U505.8
track('GND', [(95.75, 74.70), (95.75, 74.00)], 0.2)        # U505.13

# ---------------------------------------------------------------- tweak 5: silk labels to the pads they name
text('WAKE', 91.16, 130.72, 90)
text('T3', 102.38, 136.13, 90)
text('T3R', 106.75, 135.75, 90)
text('T2R', 112.27, 129.15, 0, 0.8)


# ---------------------------------------------------------------- tweak 3: U504 (port 2 5 V buck) VIN and GND
# VIN pin 3 gets a direct F.Cu link to its 0.1 uF cap C546 (which has its own via), so the pin sits on two vias
# and the cap is in the loop on the top layer. Two more GND vias in the F.Cu pour island that holds pin 4 and C546.2.
rm_track('PACK_P', F, (95.225, 86.3245), (94.640, 86.3245))
track('PACK_P', [(94.64, 86.3245), (95.225, 86.3245), (95.6055, 86.3245), (95.85, 86.08)], 0.3)
via('GND', 93.45, 85.05)
via('GND', 94.85, 84.20)

# ---------------------------------------------------------------- tweak 4: B.Cu pour on the TPS25751 DRAIN pad (pad 40)
def zone(netname, name, pts, layer=B_, proto_name='VBUS_B'):
    proto = [z for z in b.Zones() if z.GetZoneName() == proto_name][0]
    z = pcbnew.Cast_to_ZONE(proto.Duplicate(False))
    o = z.Outline(); o.RemoveAllContours(); o.NewOutline()
    for x, y in pts:
        o.Append(MM(x), MM(y))
    z.SetNet(net(netname)); z.SetZoneName(name); z.SetAssignedPriority(20)
    ls = pcbnew.LSET(); ls.AddLayer(layer); z.SetLayerSet(ls)
    z.UnHatchBorder(); z.HatchBorder()
    b.Add(z)
    log.append('zone %s %s %s' % (name, netname, pts))
zone(P1 + 'PD_DRAIN', 'PD_DRAIN_B', [(103.7, 81.8), (107.55, 81.8), (107.55, 84.0), (106.45, 85.2), (106.45, 86.35), (105.45, 86.35), (105.45, 85.3), (103.7, 85.3)])
zone(P2 + 'PD_DRAIN', 'PD_DRAIN_B', [(83.1, 81.8), (86.05, 81.8), (86.05, 84.0), (84.95, 85.2), (84.95, 86.35), (83.1, 86.35)])


# ---------------------------------------------------------------- tweak 7: TPD6S300 VBIAS caps next to pin 3
# C451 / C551 (0.1 uF 50 V) move from 3.9 / 5.3 mm away (through two vias and an inner layer) to 0.8 mm above pin 3 on
# F.Cu. Their GND pad runs straight down to the D1/D2/GND pins (18-20) with a GND via on the way.
def move(ref, x, y, rot):
    f = fp(ref)
    f.SetPosition(P(x, y)); f.SetOrientationDegrees(rot)
    log.append('move %s -> (%.3f,%.3f) rot %s' % (ref, x, y, rot))

# port 1: the C_CC2 track from J401.B5 used to cross the spot diagonally; it now runs along the connector pads first
rm_net_copper(P1 + 'VBIAS')
rm_track(P1 + 'C_CC2', F, (106.275, 71.2245), (104.750, 69.6995))
track(P1 + 'C_CC2', [(104.75, 69.6995), (105.00, 69.95), (105.925, 69.95), (106.275, 70.30), (106.275, 71.2245)], 0.2)
move('C451', 105.145, 70.80, 0)                       # pad 1 VBIAS (104.665), pad 2 GND (105.625)
track(P1 + 'VBIAS', [(104.30, 71.90), (104.30, 71.30), (104.665, 70.935), (104.665, 70.80)], 0.2)
via('GND', 105.625, 71.9745)                          # same spot as the old VBIAS via, now GND
track('GND', [(105.625, 70.80), (105.625, 71.9745), (105.625, 72.425), (105.70, 72.50)], 0.25)

# port 2
rm_net_copper(P2 + 'VBIAS')
rm_track('GND', F, (98.825, 76.0745), (98.825, 76.695))    # stub to the old C551 GND pad (its via stays as a stitch)
move('C551', 96.67, 70.80, 0)                         # pad 1 VBIAS (96.19), pad 2 GND (97.15)
track(P2 + 'VBIAS', [(95.75, 71.90), (95.75, 71.30), (96.19, 70.86), (96.19, 70.80)], 0.2)
via('GND', 97.15, 71.65)
track('GND', [(97.15, 70.80), (97.15, 72.50)], 0.25)

# ---------------------------------------------------------------- tweak 8: BLE RF feed on F.Cu only
# C313 (15 pF series cap) turns 180 deg so its RFIO pad sits right above U301 pin 4: the feed is now 0.5 mm of F.Cu
# between the two pads instead of two vias and 2.4 mm on In3. The node pad lands next to the DNP shunt C314 (stub 5.2 ->
# 0.9 mm) and reaches R321 over the top of C313. No teardrops on these nets.
M = '/MCU/'
rm_net_copper(M + 'RFIO')
rm_net_copper('Net-(C313-Pad2)')
move('C313', 116.7592, 117.9576, 180)                 # pad 1 RFIO (117.239), pad 2 node (116.279)
track(M + 'RFIO', [(117.7196, 119.3316), (117.47, 119.082), (117.47, 118.189), (117.2392, 117.9576)], 0.2)
track('Net-(C313-Pad2)', [(115.3668, 117.9576), (116.2792, 117.9576)], 0.2)
track('Net-(C313-Pad2)', [(116.2792, 117.9576), (116.2792, 117.63), (116.5792, 117.33), (117.808, 117.33), (118.108, 117.63), (118.108, 117.9576)], 0.2)

pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.BuildConnectivity()
pcbnew.SaveBoard(DST, b)
print('\n'.join(log))
