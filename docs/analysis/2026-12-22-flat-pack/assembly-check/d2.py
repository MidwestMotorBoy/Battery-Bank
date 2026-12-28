from base import *
# least room of the cover, real solids, path refined from c2-style search
px,pz_=XR-.6,ZLG; import sys
h=float(sys.argv[1]); O=U(lid.translate((0,0,h)),cup^box(25,40,-45,45,60,90)); g=(0.,0.); G=grd^box(10,40,-24,24,60,90)
for a in(.25,.5,1,1.5,2,3,4,6,9):
    best=(-1,0,0); q0=G.translate((-px,0,-pz_)).rotate((0,a,0)).translate((px,0,pz_))
    for st in(.12,.04,.02):
        c=best[1:] if best[0]>-1 else g
        for i in range(-2,3):
            for j in range(-2,3):
                v=(c[0]+i*st,c[1]+j*st); q=q0.translate((v[0],0,v[1])); ov=(q^O).volume(); r=-ov*.01 if ov>1e-4 else q.min_gap(O,.6)
                if r>best[0]: best=(r,*v)
    g=best[1:]; print('lid high',h,'angle',a,'room %.3f'%best[0],np.round(g,2),flush=True)
