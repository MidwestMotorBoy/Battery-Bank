from base import *
# soft pad with columns, free height, against the bottom end of the module on its way in, with sideways error
hbU=U(hb,CA); wm=U(*WM.values()); pd=MT.mpad(True); col=MT.columns(True)
print('pad vs cup',V(pd,cup),'gap',round(pd.min_gap(cup,2),2))
print('wires over pad: gap',{k:round(w.min_gap(MT.mpad(False),3),2) for k,w in WM.items()},'wires vs cup',{k:round(w.min_gap(cup,4),2) for k,w in WM.items()})
for dx,dy in((0,0),(.3,0),(-.3,0),(0,.3),(.5,0),(-.5,0),(0,.5),(.6,.6)):
    print('module off by',(dx,dy),{d:(V(hb.translate((dx,dy,d)),col),V(wm.translate((dx,dy,d)),col)) for d in(0,2,4,6,6.8,7.2)},flush=True)
sag=[]
for s in(.3,.5,.8,1.2,2.): sag.append((s,V(wm.translate((0,0,-s)),pd),V(wm.translate((0,0,-s)),cup)))
print('wires hanging lower by',sag)
