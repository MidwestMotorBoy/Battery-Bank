"""Back-face or narrow-side 1 m drop, rigid pack on its two end bumpers: how far each end sinks, and how hard the pack tips.
Bumper laws from bump1d.py; the bumper profile across the pack comes from the drawing. First-order sizing, checked against the 3D runs."""
import numpy as np
from bump1d import sig
M,G=.42,9.81; H=.0745; I=M*(.078**2+.046**2)/12; ZG=39.; 
def prof(outer,inner,d='back',n=161):
    """gap to the floor and bumper thickness per 1 slice across; outer / inner are cross-sections"""
    from flat2 import R_
    i=0 if d=='back' else 1; j=1-i; P=lambda c:[np.asarray(p) for p in c.to_polygons()]
    lo=min(p[:,i].min() for p in P(outer)); hw=48. if d=='back' else 26.; c=0. if d=='back' else 12.; ys=np.linspace(c-hw,c+hw,n)
    def edge(c_,y):
        xs=[a[i]+(y-a[j])*(b[i]-a[i])/(b[j]-a[j]) for p in P(c_) for a,b in zip(p,np.roll(p,-1,0)) if (a[j]-y)*(b[j]-y)<=0 and a[j]!=b[j]]; return min(xs) if xs else np.nan
    xo=np.array([edge(outer,y) for y in ys]); xi=np.array([edge(inner,y) for y in ys]); ok=~np.isnan(xo)&~np.isnan(xi)&(xi-xo>.05); return lo,(xo-lo)[ok],(xi-xo)[ok],ys[1]-ys[0]
def sim(ends,h=1.,dt=1e-6):
    """ends: list of (z, extra gap, [(length z, rho, gap array, thickness array, dy), ...])"""
    v=np.sqrt(2*G*h)*1000; x=0.;w=0.;th=0.; pk=0;mx=[0]*len(ends);tr=[];wm=0
    for k in range(int(.006/dt)):
        F=0;T=0;f_=[]
        for q,(z,g0,ls) in enumerate(ends):
            d=x+th*(z-ZG)-g0; vd=v+w*(z-ZG); f=0.
            if d>0:
                mx[q]=max(mx[q],d)
                for L,rho,ga,t,dy in ls:
                    e=np.clip((d-ga)/t,0,.97); f+=sum(sig(a,rho) for a in e if a>0)*dy*L
                if vd<0: f*=.6
            F+=f;T+=f*(z-ZG);f_.append(f)
        v-=F/M*1000*dt; w-=T/1000/I*dt; x+=v*dt; th+=w*dt; pk=max(pk,F); wm=max(wm,abs(w))
        if k%50==0: tr.append((k*dt*1000,*f_))
        if v<0 and F==0 and k*dt>.001: break
    return dict(sink=[round(m,2) for m in mx],peak_kN=round(pk/1000,2),peak_g=round(pk/M/G),spin_rad_s=round(wm,1),slap_m_s=round(wm*.0375,2))
