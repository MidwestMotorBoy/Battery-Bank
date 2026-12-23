"""Lid held by screws OUTSIDE the seal: squeeze left at the two rim lips. Same plate model as lidfe.py; lips act as springs."""
import lidfe, numpy as np, sys
from flat2 import *
import scipy.sparse as sp, scipy.sparse.linalg as sl
from matplotlib.path import Path
E,nu=1670.,.4
src=open('lidfe.py').read().split("if __name__")[0]
src=src.replace("out=cav.offset(3.8,R_)","out=OUT").replace("for a,c in FSCR","for a,c in EARS_").replace("in EARS_)<2.6","in EARS_)<FR").replace("cav.offset(2.4,R_)","cav.offset(LP,R_)").replace("out.offset(-fw,R_)","cav.offset(4.2,R_).offset(-fw,R_)")
LP=3.0;  RC=cav.bounds()
def nearest(y,off,front):      # point on the offset outline at this y, front or back
    P=np.vstack([np.asarray(p) for p in cav.offset(off,CS.__init__.__self__ if False else R_).to_polygons()]); xs=[]
    for a,b in zip(P,np.roll(P,-1,0)):
        if (a[1]-y)*(b[1]-y)<=0 and a[1]!=b[1]: xs.append(a[0]+(y-a[1])*(b[0]-a[0])/(b[1]-a[1]))
    return (max(xs) if front else min(xs),y)
if __name__=='__main__':
    print('PR',PR,'cav',[round(v,2) for v in RC],'today env x',XO+FACE)
    off=5.9
    for y in(30,33,36,39,42): print(y,[round(v,2) for v in nearest(y,off,True)],[round(v,2) for v in nearest(y,off,False)])
    c45=lambda s,fr:(PR+(1 if fr else -1)*(CR+CL+off)*.7071,s*(1.5*PI+(CR+CL+off)*.7071))
    B,F=lambda y:nearest(y,off,False),lambda y:nearest(y,off,True)
    C4=[c45(s,0) for s in(-1,1)]+[F(s*37) for s in(-1,1)]
    for nm,EARS_ in (('five',FSCR),('four, no middle back',FSCR[1:])):
        OUT=csU(cav.offset(LAND,R_),ears2(0,EARS_)); exec(src.replace('from flat2 import *',''))
        for FR in(1.0,1.6):
            for fl in(2.,3.): r=run(.24,flange=fl,fw=3.2); print(f'{nm}, hold radius {FR}, edge rib {fl}: squeeze left min {.65-r[0]:.2f} median {.65-r[1]:.2f} of 0.65 at {r[2]}, total {r[3]:.0f} N',flush=True)
