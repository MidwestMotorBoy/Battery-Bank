"""Tolerance check of the plastic board mount and of sliding the core into the cup. All mm. Print numbers as in stack.py (owners' data of the H2 series,
not the H3C): inside sizes 0.10 per side too small on stock settings, outside sizes 0.03 per side too big; tuned: 0. Board: JLC outline +-0.2, routed slot
+-0.15, thickness +-10 % (taken as +-2.5 sd). Cell: 70.8 +-0.15 long (2 sd, assumed), 21.5-21.85 wide."""
import numpy as np
n=400_000; rng=np.random.default_rng(3); N=lambda s:rng.normal(0,s,n)
P={'stock':(.10,.045,.03,.03,.04,.06),'tuned':(0.,.02,0.,.02,.03,.05),'nylon service':(0.,.05,0.,.05,.06,.08)}     # inside bias, sd; outside bias, sd (per side); sd of a printed position; warp of the cup over its width
def run(p,back=.2,cellg=.15,sy=1.0,sz=.9,by=1.15,bz=1.0,foot=.1,guide=.18,hole=.25,shank=.10,shimmax=.3):
    ib,isd,ob,osd,ps,w=P[p]; I=ib+N(isd); O=ob+N(osd); r={}
    slack=2*back-2*I-2*O-np.abs(N(w))-np.abs(N(ps*1.4)); r['core slides in, side blocks']=slack>.02
    cr=rng.uniform(10.75,10.925,n); slack=2*(cellg+(10.925-cr))-2*I-np.abs(N(w))-np.abs(N(ps*1.4)); r['core slides in, cells at the foot ribs']=slack>.02
    slot=N(.06); r['barb through slot, z']=1.1+slot/2-(bz+O)>.0; r['barb through slot, y']=1.3+slot/2-(by+O)>.0
    r['foot into its pocket']=foot-I-O>.0; r['shank through holder hole, y']=hole-I-O>0
    ok=np.ones(n,bool)                                            # all four pegs must find their slots
    for _ in range(2):                                            # a left and a right peg in one holder: common shift is taken up by the board, the difference must fit
        d=N(ps*1.4)+N(.05); ok&=np.abs(d)/2<(1.3+slot/2-sy-O)+np.clip(foot-I-O,0,None)
    r['pegs meet the slots, y']=ok
    r['guides fit the notches']=2*guide-2*O-N(.08)-np.abs(N(ps*1.4))>0
    gap=N(.075)+N(ps*1.4)+N(ps*1.4)+N(.08)+N(.05); r['a shim fits the height']=np.abs(gap)<shimmax+.05      # cell length, holder plates top and bottom, board length, lid seat
    r['foot clear of the can']=.47+(10.925-cr)-N(.04)-O>.1
    return r
if __name__=='__main__':
    sets={'now (3a152bb)':{},'proposed':dict(back=.3,cellg=.25,sy=.9,by=1.1,bz=.9,foot=.2,guide=.22,hole=.35)}
    R={(s,p):run(p,**k) for s,k in sets.items() for p in P}
    print(' '*44+' | '.join(f'{s[:8]} {p[:6]}' for s,p in R))
    for k in next(iter(R.values())): print(f'{k:42}',' | '.join(f'{100*v[k].mean():14.1f}' for v in R.values()))
    print(f"{'everything':42}",' | '.join(f'{100*np.all(list(v.values()),0).mean():14.1f}' for v in R.values()))
