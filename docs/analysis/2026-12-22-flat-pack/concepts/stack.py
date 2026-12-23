"""Tolerance stack of the USB seal with real print numbers. All mm, per side. Overlap = how far the soft lip runs over the port's ring; drawn 0.55.
Too little (<0.10) leaks, too much (>0.95) folds or jams. Aged lip: 0.25 wanted (assumed).
Print numbers: owners' measurements of Bambu H2-series printers (holes 0.1-0.4 mm small in diameter untuned, outside sizes within about 0.1, +-0.02-0.05 after tuning).
No H3C numbers were found, and none for TPU lips, so those are assumptions taken from the H2 series."""
import numpy as np
rng=np.random.default_rng(5); n=200_000; N=lambda s,*sh: rng.normal(0,s,(n,*sh)); U=lambda a,b,*sh: rng.uniform(a,b,(n,*sh))
SC={ # opening error per side: mean, sd that is the same for every print, sd from print to print; sd of a printed position
 'H3C, stock settings':(+.10,.045,.02,.04), 'H3C, tuned with one test print':(0.,.02,.02,.03), 'H3C, stock, best of three lids':('pick',.045,.02,.04), 'Nylon from a service (+-0.3)':(0.,.03,.045,.06)}
LOC=('loose','shoulders','jig')      # loose: as drawn before; shoulders: chosen; jig: a separate setting tool
def build(sc,loc,ring=.05,edge=.067,conn=.033,parts=False):
    m,s1,s2,sp=SC[sc]; bias=(.10 if m=='pick' else m)+N(s1); op=bias[:,None,None]+N(s2,2,2); r=N(ring,2,2)
    if m=='pick': op=op-np.clip(np.round((bias+r.mean((1,2)))/.15),-1,1)[:,None,None]*.15      # he fits the lid that suits the ring
    x=N(.02)+N(sp)+N(sp); y0=N(sp)+N(sp); pp=N(conn/1.41,2,2)                                  # x: board face on the holder; both: pins in the holder, sockets in the lid
    if loc=='loose': x=x+U(-.4,.4)+U(-.2,.2); y=y0+U(-.3,.3)+U(-.4,.4)+U(-.2,.2)
    elif loc=='shoulders': y=y0+N(edge)+U(-.05,.05)
    else: x=x+U(-.08,.08); y=y0+U(-.08,.08)
    d=np.stack([x,y],-1)[:,None,:]+pp; s=np.stack([.55+op+r+d,.55+op+r-d],-1); return s.min((1,2,3)),s.max((1,2,3)),np.abs(d).max((1,2))
if __name__=='__main__':
    for sc in SC:
        for loc in LOC:
            a,b,d=build(sc,loc); q=lambda v:np.round(np.percentile(v,[2.5,50,97.5]),2)
            print(f'{sc:32} {loc:9} good {100*((a>.10)&(b<.95)).mean():5.1f}  aged {100*((a>.25)&(b<.95)).mean():5.1f}  too loose {100*(a<.10).mean():4.1f} too tight {100*(b>.95).mean():4.1f} | loosest spot {q(a)} tightest {q(b)} off-centre {q(d)}')
    print('spread of each item, +-2 sd: ring',.10,'board outline',.13,'connector on board',.07,'pins and sockets (two printed positions)',round(2*.04*1.41,2),'opening size',round(2*(.045**2+.02**2)**.5,2))
    for nom in(.45,.50,.55,.60):      # would a smaller drawn overlap suit an untuned printer better?
        a,b,d=build('H3C, stock settings','shoulders'); a,b=a+nom-.55,b+nom-.55; print('drawn',nom,'stock',round(100*((a>.10)&(b<.95)).mean(),1),'aged',round(100*((a>.25)&(b<.95)).mean(),1),end=' ; ')
        a,b,d=build('H3C, tuned with one test print','shoulders'); a,b=a+nom-.55,b+nom-.55; print('tuned',round(100*((a>.10)&(b<.95)).mean(),1),'aged',round(100*((a>.25)&(b<.95)).mean(),1))
