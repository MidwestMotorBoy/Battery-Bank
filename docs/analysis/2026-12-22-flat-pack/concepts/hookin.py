"""way in of the port cover: lip under the rim first, then roll the back edge down. Lists the overlap with lid, cup, port shells and the core at each angle, for the best small shift"""
from flat2 import *
import mount as MT
g=guard();l=lid2();c=MT.mcup();sh=U(*[MF.hull_points(BP[n].reshape(-1,3)) for n in('J401','J501')]);px,pz_=XR-JD/2,ZLG; w=0
for a in (0,.5,1,2,3,4,6,8,11,14,18,22,27,32,38):
    best=None
    for dx in (0,.1,.2,.3,.4,.6,.8,1.,1.5,2.):
        for dz in (0,.05,-.1,-.2,-.35,-.6,-1.):
            q=g.translate((-px,0,-pz_)).rotate((0,a,0)).translate((px+dx,0,pz_+dz)); v=[(q^m).volume() for m in(l,c,sh)]
            if best is None or sum(v)<sum(best[0])-1e-6: best=(v,dx,dz)
            if sum(best[0])<2e-3: break
        if sum(best[0])<2e-3: break
    w=max(w,sum(best[0])); print(a,[round(x,3) for x in best[0]],best[1:],flush=True)
print('straight up is blocked by the lip:',round((g.translate((0,0,.5))^c).volume(),2),'worst overlap on the way',round(w,3))
