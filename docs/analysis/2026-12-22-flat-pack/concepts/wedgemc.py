"""O-ring in a 45 deg funnel (triangular gland): it drops in loose round the port, and the port cover presses it down when the screws go in. Same errors as lipmc.py, plus the cover's height.
The squeezed cord is taken as the circle that fits between the port's side, the 45 deg wall and the cover: its size is 0.586 x the funnel's width w at the cover."""
import numpy as np
from lipmc import errs,SC,n
from oringmc import F
c0,K=1.46,2-2**.5; P=list(SC)[:2]
for w in(1.8,1.9,1.95,2.0,2.05,2.1):
    o=[]
    for sc in P:
        for a,b in((0,0),(.15,.10),(.25,.25),(.35,.25),(.5,.25)):
            e,_=errs(sc,a,b); rg=np.random.default_rng(1); c=(c0+rg.uniform(-.08,.08,n))[:,None,None,None]; h=(rg.normal(0,.05,n)[:,None]+rg.normal(0,.04,(n,2)))[:,:,None,None]
            q=1-K*(w-e+h)/c; s=(q>.08).all((1,2,3)); o.append('%3d/%3d'%(100*s.mean(),100*(s&(q<.40).all((1,2,3))).mean()))
    q0=1-K*w/c0; d=K*.25/c0; r=c0/2; print(f'w {w:.2f} squeeze {100*q0:.0f} %, stands {r*(1+2**.5)-w+r:.2f} mm proud |',' '.join(o[:5]),'|',' '.join(o[5:]),f'| cover force per port {29.6*1.5*F(q0,2.5):.0f} N, side load at .25 shift {8.4*1.5*(F(q0+d,2.5)-F(max(q0-d,0),2.5)):.0f} N (50A; 70A about double)')
print('shifts 0, .15, .25, .35, .5; stock | tuned; sealed / sealed and never over 40 %')
