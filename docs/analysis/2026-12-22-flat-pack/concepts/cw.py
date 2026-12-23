import sys; import flat2 as F
from tilt_run import *
def prof2(outer,inner,CW):
    lo=min(np.asarray(p)[:,0].min() for p in outer.to_polygons()); o=[]
    for a,b in((-CW,CW),(-99,-CW),(CW,99)):
        c=outer^rect(-20,3,a,b); k=inner^rect(-20,3,a,b); l,g,t,dy=prof(c,k,'back'); o.append((l-lo+g,t,dy))
    return lo,o
for CW in(35.,39.,42.):
    lt,T=prof2(top,rimo,CW); lb,B=prof2(top,wall,CW); lo=min(lt,lb)
    for rt,rb,rec in((.24,.26,1.5),(.24,.30,1.5),(.20,.26,1.5)):
        e=[(76.2,lt-lo,[(9.9,q,g,t,dy) for q,(g,t,dy) in zip((rt,1.,1.),T)]),(78,lt-lo,[(7.,.3,T[0][0]+rec,T[0][1]+15,T[0][2])]),(4.65,lb-lo,[(9.9,q,g,t,dy) for q,(g,t,dy) in zip((rb,1.,1.),B)]),(1.5,lb-lo,[(3.,.3,B[0][0]+rec,B[0][1]+15,B[0][2])])]
        r=sim(e); print(CW,'back',rt,rb,[round(float(x),2) for x in r['sink'][::2]],float(r['peak_kN']),float(r['spin_rad_s']),flush=True)
