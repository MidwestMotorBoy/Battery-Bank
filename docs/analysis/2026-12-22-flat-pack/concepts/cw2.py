import sys, numpy as np
from tilt_run import *
from tilt import sim, prof
from concurrent.futures import ProcessPoolExecutor
def prof2(outer,inner,CW):
    o=[]; lo=min(np.asarray(p)[:,0].min() for p in outer.to_polygons())
    for a,b in((-CW,CW),(-99,-CW),(CW,99)):
        c=outer^rect(-20,3,a,b); k=inner^rect(-20,3,a,b); l,g,t,dy=prof(c,k,'back'); o.append((l-lo+g,t,dy))
    return lo,o
def ends(X,CW,rt,rb,rs,rec=1.5):
    """X extra cushion on the flat of the back; rs density of the corner bands"""
    out=lambda c:csU(c,c.translate((-X,0))^rect(-30,3,-CW,CW)) if X else c
    lt,T=prof2(out(top),rimo,CW); lb,B=prof2(out(top),wall,CW)
    return [(76.2,0.,[(9.9,q,g,t,dy) for q,(g,t,dy) in zip((rt,rs,rs),T)]),(78,0.,[(7.,.3,T[0][0]+rec+X,T[0][1]+15,T[0][2])]),(4.65,0.,[(9.9,q,g,t,dy) for q,(g,t,dy) in zip((rb,rs,rs),B)]),(1.5,0.,[(3.,.3,B[0][0]+rec+X,B[0][1]+15,B[0][2])])],[round(float(T[0][1].min()),1),round(float(B[0][1].min()),1),round(float(T[1][0].min()),1)]
def one(j):
    X,CW_,rt,rb,rs=j; e,t=ends(*j); r=sim(e,dt=2e-6); return j,t,[round(float(x),2) for x in r['sink'][::2]],float(r['peak_kN']),float(r['spin_rad_s'])
if __name__=='__main__':
    J=[(0,38.,.24,.26,1.)]+[(X,38.,rt,rb,1.) for X,q in((0,((.2,.22),(.22,.24))),(1.,((.2,.22),(.22,.24),(.24,.26))),(2.,((.18,.2),(.2,.22),(.22,.24))),(3.,((.17,.19),(.19,.21),(.21,.23)))) for rt,rb in q]
    with ProcessPoolExecutor(4) as ex:
        for r in ex.map(one,J): print(*r,flush=True)
