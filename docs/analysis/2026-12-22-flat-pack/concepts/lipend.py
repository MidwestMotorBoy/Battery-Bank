"""The port lip at the round ends of the port, where it has to stretch as well as bend. Same strip model as lipbend.py, plus the hoop stretch:
the clamped edge has radius rc+free there and the hole's edge rc-over (rc: corner radius of the port's ring). r=None is the straight side."""
import sys, numpy as np
from scipy.optimize import least_squares
E=12.
def lip(t,free,over,rc=None,cover=80.35,N=18,z0=78.75,shell=.3475,cg=.35,dz=0.,E=E):
    L=free+over; h=L/N; R=(79.1+dz-z0,80.1+dz-z0); S=80.6+dz-z0; dx=shell; ks,kb=E*t/h,E*t**3/12/h; kp=400.; x0=np.arange(N+1)*h
    def boxpen(x,z,xa,za,zb):
        r=t/2; cx=np.maximum(xa-x,0); cz=np.maximum(np.maximum(za-z,z-zb),0); d=np.hypot(cx,cz); ins=(x>xa)&(z>za)&(z<zb)
        d=np.where(ins,-np.minimum(np.minimum(x-xa,z-za),zb-z),d); return np.maximum(r-d,0)
    Ro=None if rc is None else rc+free
    def en(u,full=False):
        x=np.r_[0,h,u[:N-1]]; z=np.r_[t/2,t/2,u[N-1:]]; dxx,dzz=np.diff(x),np.diff(z); l=np.hypot(dxx,dzz); th=np.unwrap(np.arctan2(dzz,dxx)); k=np.sqrt(kp*h)
        w=np.ones(N+1); hoop=np.zeros(N+1)
        if Ro is not None: r0=np.maximum(Ro-x0,.05); w=r0/rc; hoop=(Ro-x)/r0-1      # everything per mm of ring edge
        a,b=boxpen(x[2:],z[2:],free,*R),boxpen(x[2:],z[2:],free+dx,-5.,S); g=np.maximum(z[2:]+t/2-(cover-z0),0)*(x[2:]<free+dx-cg)
        if full:
            m=(a>1e-4)&(x[2:]<free); dep=(80.1+dz-z0-z[2:][m]).max() if m.any() else -9.      # how far below the ring's front edge the lowest point touches its side
            return x,z,kp*h*a.sum(),kp*h*b.sum(),kp*h*g.sum(),hoop.max(),dep
        wm=np.sqrt((w[1:]+w[:-1])/2); return np.r_[np.sqrt(ks)*(l-h)*wm,np.sqrt(kb)*np.diff(th)*np.sqrt(w[1:-1]),np.sqrt(E*t*h*w)*hoop,k*a,k*b,k*g]
    # lower the lid first (lip swings outward), then the cover in steps, with contact getting stiffer: large overlaps don't converge in one go
    al=np.arccos(min(1,max(.2,(free-t/2)/L)))+.15; s=np.arange(2,N+1)*h; u=np.r_[s*np.cos(al),t/2+s*np.sin(al)]; c1=cover
    for cover_,kp_ in [(99.,20.),(99.,100.),(99.,400.)]+[(c1+q,400.) for q in np.linspace(max(0,z0+u[N-1:].max()+t/2-c1),0,12)]:
        cover,kp=cover_,kp_; r=least_squares(en,u,max_nfev=200); u=r.x
    return en(u,True)+(2*r.cost,)
def job(c):
    n,t,f,rc,o=c; x,z,F,G,C,H,D,Q=lip(t,f,o,rc); return n,t,f,rc,o,F,G,C,H,z.max()+t/2+78.75
if __name__=='__main__':
    from multiprocessing import Pool
    J=[('a',t,f,rc,o) for t,f in((.6,1.4),(.4,1.4),(.4,1.8)) for rc in(None,2.0) for o in(-.1,.05,.15,.25,.35,.45,.55,.65,.75,.85,.95,1.05)]
    with Pool(4) as p: R=p.map(job,J)
    k=None
    for n,t,f,rc,o,F,G,C,H,T in R:
        if (t,f,rc)!=k: k=(t,f,rc); print(f'\nlip {t} free {f}','straight' if rc is None else f'round end r {rc}')
        print(f'  over {o:.2f}: on ring {F:.3f} on shell {G:.3f} cover {C:.3f} N/mm, hoop {100*H:.0f} %, top {T:.2f}')
