"""1 m drops that land on a screw ear: how much soft bumper covers it, how far it crushes, peak force. Column model over the contact patch, not FE.
For a drop direction d the pack is seen along d; every 0.5 mm column holds the soft thickness that lies in front of the rigid parts."""
import numpy as np, sys
import flat2 as F2
from flat2 import *
from bump1d import sig
M_,H=.420,1.0; TB=float(os.environ.get('TB','1')) if (os:=__import__('os')) else 1; W0=M_*9.81*H*1000    # N mm
def parts():
    if 'EDGE' in os.environ: F2.EDGE=float(os.environ['EDGE'])
    rigid=U(cup2(),lid2(),guard()); st_,bt=bump2(True); sb,bb=bump2(False)
    return rigid,[(bt,1.),(bb,1.),(F2.back(True),F2.FBT),(F2.back(False),F2.FBB),(U(st_,sb,strips_side(),gpad()),.30),(U(face(True),face(False)),HC)]
def rays(m,X,Y):    # first and last hit of columns along -z, from a depth map of the mesh
    v,t=np.asarray(m.to_mesh().vert_properties)[:,:3],np.asarray(m.to_mesh().tri_verts); Z=np.full(X.shape,np.inf); h=X[1,0]-X[0,0]; x0,y0=X[0,0],Y[0,0]
    for a,b,c in v[t]:
        i0,i1=int(np.ceil((min(a[0],b[0],c[0])-x0)/h)),int(np.floor((max(a[0],b[0],c[0])-x0)/h)); j0,j1=int(np.ceil((min(a[1],b[1],c[1])-y0)/h)),int(np.floor((max(a[1],b[1],c[1])-y0)/h))
        i0,j0,i1,j1=max(i0,0),max(j0,0),min(i1,X.shape[0]-1),min(j1,X.shape[1]-1)
        if i1<i0 or j1<j0: continue
        D=(b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1])
        if abs(D)<1e-12: continue
        x,y=X[i0:i1+1,j0:j1+1],Y[i0:i1+1,j0:j1+1]; u=((x-a[0])*(c[1]-a[1])-(c[0]-a[0])*(y-a[1]))/D; w=((b[0]-a[0])*(y-a[1])-(x-a[0])*(b[1]-a[1]))/D
        q=(u>=-1e-9)&(w>=-1e-9)&(u+w<=1+1e-9); z=a[2]+u*(b[2]-a[2])+w*(c[2]-a[2]); s=Z[i0:i1+1,j0:j1+1]; s[q]=np.minimum(s[q],z[q])
    return Z
def aim(d):     # rotation (z-y-z in degrees for manifold) that takes direction d to -z
    d=np.asarray(d,float)/np.linalg.norm(d); az=np.degrees(np.arctan2(d[1],d[0])); el=np.degrees(np.arccos(np.clip(-d[2],-1,1))); return lambda m:m.rotate((0,0,-az)).rotate((0,el,0))
def drop(d,P,ears_,h=.5):
    f=aim(d); R=f(P[0]); S_=[(f(m),r) for m,r in P[1]]; E_=f(ears_)
    zmin=min(m.bounding_box()[2] for m,_ in S_); top=zmin+14
    cut=lambda m:m.trim_by_plane((0,0,-1.),-top)
    R,E_=cut(R),cut(E_); S_=[(cut(m),r) for m,r in S_]; B=np.array([m.bounding_box() for m,_ in S_ if m.volume()>0]); lo,hi=B[:,:2].min(0),B[:,3:5].max(0)
    X,Y=np.meshgrid(np.arange(lo[0]+.13,hi[0],h),np.arange(lo[1]+.17,hi[1],h),indexing='ij'); zr=rays(R,X,Y); ze=rays(E_,X,Y) if E_.volume()>0 else zr+9; zr=np.where(np.isfinite(zr),zr,top)
    T=[]
    for m,r in S_:
        if m.volume()<=0: continue
        z=rays(m,X,Y); T.append((np.where(np.isfinite(z),np.maximum(zr-z,0),0),np.where(np.isfinite(z),z,top),r))
    first=zr.min(); ear=np.nanmin(ze)<=first+.02
    # crush: plane rises by s; a column of soft thickness t is squashed by s-(z-zmin); layered softs share it by picking the outermost
    zs=np.min([z for _,z,_ in T],0); th=np.maximum(zr-zs,0); rho=np.select([T[k][1]<=zs+1e-6 for k in range(len(T))],[r for *_,r in T],1.)
    ss=np.arange(.1,12,.1); F=[]
    for s in ss:
        q=np.maximum(zmin+s-zs,0); a=(q>0)&(th>.05); f_=0
        for r in np.unique(rho):
            k=a&(rho==r); e=np.clip(q[k]/np.maximum(th[k],.05),0,.93)
            if len(e): g=np.linspace(0,.93,60); f_+=np.interp(e,g,[sig(x,r) for x in g]).sum()*h*h
        F.append(f_)
    F=np.array(F); W=np.cumsum(F)*.1; stop=first-zmin; k=np.searchsorted(ss,stop); left=max(0,W0-(W[min(k,len(W)-1)]))
    kk=np.searchsorted(W,W0); return dict(behind=round(float(np.nanmin(ze)-first),2),cover=round(float(stop),2),ear=bool(ear),soak=round(float(W[min(k,len(W)-1)]/W0),2),F_soft=round(float(F[min(kk,len(F)-1)])),crush=round(float(ss[min(kk,len(ss)-1)]),1),left=left)
if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor
    import flat2, os; P=parts(); E0=ears(ZL)-pz(cav.offset(WB,R_),0,99); E0=U(E0,pz(ears2()-mouth,ZL,ZL+LIDT)); D={}
    for nm,(x,y) in(('back corner',FSCR[2]),('port-side ear',FSCR[4]),('middle back',FSCR[0])):
        c=np.array([PR+(6 if x>10 else 0),0 if y==0 else (22 if x<10 else 18)]); u=np.array([x,y])-c; u/=np.hypot(*u)
        for el in(0,20,35,50,65): D[f'{nm}, tilted {el} deg toward the port end']=(u[0]*np.cos(np.radians(el)),u[1]*np.cos(np.radians(el)),np.sin(np.radians(el)))
    global_=(P,E0)
    for k,d in D.items(): r=drop(d,P,E0); print(f"{k:48s} soft cover {r['cover']:5.2f} mm, ear sits {r['behind']:5.2f} mm behind the first hard part, soft soaks up {100*r['soak']:4.0f} % before the hard part lands, force if soft only {r['F_soft']:6d} N at {r['crush']} mm",flush=True)
