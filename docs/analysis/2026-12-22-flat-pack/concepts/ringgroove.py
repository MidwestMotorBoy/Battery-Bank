"""2-D squeeze of a greased round cord between the port's side (x=0), the port cover (z=0, comes down) and the lid's 45 deg slope with its lower edge at gap t. Neo-Hookean, Q4 with one pressure per element, dynamic relaxation. Optional groove in the port's side (top, bottom, depth).
Logan's idea of 12-27: take the port's own silicone ring off and put a thicker O-ring on the port. His photo shows a groove under that ring (about 1.1 mm wide, 0.35 mm deep, measured from the photos; the maker's drawing doesn't show it).
ce = gap between the port's side and the cover's edge, lift = how far cover and lid have opened, d = how much looser the funnel is there.
First result, with the cover right up to the port (N/mm on the port, 50A silicone): a 1.78 mm ring in that groove presses less than the present seal, a 2.0 mm ring (7 x 2) about the same and a bit more when the port sits 0.35 mm off, at about twice the cover force."""
import numpy as np
from multiprocessing import Pool
def run(c,w,t,d=0.,gr=None,ce=0.,lift=0.,E=2.5,N=14,steps=6000):
    mu=E/3; Kb=25*mu; r=c/2; g=np.linspace(-1,1,N+1); u,v=np.meshgrid(g,g,indexing='ij')
    X=np.stack([u*np.sqrt(1-v*v/2),v*np.sqrt(1-u*u/2)],-1).reshape(-1,2)*r; idx=np.arange((N+1)**2).reshape(N+1,N+1)
    q=np.stack([idx[:-1,:-1],idx[1:,:-1],idx[1:,1:],idx[:-1,1:]],-1).reshape(-1,4); a=1/3**.5; B=[];W=[]
    for s,h in((-a,-a),(a,-a),(a,a),(-a,a)):
        dN=np.array([[-(1-h),(1-h),(1+h),-(1+h)],[-(1-s),-(1+s),(1+s),(1-s)]])/4; J=np.einsum('ai,eib->eab',dN,X[q]); W.append(np.linalg.det(J)); B.append(np.einsum('eab,bi->eai',np.linalg.inv(J),dN))
    B=np.stack(B,1); W=np.abs(np.stack(W,1)); A=W.sum(1)
    zc=r*(1+2**.5)-w; x=X+[r+.002,zc+.004]; top0=max(zc+r+.01,0.); vel=np.zeros_like(x); h=r/N; m=1.; k=60*mu; dt=.3*np.sqrt(m/(4*(Kb+2*mu)+k)); 
    for it in range(steps):
        top=lift+(top0-lift)*max(0,1-it/(steps*.6)); F=np.einsum('eia,egbi->egab',x[q],B); J=F[...,0,0]*F[...,1,1]-F[...,0,1]*F[...,1,0]; Jm=(J*W).sum(1)/A
        co=np.stack([np.stack([F[...,1,1],-F[...,1,0]],-1),np.stack([-F[...,0,1],F[...,0,0]],-1)],-2); I=(F**2).sum((-1,-2)); Jt=np.maximum(J,.2)
        P=mu/Jt[...,None,None]*(F-.5*(I[...,None,None]+1)*co/Jt[...,None,None])+(Kb*(Jm-1))[:,None,None,None]*co      # plane strain, deviatoric + mean pressure
        fe=np.einsum('egab,egbi,eg->eia',P,B,W); f=np.zeros_like(x); np.add.at(f,q,-fe)
        nose=np.maximum(-x[:,0],0)*k; fz=0.
        if gr:
            z0,z1,dp=gr; z=x[:,1]; ins=(z>z0)&(z<z1); pen=np.maximum(-x[:,0],0); dz=np.where(z>=z1,z-z1,z0-z); side=(~ins)&(pen>0)&(dz<pen)
            nose=np.where(ins,np.maximum(-x[:,0]-dp,0),np.where(side,0,pen))*k; fz=np.where(side,np.where(z>=z1,-dz,dz),0)*k
        pc=np.maximum(x[:,1]-top,0); px=np.maximum(x[:,0]-ce-d,0); sd=(ce>0)&(pc>px); cov=np.where(sd,0,pc)*k; fcx=np.where(sd&(px>0),-px,0)*k; d1=(x[:,0]-w-x[:,1])/2**.5; zt=-(w-t); d2=((x[:,0]-t)+(x[:,1]-zt))/2**.5; up=(d1>0)&(d2>0)&(d1<=d2); lo=(d1>0)&(d2>0)&(d1>d2)
        f[:,0]+=fcx+nose-(d1*up+d2*lo)*k/2**.5; f[:,1]+=fz-cov+(d1*up-d2*lo)*k/2**.5
        vel=(vel+f/m*dt)*.995; x=x+vel*dt
    sl=((d1*up).sum()*k); nn=nose>1e-3
    zn=np.sort(x[nn,1]); zz=x[nn,1]; o=np.argsort(zz); tr=np.gradient(zz[o]) if nn.sum()>2 else np.array([1]); pk=(nose[nn][o]/np.maximum(tr,1e-3)).max() if nn.any() else 0
    us=x[up,0]; o=np.argsort(us); ps=((d1*k)[up][o]/np.maximum(np.gradient(us[o])*2**.5,1e-3)).max() if up.sum()>2 else 0
    return dict(nose=nose.sum(),cover=cov.sum(),slope=sl,edge=(d2*lo).sum()*k,width_nose=np.ptp(zn) if nn.any() else 0,peak_nose=pk,width_slope=np.ptp(x[up,0])*2**.5 if up.any() else 0,peak_slope=ps,low=x[:,1].min(),res=np.abs(f).max())


GR=(-1.25,-.15,.35)      # groove under the port's own ring: 1.1 mm wide, 0.35 mm deep
K={'new':(2.205,1.055,GR,.65),'now':(1.85,.7,None,.295)}      # 7 x 2 on the bare nose | 8 x 1.5 on the port's own ring: funnel gap at the cover and at the throat, groove, gap between nose and the cover's edge
def f(a): k,c,d,h=a; w,t,g,ce=K[k]; R=run(c,w+d,t+d,d,g,ce,h); return k,c,d,h,R['nose'],R['cover']
if __name__=='__main__':
    import pickle,sys,os; D=(-.4,-.15,.1,.3,.45,.6,.75,.95); H=(0.,.15,.3); C=dict(new=(1.87,1.95,2.03),now=(1.38,1.46,1.54))
    J=[(k,c,d,h) for k in K for c in C[k] for d in D for h in H]+[(k,C[k][1],d,h) for k in K for d in D for h in(.5,.8)]
    with Pool(4) as p: r=p.map(f,J,1)
    pickle.dump(r,open(os.path.dirname(os.path.abspath(__file__))+'/ring_grid.pkl','wb')); print(len(r))
