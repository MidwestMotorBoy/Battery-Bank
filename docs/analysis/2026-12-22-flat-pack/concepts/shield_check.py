from flat2 import *
import mount as MT, numpy as np
A=MT.mholder(True);B=MT.mholder(False); H=U(A,B); CA=U(*fcells)
for n,w in FW.items():
    y,z=w['hole']; 
    for dy,dz in((0,0),(.9,0),(-.9,0),(0,.9),(0,-.9)):
        r=px_(circ(y+dy,z+dz,.1),10,XB); p=[(round(q.bounding_box()[0],2),round(q.bounding_box()[3],2)) for q in (r^H).decompose()]; c=(r^CA)
        print(n if dy==dz==0 else '   ',(round(y+dy,1),round(z+dz,1)),'can front at',round(c.bounding_box()[3],2) if c.volume()>0 else '-', 'plastic',p[-2:])
