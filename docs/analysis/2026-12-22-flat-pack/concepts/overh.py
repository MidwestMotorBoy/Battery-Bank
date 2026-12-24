from mount import *
import sys
which=sys.argv[1]; m={'cup':mcup,'lid':lambda:lid2(),'hb':lambda:mholder(False)}[which](); b=m.bounding_box(); h=.2; prev=None; out=[]
for z in np.arange(b[2]+.1,b[5],h):
    s=m.slice(float(z))
    if prev is not None:
        for p in (s-prev.offset(.35,R_)).decompose():
            if p.area()>1.: bb=p.bounds(); out.append((round(float(z),1),round(p.area(),1),[round(v,1) for v in bb], 'ISLAND' if (p.offset(.02,R_)^prev).area()<.01 and (s.decompose() and any((q^p).area()>0 and (q^prev).area()<.05 for q in s.decompose())) else ''))
    prev=s
print(which,len(out)); [print(o) for o in out[:40]]
