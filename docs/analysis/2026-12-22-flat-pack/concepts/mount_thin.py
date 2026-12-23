from mount import *
import sys
which=sys.argv[1]; m,z0,z1={'hb':(mholder(False),2.1,24),'ht':(mholder(True),57.1,78.6),'cup':(mcup(),8,71)}[which]
w=[]
for z in np.arange(z0,z1,.35):
    c=m.slice(float(z)); t=c-c.offset(-.19,R_).offset(.2,R_)
    for q in t.decompose():
        if q.area()>.05: w.append((round(float(z),1),[round(v,1) for v in q.bounds()],round(q.area(),2)))
print(which,len(w),w[:8],'bodies',len(m.decompose()))
