"""Board-face 1 m drop, two masses (cup 0.07 kg, cells+board 0.334 kg) in one direction. First-order sizing, not FE.
Bumper laws as bumper_struct.py (TPU 95A, impact E 40 MPa): honeycomb plateau 3.4 E rho^3 (vertical walls), solid = E*strain stiffening.
Rib stiffness from ribfe.py: 0.15 mm per 1,000 g of the cells. gap = play between cans and ribs."""
import numpy as np
E=40.; M1,M2=.070,.334; G=9.81; KR=M2*1000*G/.15   # N/mm
def sig(e,rho):
    e=max(e,0.)
    if rho>=.99: return E*e/(1-min(e,.93))
    p=3.4*E*rho**3; el=min(E*rho*e,p); d=1-1.4*rho
    return el+(E*rho*max(0,e-.8*d)**2*60 if e>.8*d else 0)
def run(t,A,rho,gap,h=1.,dt=5e-7,cr=.06,t2=None):
    v=-np.sqrt(2*G*h)*1000; y1=0.;y2=gap;v1=v2=v; pk=0;em=0; c=2*cr*np.sqrt(KR*1000*M2)/1000
    for _ in range(int(.012/dt)):
        d=-y1; e=d/t; F=(sig(e,rho)*A if t2 is None else (sig(e,rho)+sig((d-0.)/t2,rho))*A/2) if d>0 else 0.
        if d>0 and v1>0: F*=.6                              # TPU hysteresis on the way back
        s=y1-y2+0.; pen=s if s>0 else 0.; R=max(0.,KR*pen+c*(v1-v2)) if pen>0 else 0.
        v1+=((F-R)/M1*1000-9810)*dt; v2+=(R/M2*1000-9810)*dt; y1+=v1*dt; y2+=v2*dt
        pk=max(pk,R/M2/G); em=max(em,e)
        if v2>0 and v1>0 and d<=0: break
    return pk,em
if __name__=='__main__':
    A0=2*7*53
    for nm,t,A,r,t2 in [('today-style solid bands, 2 mm',2,A0,1.,None)]+[('honeycomb 3.4 mm rim + 4.6 mm wall',3.4,A0,q,4.6) for q in (.22,.24,.26,.28,.30)]:
        print(f'{nm:36s} fill {r}',' '.join(f'play {g} mm: {p:5.0f} g, squash {e:.2f}' for g in (0.,.2,.4) for p,e in [run(t,A,r,g,t2=t2)]))
