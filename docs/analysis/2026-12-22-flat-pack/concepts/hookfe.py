"""How far the port cover gives at the lid's front edge when the lid pushes it up in a corner drop: 65 N per half, spread over |y| < 22 on its underside, half model. Held by the hook under the cup's rim and the front screws, tied front to back at the back screw.
Compares cover shapes only; the drop model gives the real movement. python3 hookfe.py flat2 [other copies of flat2.py, such as flat2_5c4e]"""
import sys,time,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from coverfe2 import *
def give(m,back=True,h=.4,N=65.,E=1900.):
    x0=14.; o=(x0,0.,71.9-h); n=(int((39-x0)/h)+1,int(39/h),int(12.6/h)+1); V=vox(m,o,n,h); u,X,A=asm(V,o,h,E); f=np.zeros(3*len(X)); fix=np.zeros(3*len(X),bool); fix[3*np.nonzero(X[:,1]<1e-6)[0]+1]=True
    zc=X[np.argmin(np.abs(X[:,2]-ZC)),2]; a=np.nonzero((np.abs(X[:,2]-zc)<.01)&(X[:,0]>31.)&(X[:,0]<34.)&(X[:,1]<22.))[0]; f[3*a+2]=N/len(a)
    s=np.nonzero(np.hypot(X[:,0]-FSCR[4][0],X[:,1]-FSCR[4][1])<2.4)[0]; fix[3*s]=fix[3*s+1]=fix[3*s+2]=True
    t=np.nonzero((X[:,0]<XR+.02)&(X[:,2]<ZLG-JC+.4)&(X[:,1]<JY))[0]; hk=t[X[t,2]>X[t,2].max()-.2]; fix[3*hk+2]=True
    d=np.zeros(len(f))
    if back: b=np.nonzero(np.hypot(X[:,0]-18.4,X[:,1])<2.6)[0]; fix[3*b]=fix[3*b+2]=True; d[3*b]=-.23; d[3*b+2]=.5      # the back screw moves with the lid: inward and up, as in the corner drop of 34a6dfd
    fr=~fix; B=A[fr][:,fr].tocsc(); lu=sl.splu(B,permc_spec='MMD_AT_PLUS_A',options=dict(SymmetricMode=True),diag_pivot_thresh=0.); y=X[a,1]; out=[]
    for ff,dd in((f,0*d),(f,d)):
        U=np.zeros(len(f)); U[fr]=lu.solve((ff-A@dd)[fr]); U[fix]=dd[fix]; U=U.reshape(-1,3); out.append([round(1e3*U[a[(y>=p)&(y<p+4)],2].mean()) for p in(0,6,12,18)])
        if not back: break
    return out,len(X)
def variant(k):
    import importlib; m=importlib.import_module(k); return m.guard(),'5c4e' not in k
def job(k): t=time.time(); m,b=variant(k); r=give(m,b); return k,r,'%.0f s'%(time.time()-t)
if __name__=='__main__':
    from multiprocessing import Pool
    with Pool(4) as p:
        for r in p.imap_unordered(job,sys.argv[1:] or ['flat2']): print(*r,flush=True)
