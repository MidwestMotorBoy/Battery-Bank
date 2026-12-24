"""linear voxel model of the lid, port cover and the top of the cup, pushed open by the cells (corner drop load)"""
import sys,time,numpy as np,scipy.sparse as sp,scipy.sparse.linalg as sl
from PIL import Image,ImageDraw
import flat2 as F,flat2_v20 as F0,mount as MT
from flat2 import *
H=.5; E,NU=1700.,.4
x0,y0,z0=-5.,-51.,69.; nx,ny,nz=84,204,29      # x to 37
def vox(m):
    V=np.zeros((nx,ny,nz),bool)
    for k in range(nz):
        P=m.slice(z0+(k+.5)*H).to_polygons()
        if not P: continue
        im=Image.new('1',(nx*4,ny*4)); d=ImageDraw.Draw(im); A=[.5*float(p[:,0]@np.roll(p[:,1],-1)-p[:,1]@np.roll(p[:,0],-1)) for p in P]
        for i in np.argsort([-abs(a) for a in A]): d.polygon([((x-x0)/H*4-.5,(y-y0)/H*4-.5) for x,y in P[i]],fill=int(A[i]>0))
        V[:,:,k]=(np.asarray(im,float).T.reshape(nx,4,ny,4).mean((1,3))>=.5)
    return V
def hexK():
    D=E/((1+NU)*(1-2*NU))*np.block([[np.eye(3)*(1-2*NU)+NU,np.zeros((3,3))],[np.zeros((3,3)),np.eye(3)*(1-2*NU)/2]]); K=np.zeros((24,24)); X=np.array([[i,j,k] for i in(0,1) for j in(0,1) for k in(0,1)],float)*2-1
    for g in np.array([[i,j,k] for i in(-1,1) for j in(-1,1) for k in(-1,1)])/3**.5:
        dN=np.array([[X[a,c]*np.prod([(1+X[a,b]*g[b]) for b in range(3) if b!=c])/8 for a in range(8)] for c in range(3)])*2/H; B=np.zeros((6,24))
        for a in range(8): x,y,z=dN[:,a]; B[:,3*a:3*a+3]=[[x,0,0],[0,y,0],[0,0,z],[y,x,0],[0,z,y],[z,0,x]]
        K+=B.T@D@B*(H/2)**3
    return K
K0=hexK()
class Body:
    def __init__(s,V,off):
        s.V=V; s.el=np.argwhere(V); s.id=-np.ones((nx+1,ny+1,nz+1),int); c=np.array([[i,j,k] for i in(0,1) for j in(0,1) for k in(0,1)]); q=(s.el[:,None]+c[None]); u=np.zeros(s.id.shape,bool); u[tuple(q.reshape(-1,3).T)]=1
        s.nd=np.argwhere(u); s.id[u]=np.arange(u.sum())+off; s.con=s.id[tuple(q.reshape(-1,3).T)].reshape(-1,8); s.n=len(s.nd); s.off=off; s.X=s.nd*H+(x0,y0,z0)
