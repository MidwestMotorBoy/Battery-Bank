from base import *
sh=U(*[hu[n] for n in('J401','J501')]);px,pz_=XR-JD/2,ZLG; xr=.4
for rear,front in((.4,0),(.4,.15),(.8,0),(0,.3)):
    a0=np.degrees((rear-front)/(XR-xr)); L=lid.translate((-XR,0,-ZL)).rotate((0,a0,0)).translate((XR,0,ZL+front)); o=[]
    for a in(0,1,2,4,8,14,22):
        best=9e9
        for dx in(0,.1,.3,.6,1.):
            for dz in(0,-.15,-.4,.05):
                q=grd.translate((-px,0,-pz_)).rotate((0,a,0)).translate((px+dx,0,pz_+dz)); best=min(best,(q^L).volume()+(q^cup).volume())
                if best<2e-3: break
            if best<2e-3: break
        o.append((a,round(best,2)))
    print('lid back',rear,'front',front,'high:',o,flush=True)
