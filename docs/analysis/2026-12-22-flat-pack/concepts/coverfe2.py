"""How far the port cover lifts and the lid sinks at the port rings when the rings push them apart. Voxel elasticity, PETG 1,900 MPa, half model (y >= 0), one body at a time against a rigid partner.
Both are clamped at the two front screws and, if there is one, at the back screw. The cover also hooks under the cup's rim and rests on the lid in front of the ports (compression only). From coverfe2 import cover, sink"""
import sys, time, numpy as np, scipy.sparse as sp, scipy.sparse.linalg as sl, matplotlib.path as mp
from coverfe import ke
from flat2 import *
def vox(m,o,n,h):
    V=np.zeros(n,bool); X,Y=np.meshgrid(o[0]+h*(np.arange(n[0])+.5),o[1]+h*(np.arange(n[1])+.5),indexing='ij'); P=np.c_[X.ravel(),Y.ravel()]
    for k in range(n[2]):
        q=np.zeros(len(P),int)
        for c in m.slice(float(o[2]+h*(k+.5))).to_polygons():
            c=np.asarray(c); s=np.sum(c[:,0]*np.roll(c[:,1],-1)-c[:,1]*np.roll(c[:,0],-1)); lo,hi=c.min(0),c.max(0); w=(P>lo).all(1)&(P<hi).all(1); q[w]+=(1 if s>0 else -1)*mp.Path(c).contains_points(P[w])
        V[:,:,k]=(q>0).reshape(n[0],n[1])
    return V
def asm(V,o,h,E):
    N=np.array(V.shape)+1; nid=lambda i,j,k:(i*N[1]+j)*N[2]+k; e=np.argwhere(V); c=np.stack([nid(e[:,0]+x,e[:,1]+y,e[:,2]+z) for z in(0,1) for y in(0,1) for x in(0,1)],1); u,inv=np.unique(c,return_inverse=True); c=inv.reshape(c.shape); I=np.stack(np.unravel_index(u,N),1)
    d=(3*c[:,:,None]+np.arange(3)).reshape(len(c),24); K=ke(h,E); return u,np.array(o)+h*I,sp.coo_matrix((np.tile(K.ravel(),len(c)),(np.repeat(d,24,1).ravel(),np.tile(d,(1,24)).ravel())),shape=(3*len(u),)*2).tocsr()

def solve(m,o,n,h,E,load,fixer,contact=None):
    V=vox(m,o,n,h); u,X,A=asm(V,o,h,E); f=np.zeros(3*len(X)); a=load(X,f); fix=np.zeros(3*len(X),bool); fix[3*np.nonzero(X[:,1]<1e-6)[0]+1]=True; fixer(X,fix); c=contact(X) if contact else np.zeros(0,int); on=np.ones(len(c),bool)
    for it in range(4 if len(c) else 1):
        g=fix.copy(); g[3*c[on]+2]=True; fr=~g; U=np.zeros(len(f)); U[fr]=sl.spsolve(A[fr][:,fr].tocsc(),f[fr],permc_spec='MMD_AT_PLUS_A'); r=(A@U-f)[3*c+2]; new=np.where(on,r>-1e-6,U[3*c+2]<-1e-5)      # contact pushes the cover up only
        if len(c)==0 or (new==on).mean()>.99: break
        on=new
    return X,U.reshape(-1,3),a,V
R_D=lambda X:np.hypot(np.maximum(np.abs(X[:,0]-PX)-1.93,0),np.maximum(np.abs(X[:,1]-6.5)-4.82,0))
def clampat(X,fix,back,r=2.6):
    q=np.nonzero(np.hypot(X[:,0]-FSCR[4][0],X[:,1]-FSCR[4][1])<3.2)[0]; fix[3*q]=fix[3*q+1]=fix[3*q+2]=True
    for x,y in back: q=np.nonzero(np.hypot(X[:,0]-x,X[:,1]-y)<r)[0]; fix[3*q+2]=True
def sectors(X,U,a,sg):
    t=np.arctan2((X[a,1]-6.5)/2.5,X[a,0]-PX); return np.array([sg*U[a[np.abs((t-k*np.pi/6+np.pi)%(2*np.pi)-np.pi)<.3],2].mean() for k in range(12)])
def cover(m,F=30.,back=(),h=.5,E=1900.,x0=12.,top=5.):
    o=(x0,0.,ZC-22*h); n=(int((37-x0)/h),int(41/h),int(22+top/h))
    def load(X,f): a=np.nonzero((np.abs(X[:,2]-ZC)<.05)&(np.abs(R_D(X)-.8)<.4)&(X[:,1]>.2))[0]; f[3*a+2]=F/len(a); return a
    def fx(X,fix):
        clampat(X,fix,back); q=np.nonzero((X[:,0]<XR+.02)&(X[:,0]>XR-JD)&(X[:,2]<ZLG-JC+.3)&(X[:,2]>ZLG-JC-1.3)&(X[:,1]<=JY+.1))[0]; fix[3*q[X[q,2]>X[q,2].max()-.3]+2]=True
    X,U,a,V=solve(m,o,n,h,E,load,fx,lambda X:np.nonzero((np.abs(X[:,2]-ZC)<.05)&(X[:,0]>30.5)&(X[:,0]<34)&(X[:,1]<30))[0]); return sectors(X,U,a,1),V.sum()*2*h**3
def sink(m,F=30.,back=(),h=.5,E=1900.,x0=9.,front=True):
    m=m^box(x0,60,-60,60,0,99); o=(x0,0.,ZC-4*h); n=(int((37-x0)/h),int(41/h),int(4+4.5/h))
    def load(X,f): a=np.nonzero((np.abs(X[:,2]-ZC+1.)<h*.55)&(np.abs(R_D(X)-1.6)<.6)&(X[:,1]>.2))[0]; f[3*a+2]=-F/len(a); return a
    def fx(X,fix): clampat(X,fix,back); q=np.nonzero(X[:,0]<x0+1e-6)[0]; fix[3*q]=fix[3*q+2]=True; q=np.nonzero((X[:,0]>XR+.05)&np.any([(X[:,1]<b)&(X[:,1]>a) for a,b in TYS],0))[0]; fix[3*q+2]|=front
    X,U,a,V=solve(m,o,n,h,E,load,fx); return sectors(X,U,a,-1),V.sum()*2*h**3