def solve(cup,lid,gd,name,jaw):
    t0=time.time(); B=[]; o=0
    for m in(cup,lid,gd): b=Body(vox(m),o); o+=b.n; B.append(b)
    C,L,G=B; X=np.vstack([b.X for b in B]); ns=5; N=o+ns; con=np.vstack([b.con for b in B]); d=(con[:,:,None]*3+np.arange(3)).reshape(-1,24)
    K=sp.coo_matrix((np.tile(K0.ravel(),len(d)),(np.repeat(d,24,1).ravel(),np.tile(d,(1,24)).ravel())),shape=(3*N,3*N)).tocsr()
    kp=2e5; ii=[];jj=[];kk=[]
    def tie(a,b,dofs,k): 
        for c in dofs:
            p=3*np.asarray(a)+c;q=3*np.asarray(b)+c;kv=np.broadcast_to(k,p.shape); ii.extend([p,q,p,q]);jj.extend([p,q,q,p]);kk.extend([kv,kv,-kv,-kv])
    fpr=[]
    for i,(x,y) in enumerate(FSCR):
        s=o+i; w=C.X; r=np.hypot(w[:,0]-x,w[:,1]-y); a=np.where((r<1.45)&(w[:,2]>ZL-6.5)&(w[:,2]<ZL-.6))[0]+C.off; b=G if i>=3 else L; zt=ZC+GH if i>=3 else ZL+LIDT+F.SEATH
        w=b.X; r=np.hypot(w[:,0]-x,w[:,1]-y); q=np.where((r<2.3)&(abs(w[:,2]-zt)<.3))[0]+b.off; tie(a,np.full(len(a),s),(0,1,2),kp/len(a)); tie(q,np.full(len(q),s),(0,1,2),kp/len(q)); fpr.append((len(a),len(q)))
        r=np.hypot(L.X[:,0]-x,L.X[:,1]-y); 
    def pairs(P,Q,zp,zq):      # node of P at height zp above/below node of Q at zq, same x,y
        a=P.id[:,:,round((zp-z0)/H)];b=Q.id[:,:,round((zq-z0)/H)]; m=(a>=0)&(b>=0); return a[m],b[m]
    # upper body, lower body
    cp=[pairs(L,C,79.,79.),pairs(G,L,80.5,80.5)]+([pairs(C,G,74.5,74.5)] if jaw else [])
    act=[np.ones(len(a),bool) for a,b in cp]
    f=np.zeros(3*N); w=L.X; hold=vox(MT.mholder(True).translate((0,0,.3))); ht=hold[:,:,round((78.5-z0)/H)-0-0]
    qi=((w[:,0]-x0)/H).clip(0,nx-1).astype(int); qj=((w[:,1]-y0)/H).clip(0,ny-1).astype(int)
    zmin=w[:,2]<=79.01; 
    # push of the top holder on the lid at 1.94 ms of the 529af6c corner drop (1,030 N), by cell and by x
    LT={-34.125:(104,21,17,89,44),-11.375:(181,34,0,5,4),11.375:(97,76,0,1,0),34.125:(0,83,89,159,26)}; m1=np.where(zmin&ht[qi,qj])[0]; put=0
    for yc,row in LT.items():
        for (xa,xb),F_n in zip(((-9,3),(3,7),(7,17),(17,25),(25,40)),row):
            q=m1[(abs(w[m1,1]-yc)<=11.375)&(w[m1,0]>=xa)&(w[m1,0]<xb)]
            if len(q) and F_n: f[3*(q+L.off)+2]+=F_n/len(q); put+=F_n
    print('load placed',put,flush=True)
    m2=np.where((w[:,2]>=81.)&(w[:,1]>43))[0]+L.off      # the floor presses this edge down in the +y corner drop
    ii.append(3*m2+2); jj.append(3*m2+2); kk.append(np.full(len(m2),500.))
    fix=np.where(C.X[:,2]<=z0+.01)[0]; free=np.ones(3*N,bool); free[(3*fix[:,None]+np.arange(3)).ravel()]=0; fr=np.where(free)[0]
    import pyamg; print('setup',N,len(con),round(time.time()-t0),flush=True)
    R=np.vstack([X,[[*p,ZL] for p in FSCR]]); nb=np.zeros((3*N,6)); 
    for c in range(3): nb[c::3,c]=1
    nb[0::3,3]=-R[:,1];nb[1::3,3]=R[:,0];nb[1::3,4]=-R[:,2];nb[2::3,4]=R[:,1];nb[2::3,5]=-R[:,0];nb[0::3,5]=R[:,2]
    u=None; base=(list(ii),list(jj),list(kk))
    for it in range(3):
        ii,jj,kk=map(list,base)
        for (a,b),A in zip(cp,act):
            for p,q in((a[A],b[A]),): 
                P=3*p+2;Q=3*q+2;kv=np.full(len(P),2000.); ii+=[P,Q,P,Q];jj+=[P,Q,Q,P];kk+=[kv,kv,-kv,-kv]
        A_=(K+sp.coo_matrix((np.concatenate(kk),(np.concatenate(ii),np.concatenate(jj))),shape=K.shape).tocsr())[fr][:,fr]
        ml=pyamg.smoothed_aggregation_solver(sp.bsr_matrix(A_),B=nb[fr],max_coarse=500) if it==0 else ml
        dg=[0]; us,info=sl.cg(A_,f[fr],x0=None if u is None else u[fr],rtol=3e-4,maxiter=200,M=ml.aspreconditioner(),callback=lambda x:dg.__setitem__(0,dg[0]+1)); u=np.zeros(3*N);u[fr]=us; ch=0; print(' it',it,dg[0],round(time.time()-t0),flush=True)
        for i,(a,b) in enumerate(cp):
            n=u[3*a+2]-u[3*b+2]<0; ch+=(n!=act[i]).sum(); act[i]=n      # upper body pressing down on the lower one
        if ch<150: break
    np.savez(f'/tmp/ear/lid{sys.argv[2]}.npz',u=u,X=X,n=[C.n,L.n,G.n],con=con,ne=[len(b.con) for b in B])
    # opening along the lip line: lid underside minus rim top
    def at(b,z,x,y): i,j,k=round((x-x0)/H),round((y-y0)/H),round((z-z0)/H); n=b.id[i,j,k]; return u[3*n+2] if n>=0 else np.nan
    seal=cav.offset(3.8,R_).to_polygons()[0]; op=np.array([at(L,79.,*p)-at(C,77.5,*p) for p in seal]); ok=~np.isnan(op); fr_=ok&(seal[:,0]>29)&(abs(seal[:,1])<30)
    F_=[abs(sum(f*0)) for _ in ()]
    vm={}
    for nme,b in zip(('cup','lid','cover'),B):
        ue=u[(b.con[:,:,None]*3+np.arange(3)).reshape(-1,24)]; D=E/((1+NU)*(1-2*NU)); dN=np.array([[(-1,1)[i],(-1,1)[j],(-1,1)[k]] for i in(0,1) for j in(0,1) for k in(0,1)]).T/4/H; g=np.einsum('ea c,ba->ecb'.replace(' ',''),ue.reshape(-1,8,3),dN); e=(g+g.transpose(0,2,1))/2; tr=np.trace(e,axis1=1,axis2=2); s=E/(1+NU)*e; s[:,range(3),range(3)]+=E*NU/((1+NU)*(1-2*NU))*tr[:,None]; p=np.trace(s,axis1=1,axis2=2)/3; s[:,range(3),range(3)]-=p[:,None]; v=np.sqrt(1.5*(s**2).sum((1,2))); vm[nme]=(round(float(np.percentile(v,99)),1),round(float(np.percentile(v,99.9)),1))
    sf=[]
    for i,(x,y) in enumerate(FSCR):
        b=G if i>=3 else L; zt=ZC+GH if i>=3 else ZL+LIDT+F.SEATH; w=b.X; r=np.hypot(w[:,0]-x,w[:,1]-y); q=np.where((r<2.3)&(abs(w[:,2]-zt)<.3))[0]+b.off; sf.append(round(float((kp/len(q)*(u[3*q+2]-u[3*(o+i)+2])).sum())))
    print(f'{name}: elements {len(con)} iters {dg[0]} contact {it} | open max {np.nanmax(op):.2f} front max {np.nanmax(op[fr_]):.2f} rear max {np.nanmax(op[ok&(seal[:,0]<5)]):.2f} | screw N rear(0,-,+) front(-,+) {sf} | jaw N {round(float(-2000*np.minimum(0,u[3*cp[2][0]+2]-u[3*cp[2][1]+2]).sum())) if jaw else 0} | stress p99/p99.9 {vm} | {time.time()-t0:.0f}s',flush=True); 
    for nm,(xx,yy) in zip(('y0','y-','y+'),FSCR[:3]):
        for tag,h in(('at',3.),('between',99)):
            m=ok&(seal[:,0]<8)&(abs(seal[:,1]-yy)<h)&(abs(seal[:,1])<30)
            if tag=='at': print('  seal opening near rear screw',nm,round(float(np.nanmax(op[m])),2),end='')
    m=ok&(seal[:,0]<8)&(abs(seal[:,1])<30); i=np.nanargmax(np.where(m,op,-9)); print('  back max',round(float(op[i]),2),'at',np.round(seal[i],1),'share >.65 of back',round(float((op[m]>.65).mean()),2),'all',round(float((op[ok]>.65).mean()),2),'lid g',round(F.lid2().volume()*1.01e-3,2),flush=True); return u,B,op,seal
if __name__=='__main__':
    print(sys.argv,F.lid2().volume()*1.01e-3,flush=True)
    if sys.argv[1]=='0': solve(F0.cup2(),F0.lid2(),F0.guard(),'now',False)
    else: solve(MT.mcup(),F.lid2(),F.guard(),'cover hooks the rim',True)
