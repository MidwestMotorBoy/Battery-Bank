"""A bought silicone O-ring pushed from outside into the gap between the port's own ring and the lid's opening, held in by the port cover. Same errors as lipmc.py.
sealed: at least 8 % squeeze all round; ok: also never over 40 % (goes in by hand, doesn't push hard on the port). Load: Lindley's formula for a round cord."""
import numpy as np
from lipmc import errs,SC,SH,n
PER=2*(10.35+4.57)-(8-2*np.pi)*1.97
def F(q,E): q=np.clip(q,0,.6); return E*(1.25*q**1.5+50*q**6)      # N/mm per mm of cord diameter
P=list(SC)[:2]
for ID,cs in((8.,1.5),(7.65,1.78),(8.,1.2),(8.,2.)):
    st=PER/(np.pi*(ID+0))-1; c=cs*(1-.5*st)      # stretched cord gets thinner
    print(f'O-ring {ID} x {cs}: stretch {100*st:.0f} %, cord {c:.2f}')
    for g in(.80,.85,.9,.95,1.0,1.05,1.1,1.15,1.2,1.25,1.3,1.4):
        if not .12<1-g/c<.38: continue
        o=[]
        for sc in P:
            for a,b in ((0,0),(.15,.10),(.25,.25),(.35,.25),(.5,.25)):
                e,_=errs(sc,a,b); q=1-(g-e)/(c+np.random.default_rng(1).uniform(-.08,.08,n))[:,None,None,None]
                s=(q>.08).all((1,2,3)); o.append('%3d/%3d'%(100*s.mean(),100*(s&(q<.40).all((1,2,3))).mean()))
        q0=1-g/c; sh=.25/c; side=8.4*cs*(F(q0+sh,2.5)-F(max(q0-sh,0),2.5))
        print(f'  gap {g:.2f} ({100*q0:.0f} %)',' '.join(o[:5]),'|',' '.join(o[5:]),f'| side load at .25 shift {side:.1f} N')
# height: the ring's side reaches up to z 80.1 as drawn (+SEAT); the O-ring's middle sits at 79.6 +- 0.1. It still seals if the port's side backs up its middle.
c=1.46
for g in(.95,1.0,1.05):
    o=[]
    for sc in P:
        for a,b in SH:
            e,z=errs(sc,a,b); rg=np.random.default_rng(1); q=1-(g-e)/(c+rg.uniform(-.08,.08,n))[:,None,None,None]; mid=rg.uniform(-.1,.1,(n,2))
            for need in(.05,.2): o.append('%3d'%(100*((q>.08).all((1,2,3))&(.5+z-mid>need).all(1)).mean()))
    print(f'  gap {g} with height: ',' '.join(o))
print('  (0/0, .15/.10, .25/.25, .15/.35, each with 0.05 and 0.20 mm of side needed above the middle; stock then tuned)')
print('columns: shifts 0, .15, .25, .35, .5 mm; stock | tuned')
