from flat2 import *
for n,t in(('top',True),('bottom',False)):
    h=fholder(t); b=h.bounding_box()
    for z in np.arange(b[2]+.25,b[5],1.):
        c=h.slice(float(z)); th=c-c.offset(-.2,R_).offset(.21,R_); a=[(round(p.area(),3),[round(float(v),1) for v in p.bounds()]) for p in th.decompose() if p.area()>.05]
        print(n,'z %.1f'%z,'front face (x>21.5):',[q for q in a if q[1][0]>21.4],'other:',[q for q in a if q[1][0]<=21.4])
