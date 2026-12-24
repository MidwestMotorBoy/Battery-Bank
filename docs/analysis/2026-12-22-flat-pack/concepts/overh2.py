from mount import *
import sys
w=sys.argv[1]; m=mholder(w=='ht'); 
if w=='ht': m=m.rotate((180,0,0)).translate((0,0,ZT))
b=m.bounding_box(); print(w,'plate z',round(b[2],2),'height',round(b[5]-b[2],1)); prev=None
for z in np.arange(b[2]+.1,b[5],.2):
    s=m.slice(float(z))
    if prev is not None:
        for p in (s-prev.offset(.3,R_)).decompose():
            if p.area()>1.2: print(' %.1f'%(z-b[2]),round(p.area(),1),[round(v,1) for v in p.bounds()])
    prev=s
