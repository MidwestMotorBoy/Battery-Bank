"""Tolerance check of the plastic board mount and of sliding the core into the cup. All mm. Print numbers as in stack.py (owners' data of the H2 series,
not the H3C): inside sizes 0.10 per side too small on stock settings, outside sizes 0.03 per side too big; tuned: 0. Board: JLC outline +-0.2, routed slot
+-0.15, thickness +-10 % (taken as +-2.5 sd). Cell (70P): 70.8 +-0.2 long, 21.2-21.5 wide."""
import numpy as np
n=400_000; rng=np.random.default_rng(3); N=lambda s:rng.normal(0,s,n)
P={'stock':(.10,.045,.03,.03,.04,.06),'tuned':(0.,.02,0.,.02,.03,.05),'nylon service':(0.,.05,0.,.05,.06,.08)}     # inside bias, sd; outside bias, sd (per side); sd of a printed position; warp of the cup over its width
def run(p,back=.3,cellg=.25,guide=.22,shk=.85,hole=1.15,brb=1.5,cpre=.6,shelf=.65):
    ib,isd,ob,osd,ps,w=P[p]; I=ib+N(isd); O=ob+N(osd); r={}
    slack=2*back-2*I-2*O-np.abs(N(w))-np.abs(N(ps*1.4)); r['core slides in, side blocks']=slack>.02
    cr=rng.uniform(10.60,10.75,n); slack=2*(cellg+(10.80-cr))-2*I-np.abs(N(w))-np.abs(N(ps*1.4)); r['core slides in, cells at the foot ribs']=slack>.02
    slot=N(.06); r['button shank through the slot, z']=1.1+slot/2-(shk+O)>0
    ok=np.ones(n,bool)                                            # a left and a right button in one holder: common shift is taken up by the board, the difference must fit
    for _ in range(2): d=N(ps*1.4)+N(.05); ok&=np.abs(d)/2<(1.3+slot/2-shk-O)+(hole-I-shk-O)
    r['holes meet the slots, y']=ok
    r['barb wider than its hole by 0.2 per side']=(brb+O)-(hole-I)>.2
    r['guides fit the notches']=2*guide-2*O-N(.08)-np.abs(N(ps*1.4))>0
    top=N(ps*1.4)+N(.08)+N(.05)                                    # cup depth, board length, lid seat: the columns stand on the cup's floor and the board rests on the lid
    r['columns reach the board, 3 N or more']=cpre+top>.16
    gap=-.3+N(.1)+N(ps*1.4)+N(ps*1.4)+N(.08)+N(.05)                # drawn cell 71.1 long, real 70.8 +-0.2; holder plates top and bottom, board length, lid seat
    r['board clears the last-stop shelf']=gap>-shelf
    w=.95+2*O; r['walls keep the cans 0.5 mm apart']=w>.5                       # printed wall between two cans, 0.9 mm between the largest cans
    r['cells go in beside the walls']=22.75-2*cr+N(ps*1.4)-w>0
    r['cells go into the holes']=(10.80+.2-I)-cr>.02
    return r
def dots(p,pre=.1,R=4.,E=34.):      # still force of one dot on its inductor, N (ball on a flat part, slow TPU 95A), core sitting in the middle of its 0.3 mm play
    ib,isd,ob,osd,ps,w=P[p]; c=pre+N(.064)+N(.05)+N(ps*1.4)+N(.05)+N(w)/2
    return 4/3*E*R**.5*np.maximum(c,0)**1.5
if __name__=='__main__':
    R={p:run(p) for p in P}
    print(' '*44+' | '.join(f'{p:>14}' for p in R))
    for k in next(iter(R.values())): print(f'{k:42}',' | '.join(f'{100*v[k].mean():14.1f}' for v in R.values()))
    print(f"{'everything':42}",' | '.join(f'{100*np.all(list(v.values()),0).mean():14.1f}' for v in R.values()))
    for p in P: f=dots(p); print(f'{p}: dot on inductor, still force N: median {np.median(f):.0f}, 95 % below {np.quantile(f,.95):.0f}, 99.9 % below {np.quantile(f,.999):.0f}')
