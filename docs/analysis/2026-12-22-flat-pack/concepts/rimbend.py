"""Rim lip as a bending strip (TPU 75A, E 6 to 9 MPa): height H, lean run, squeezed by a flat lid at h above its root, no friction. Force per mm of rim, tip run, peak strain"""
import numpy as np
from scipy.optimize import least_squares
def lip(H,run,h,tH=.85,E=7.,N=24):
    L=np.hypot(H,run); a0=np.arctan2(H,run); t=tH*np.sin(a0); s=L/N; kb=E*t**3/12/s; kp=400.
    # unknown: segment angles; the unloaded strip is straight
    def pos(th): return np.cumsum(s*np.cos(th)),np.cumsum(s*np.sin(th))
    f=lambda th:np.r_[np.sqrt(kb)*np.diff(np.r_[a0,th]),np.sqrt(kp*s)*np.maximum(pos(th)[1]-h,0)]
    th=np.full(N,a0-.05); 
    for q in np.linspace(H,h,8): 
        h_=h; h=q; th=least_squares(f,th).x; h=h_
    r=f(th); x,z=pos(th); F=(np.sqrt(kp/s)*r[N:]*s).sum() if 0 else kp*s*np.maximum(z-h,0).sum(); return F,x.max()+tH,np.abs(np.diff(np.r_[a0,th])).max()/s*t/2
if __name__=='__main__':
    for H,run in((1.85,1.25),(2.1,1.25),(2.1,1.4),(2.3,1.4),(2.3,1.5)):
        print(H,run,'follow at gap 1.2: %.2f'%(H-1.2),'|',' | '.join('gap %.2f: %.3f N/mm, out %.2f, strain %.0f %%'%(h,*(lambda a:(a[0],a[1],a[2]*100))(lip(H,run,h))) for h in(H-.1,1.5,1.2,1.0)))
