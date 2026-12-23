"""Every part of the flat pack as its own STL, at its assembled place, for the drop model. python3 export_parts.py OUTDIR"""
import sys, os
from flat2 import *
import mount as MT
from coupon import stl
o=sys.argv[1]; os.makedirs(o,exist_ok=True); up=lambda m:m.translate((0,0,ZL-ZT))      # the core sits up against the lid
s,b=bump2(True); s2,b2=bump2(False)
P=dict(cup=MT.mcup(),lid=lid2(),rim_lips=rimlip(),port_lips=lips2_bent(),guard=guard(),guard_pad=gpad(),pad=pad2(),bumper_top_slab=s,bumper_top_band=b,bumper_bottom_slab=s2,bumper_bottom_band=b2,side_strips=strips_side(),cushion_top=face(True),cushion_bottom=face(False),cushion_back_top=back(True),cushion_back_bottom=back(False),vent_patch=vpatch(),
 holder_top=up(MT.mholder(True)),holder_bottom=up(MT.mholder(False)),pins=up(pins()),cells=up(U(*fcells)),nickel=up(fstrips()),board_pegs=up(MT.pegs()),board_caps=up(MT.caps()),board_shims=up(MT.shims()),cup_dots=MT.dots(),gel=up(gel()-U(*fcells)))
for k,m in P.items(): stl(f'{o}/{k}.stl',m); print(f'{k:20s} {m.volume()/1000:8.2f} cm3  bodies {len(m.decompose())}')
print('lid screws (x, y)',[tuple(round(v,2) for v in p) for p in FSCR])
