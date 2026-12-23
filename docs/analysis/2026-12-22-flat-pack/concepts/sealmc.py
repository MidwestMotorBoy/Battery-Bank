"""How much print error each seal can take: Monte Carlo of the squeeze at every side of both USB-C rings, and of the rim seal.
All spreads are +-3 sigma. A seal 'works' if every side stays inside its window [min, max] of interference (mm per side)."""
import numpy as np
rng=np.random.default_rng(1); n=400_000; g=lambda s,*sh: rng.normal(0,s/3,(n,*sh))
def ports(s0,lo,hi,err,ring=.15,place=.10,cap=9):
    r=g(ring,2,2); b=g(err,2,2)                       # ring and hole size error per side, [port, axis]
    d=g(place,2,2)+g(err*.7,2,2); d-=d.mean(1,keepdims=True)   # port-to-port position error left after the board or lid has centred itself
    s=np.stack([s0+r+b+d,s0+r+b-d],-1); return ((s>lo)&(s<hi)).all((1,2,3)).mean(), np.percentile(s.min((1,2,3)),.1), np.percentile(s.max((1,2,3)),99.9)
S={'today: ring in a rigid bore':(.15,.03,.35),'solid TPU insert, 1.9 mm thick (first flat-pack idea)':(.30,.05,.70),'flexible TPU lip, 0.6 mm, held down by the guard (window from lipbend.py)':(.55,.10,.95)}
for err in (.10,.15,.25,.35):
    print('print error +-',err,'per side'); 
    for k,(a,b,c) in S.items(): p,mn,mx=ports(a,b,c,err); print(f'   {k:55} works {100*p:5.1f} %   squeeze seen {mn:5.2f} .. {mx:4.2f}, window {b}..{c}')
def rim(s0,lo,hi,err,m=40): # m independent spots round the rim: size error common, plus local wall bow
    s=s0+g(err)[:,None]+g(err*.7,m); return ((s>lo)&(s<hi)).all(1).mean()
n=60_000
for err in (.15,.25,.35): print('rim, error',err,{'today: 2 mm O-ring, 24 % radial':round(100*rim(.476,.20,.72,err),1),'flat 0.9 mm TPU sheet (first idea)':round(100*rim(.20,.08,.32,err),1),'flexible lip on the rim, 1.6 mm tall':round(100*rim(.65,.10,1.25,err),1)})
# lip stiffness: cantilever strip per mm of length, F = E t^3 d / (4 L^3); E from Gent for Shore A
E=lambda A:.0981*(56+7.62336*A)/(.137505*(254-2.54*A))
for A in (75,85,95):
    e=E(A)
    print('Shore',A,'E',round(e,1),'MPa; rim lip 0.8x2.2 N/mm at .1/.65/1.2',[round(e*.8**3*d/(4*2.2**3),3) for d in(.1,.65,1.2)])
A=np.pi*.0063**2/4; v=12.5e-3/60/A; print('IPX5 jet speed',round(v,1),'m/s, stagnation pressure',round(.5*1000*v*v/1000,1),'kPa')
# flat sheet clamp load: 0.9 mm sheet, 1.7 mm wide rim, 0.2 mm squeeze
for A_ in (75,95):
    e=E(A_); w,t,L=1.7,.9,214; sf=w/(2*t); Ec=e*(1+2*sf**2); print('flat sheet Shore',A_,'clamp force',round(Ec*.2/t*w*L),'N')

# two rim lips. lift = how far the lid edge rises between the screws at worst (earfe.py): 0.19 mm at double-lip force
def rim2(s0,lo,hi,err,lift,m=40):
    s=s0-lift*rng.random((n,m))+g(err)[:,None]+g(err*.7,m); s2=s+g(err*.3,m); a,b=((s>lo)&(s<hi)).all(1),((s2>lo)&(s2<hi)).all(1); return a.mean(),b.mean(),(a|b).mean()
for err in (.15,.25,.35): print('double rim lip with lid lift, error',err,[round(100*v,1) for v in rim2(.65,.10,1.25,err,.19)],'(each lip, at least one)')
