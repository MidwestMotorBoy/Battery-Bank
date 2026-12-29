import sys
from mount import *
D=[0,2,5,10,16,20,24,28,32,36,40,45,50,54,58,62,66,70,76][int(sys.argv[1])::3]
V=lambda a,b:round((a^b).volume(),3); hu=[MF.hull_points(v.reshape(-1,3)) for v in BP.values()]; wm=[U(wire(w['pts'],w['r']),wire(w['bare'],w['rb'])) for w in FW.values()]
cp=U(mcup(),dots()); parts=dict(holders=U(holder_bottom(),holder_petg(),plugs(),rings()),buttons=buttons(),board=board(),parts=U(*hu),wires=U(*wm),cells=U(*fcells))
print({d:{k:V(m.translate((0,0,ZL-ZT+float(d))),cp) for k,m in parts.items() if V(m.translate((0,0,ZL-ZT+float(d))),cp)>0} for d in D},flush=True)
