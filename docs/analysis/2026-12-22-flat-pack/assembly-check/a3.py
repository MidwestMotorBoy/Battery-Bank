from base import *
# port cover hooked and rolled with the lid still high on its lips
sh=U(*[hu[n] for n in('J401','J501')]);px,pz_=XR-JD/2,ZLG
G=grd
import sys
for up in (0,.3,.6,.9):
    L=U(lid,sh).translate((0,0,up)); w=[]
    for a in (0,1,2,4,8,14,22,32):
        best=None
        for dx in (0,.1,.3,.6,1.,2.):
            for dz in (0,.05,-.15,-.4,-1.):
                q=G.translate((-px,0,-pz_)).rotate((0,a,0)).translate((px+dx,0,pz_+dz)); v=(q^L).volume()+(q^cup).volume()
                if best is None or v<best[0]: best=(v,dx,dz)
                if v<2e-3: break
            if best[0]<2e-3: break
        w.append((a,round(best[0],2)))
    print('lid + ports high by',up,'overlap by angle',w,flush=True)
