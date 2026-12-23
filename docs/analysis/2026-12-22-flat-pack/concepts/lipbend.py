"""How the soft port lip sits when the lid is on: 2-D slice, lip as a bending + stretching strip (TPU 80A, E 12 MPa), with frictionless contact against
the connector (ring band 1 mm tall, metal lip in front of it) and an optional rigid cover above. x = 0 at the clamped edge, z = 0 at the lid's inner face."""
import numpy as np
from scipy.optimize import least_squares
E=12.
def lip(t,free,over,cover=None,N=18,z0=78.75,hw=5.175,shell=4.8275,cg=.3):
    # ring wall at x=free from z 79.1 to 80.1; shell lip at free+(hw-shell) from 80.1 to 80.6
    L=free+over; h=L/N; R=(79.1-z0,80.1-z0); S=80.6-z0; dx=hw-shell; ks,kb=E*t/h,E*t**3/12/h; kp=400.
    def sd(x,z):      # penetration of a point with radius t/2 into the connector (union of 2 boxes), rounded
        r=t/2; out=0
        def boxpen(x,z,x0,z0_,z1):
            cx=np.maximum(x0-x,0); cz=np.maximum(np.maximum(z0_-z,z-z1),0); d=np.hypot(cx,cz); ins=(x>x0)&(z>z0_)&(z<z1); d=np.where(ins,-np.minimum(np.minimum(x-x0,z-z0_),z1-z),d); return np.maximum(r-d,0)
        return boxpen(x,z,free,R[0],R[1]),boxpen(x,z,free+dx,-5.,S)
    def en(u,parts=False):
        x=np.r_[0,h,u[:N-1]];z=np.r_[t/2,t/2,u[N-1:]]; dxx,dz=np.diff(x),np.diff(z); l=np.hypot(dxx,dz); th=np.unwrap(np.arctan2(dz,dxx)); a,b=sd(x[2:],z[2:])
        g=np.maximum(z[2:]+t/2-(cover-z0),0)*(x[2:]<free+dx-cg) if cover is not None else 0*a
        k=np.sqrt(kp*h); return (x,z,kp*h*(a.sum()+b.sum()),kp*h*g.sum()) if parts else np.r_[np.sqrt(ks)*(l-h),np.sqrt(kb)*np.diff(th),k*a,k*b,k*g]
    # start from the lip already swung outward, then lower the lid onto the ring
    al=np.arccos(min(1,max(.2,(free-t/2)/L)))+.15; s=np.arange(2,N+1)*h; u=np.r_[s*np.cos(al),t/2+s*np.sin(al)]
    r=least_squares(en,u,max_nfev=400); return en(r.x,True)
def case(c):
    t,free,cov=c; o_=f't {t} free {free} cover {cov}: '
    for o in(.1,.2,.3,.45,.6,.8,.95):
        x,z,F,G=lip(t,free,o,cov); o_+=f'[{o}: top {78.75+z.max()+t/2:.2f} ring {F:.2f} cover {G:.2f}] '
    return o_
if __name__=='__main__':
    from multiprocessing import Pool
    with Pool(4) as p:
        for r in p.imap(case,[(.8,1.4,None),(.6,1.4,None),(.6,1.4,80.3),(.6,1.1,None),(.6,1.1,80.3),(.6,1.1,80.4),(.6,1.2,80.4),(.6,1.4,80.4)]): print(r,flush=True)
