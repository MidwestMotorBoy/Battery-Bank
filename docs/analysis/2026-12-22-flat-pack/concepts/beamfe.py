"""How far the bar behind the ports bows when the cells push the top holder toward the board. Voxel elasticity (PA12, 1,700 MPa), half model (y >= 0): two cells push on their bores with F each, the shoulders' posts stand on the cup's front wall.
Compares holders only: static, linear, no board and no lid. python3 beamfe.py [voxel mm]"""
import sys, time, numpy as np, scipy.sparse.linalg as sl
from coverfe2 import vox, asm
import mount as MT
from flat2 import *
def bow(m,h=.6,F=200.,E=1700.):
    m=m^box(0,40,-1,60,58,ZT); o=(0.,0.,ZT-34*h); n=(int(31/h),int(46/h),34); V=vox(m,o,n,h)
    from scipy.ndimage import label
    L,k=label(V); V=L==np.argmax(np.bincount(L.ravel())[1:])+1
    u,X,A=asm(V,o,h,E); f=np.zeros(3*len(X)); fix=np.zeros(3*len(X),bool); fix[3*np.nonzero(X[:,1]<1e-6)[0]+1]=True
    for x,y in FC[2:]:
        r=np.hypot(X[:,0]-x,X[:,1]-y); a=np.nonzero((np.abs(r-CR-CLR)<.8*h)&(X[:,0]>x+3)&(X[:,2]<Zc1-.3)&(X[:,2]>70.))[0]; w=(X[a,0]-x); f[3*a]+=F*w/w.sum()
    s=np.nonzero((X[:,1]>22.)&(X[:,1]<30.)&(X[:,0]>X[(X[:,1]>22.)&(X[:,1]<30.),0].max()-.7*h))[0]; fix[3*s]=True; fix[3*s[::7]+2]=True
    fr=~fix; B=A[fr][:,fr].tocsr(); D=1/B.diagonal(); x,info=sl.cg(B,f[fr],rtol=1e-6,maxiter=6000,M=sl.LinearOperator(B.shape,lambda v:D*v)); U=np.zeros(len(f)); U[fr]=x; U=U.reshape(-1,3)
    g=lambda y0,y1:U[(X[:,0]>23.4)&(X[:,1]>=y0)&(X[:,1]<y1)&(X[:,2]>70.7),0].mean()
    return dict(mid=round(g(0,3),4),ports=round(g(0,12),4),clip=round(g(17,20),4),n=len(X),info=info,mm3=round(m.volume()*2 if False else V.sum()*2*h**3))
if __name__=='__main__':
    v=sys.argv[2]; t=time.time(); print(v,bow(eval(v),float(sys.argv[1])),round(time.time()-t),'s',flush=True)
