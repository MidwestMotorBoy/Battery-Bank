from flat2 import *
import mount as MT, numpy as np
A=MT.mholder(True);B=MT.mholder(False)
def stop(h,D=2*CR,far=0.):   # two neighbours pushed toward each other until the plastic has to give 0.02 mm3
    for d in np.arange(0,.4,.01):
        c=[cyl((PR,yc+s*(PI/2-d-(CR-D/2)*0),Zc0+.02),(PR,yc+s*(PI/2-d),Zc1-.02),D/2) for s in(-1,1)]
        if sum((h^q).volume() for q in c)>.05: return round(PI-D-2*d,2)
    return 'touch'
for yc in(-PI,0,PI):
    print('gap y=%.1f'%yc,{f'can {D}':(stop(A,D),stop(B,D)) for D in(21.50,21.35,21.20)})
print('bodies',len(A.decompose()),len(B.decompose()),'clash with cans',[(h^q).volume() for h in(A,B) for q in fcells])
print('mass',round((A.volume()+B.volume())*1.01e-3,2))
wm=U(*[U(wire(w['pts'],w['r']),wire(w['bare'],w['rb'])) for w in FW.values()])
print('wires',round((wm^A).volume(),3),round((wm^B).volume(),3))
