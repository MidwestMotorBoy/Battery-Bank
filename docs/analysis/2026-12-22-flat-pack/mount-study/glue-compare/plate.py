# quick thin-plate check: board under its own inertia (330 N spread evenly), one-sided contacts. Linear statics, only for comparing supports.
import numpy as np, scipy.sparse as sp, scipy.sparse.linalg as sl
E,nu,t,h=22000.*11781/7681,.15,1.6,1.2
D=E*t**3/12/(1-nu**2)*np.array([[1,nu,0],[nu,1,0],[0,0,(1-nu)/2]])
Y=np.linspace(-21.6,21.6,37); Z=np.linspace(4.3,78.65,63); hy,hz=Y[1]-Y[0],Z[1]-Z[0]; ny,nz=len(Y),len(Z)
P=lambda x,y:np.array([1,x,y,x*x,x*y,y*y,x**3,x*x*y,x*y*y,y**3,x**3*y,x*y**3]); Px=lambda x,y:np.array([0,1,0,2*x,y,0,3*x*x,2*x*y,y*y,0,3*x*x*y,y**3]); Py=lambda x,y:np.array([0,0,1,0,x,2*y,0,x*x,2*x*y,3*y*y,x**3,3*x*y*y])
B=lambda x,y:np.array([[0,0,0,2,0,0,6*x,2*y,0,0,6*x*y,0],[0,0,0,0,0,2,0,0,2*x,6*y,0,6*x*y],[0,0,0,0,2,0,0,4*x,4*y,0,6*x*x,6*y*y]])
c=[(0,0),(hy,0),(hy,hz),(0,hz)]; C=np.linalg.inv(np.array([f(*q) for q in c for f in(P,Px,Py)]))
g=[(1-.6**.5)/2,.5,(1+.6**.5)/2]; w=[5/18,8/18,5/18]
Ke=sum(wi*wj*hy*hz*C.T@B(a*hy,b*hz).T@D@B(a*hy,b*hz)@C for a,wi in zip(g,w) for b,wj in zip(g,w)); fe=sum(wi*wj*hy*hz*P(a*hy,b*hz)@C for a,wi in zip(g,w) for b,wj in zip(g,w))
nid=lambda i,j:i*ny+j; ex=lambda y,z:not(abs(y)>16.6 and z<9.1)
els=[(i,j) for i in range(nz-1) for j in range(ny-1) if ex(Y[j]+hy/2,Z[i]+hz/2)]
I,J,V=[],[],[]; F=np.zeros(3*ny*nz); N=np.zeros(ny*nz)
for i,j in els:
    n=[nid(i,j),nid(i,j+1),nid(i+1,j+1),nid(i+1,j)]; d=np.array([3*k+m for k in n for m in range(3)]); I+=list(np.repeat(d,12));J+=list(np.tile(d,12));V+=list(Ke.ravel()); F[d]+=fe; N[n]+=1
K=sp.csr_matrix((V,(I,J)),shape=(len(F),)*2); F/=F[::3].sum(); act=np.repeat(N>0,3)
yy,zz=np.meshgrid(Y,Z); yy,zz=yy.ravel(),zz.ravel()
R=lambda y0,y1,z0,z1,s=0:(((yy*s if s else abs(yy))>=y0-.01)&((yy*s if s else abs(yy))<=y1+.01)&(zz>=z0-.01)&(zz<=z1+.01)&(N>0))
pads=R(6.5,11.3,7.6,24)|R(6.5,11.3,57,71.5); gel=R(8,16,27,53)
def solve(front,back,load,two=None,kf=2000.,gapf=0.,extra=None):     # front contacts push -x when w>gapf; back contacts push +x when w<0
    q=F*load; on=front&True if load>0 else back.copy(); off=np.zeros_like(on); kg=8.*0+1.5   # gel ~1.5 N/mm per node, compression only
    af,ab=front.copy(),back.copy()
    for it in range(60):
        d=np.zeros(len(F)); f=q.copy(); d[::3]+=kf*af+kf*ab+(kg*gel if load<0 else 0)
        f[::3]+=kf*af*gapf
        if two is not None: d[::3]+=kf*two
        if extra is not None: d[::3]+=extra
        A=(K+sp.diags(d)).tocsr()[act][:,act]; u=np.zeros(len(F)); u[act]=sl.spsolve(A.tocsc(),f[act]); W=u[::3]
        nf=front&(W>gapf); nb=back&(W<0)
        if (nf==af).all() and (nb==ab).all(): break
        af,ab=nf,nb
    ek={}
    m=np.zeros(ny*nz)
    for i,j in els:
        n=[nid(i,j),nid(i,j+1),nid(i+1,j+1),nid(i+1,j)]; dd=np.array([3*k+m_ for k in n for m_ in range(3)]); kap=B(hy/2,hz/2)@C@u[dd]; e=1e6*t/2*np.abs([kap[0],kap[1]]); ek[(Y[j]+hy/2,Z[i]+hz/2)]=e.max()
    a=np.array([(y,z,e) for (y,z),e in ek.items()]); reg=lambda y0,y1,z0,z1:a[(a[:,0]>y0)&(a[:,0]<y1)&(a[:,1]>z0)&(a[:,1]<z1),2].max()
    rf=lambda s:kf*np.maximum(W[s]-gapf,0).sum()
    return dict(it=it,C431_C434=round(reg(16.5,20.5,40,46)),neg_edge_caps=round(reg(-20,-16.3,40,52.5)),peak=round(a[:,2].max()),at=a[a[:,2].argmax(),:2].round(0).tolist(),wmax=round(W[act[::3]].max(),2),wmin=round(W[act[::3]].min(),2)),(W,rf)
near=lambda r:np.any([np.hypot(yy-sy*8.6,zz-z)<r for sy in(-1,1) for z in(14,68)],0)
if __name__=='__main__':
    scr=near(2.3); top=R(16.9,21.6,70.7,78.65); rail=R(20.4,21.6,59.5,78.65); bot=R(16.6,21.6,9.0,9.7)|R(19.6,21.6,9.0,13.6)|R(16.6,21.6,9,11.5,-1); ledge=R(17,21.6,70.7,78.65)
    mid=R(20.4,21.6,30,66)
    cases={'screws today':(scr&False,pads,scr,None),'corners':(top|bot,pads|ledge,None,None),'corners+top rails':(top|rail|bot,pads|ledge,None,None),
     'corners + soft edge strips 100 N/mm':(top|bot,pads|ledge,None,mid*100./mid.sum()),'corners + strips 50 N/mm':(top|bot,pads|ledge,None,mid*50./mid.sum()),'corners + strips 25 N/mm':(top|bot,pads|ledge,None,mid*25./mid.sum())}
    for n,(fr,bk,two,ex_) in cases.items():
        for L in(330,-330):
            r,(W,rf)=solve(fr,bk,L,two,extra=ex_ if L>0 else None); print(f'{n:38} {L:5} {r}', dict(top=round(rf(top)),bot=round(rf(bot))) if two is None and L>0 else '', 'strip N %.0f'%(ex_@W) if ex_ is not None and L>0 else '')
