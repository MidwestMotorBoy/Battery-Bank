"""2-D plane-strain check of one cup rib (section across the cells): cans push on the foot, floor holds the board-side face.
Prints the peak von Mises stress in the PA12 per 1000 g of deceleration."""
import numpy as np, scipy.sparse as sp, scipy.sparse.linalg as sl
import flat2 as F2, os
from flat2 import *
if 'RIBT' in os.environ: q=float(os.environ['RIBT']); F2.W2R=1.0+q/2; F2.WEBY=24.8+q; F2.FIL=float(os.environ.get('FIL','1.5'))      # thicker webs
h=.1; x0,x1,y0,y1=14.,33.,0.,36.; nx,ny=round((x1-x0)/h),round((y1-y0)/h)
from matplotlib.path import Path
def inside(cs,X,Y):
    r=np.zeros(X.shape,int)
    for p in cs.to_polygons():
        p=np.asarray(p); a=.5*np.sum(p[:,0]*np.roll(p[:,1],-1)-np.roll(p[:,0],-1)*p[:,1]); r+=np.sign(a).astype(int)*Path(p).contains_points(np.c_[X.ravel(),Y.ravel()]).reshape(X.shape)
    return r>0
X,Y=np.meshgrid(x0+h*(np.arange(nx)+.5),y0+h*(np.arange(ny)+.5),indexing='ij')
sec=csU(fsh-cav,ribs2()^fsh); solid=inside(sec,X,Y)
E,nu=1700.,.4; D=E/((1+nu)*(1-2*nu))*np.array([[1-nu,nu,0],[nu,1-nu,0],[0,0,(1-2*nu)/2]])
gp=np.array([-1,1])/3**.5; ke=np.zeros((8,8)); xi=np.array([-1,1,1,-1]);et=np.array([-1,-1,1,1])
def Bm(a,b):
    dx=xi*(1+et*b)/4*2/h; dy=et*(1+xi*a)/4*2/h; B_=np.zeros((3,8)); B_[0,::2]=dx;B_[1,1::2]=dy;B_[2,::2]=dy;B_[2,1::2]=dx; return B_
for a in gp:
    for b in gp: ke+=Bm(a,b).T@D@Bm(a,b)*h*h/4
nid=lambda i,j:i*(ny+1)+j
I,J=np.nonzero(solid); en=np.stack([nid(I,J),nid(I+1,J),nid(I+1,J+1),nid(I,J+1)],1); ed=np.stack([2*en,2*en+1],2).reshape(len(en),8)
K=sp.coo_matrix((np.tile(ke.ravel(),len(en)),(np.repeat(ed,8,1).ravel(),np.tile(ed,(1,8)).ravel())),shape=(2*(nx+1)*(ny+1),)*2).tocsr()
f=np.zeros(K.shape[0]); per_g=.150*9.81/(RIB_Z[1]-RIB_Z[0])/2    # N/mm per g and per can on this rib
for yc in(.5*PI,1.5*PI):
    faces=[]
    for i,j in zip(I,J):
        cx,cy=x0+h*(i+.5),y0+h*(j+.5); r=np.hypot(cx-PR,cy-yc)
        if CR+.4<=r<CR+.4+1.2*h and 19.9<cy<25.0 and cx<21.5: faces.append((i,j,(cx-PR)/r,(cy-yc)/r))
    sx=sum(a for *_,a,b in faces); F=per_g/sx
    for i,j,a,b in faces:
        for n in(nid(i,j),nid(i+1,j),nid(i+1,j+1),nid(i,j+1)): f[2*n]+=F*a/4; f[2*n+1]+=F*b/4
fix=set()
for j in range(ny+1):
    if y0+h*j<=YBD-RF+.01:
        col=[i for i in range(nx) if j<ny and solid[i,j]]
        if col: fix.add(2*nid(max(col)+1,j))
for i in range(nx+1): fix.add(2*nid(i,0)+1)
used=np.unique(ed); free=np.setdiff1d(used,list(fix)); u=np.zeros(K.shape[0]); u[free]=sl.spsolve(K[free][:,free].tocsc(),f[free])
s=(D@Bm(0,0)@u[ed].T).T; sz=nu*(s[:,0]+s[:,1]); vm=np.sqrt(.5*((s[:,0]-s[:,1])**2+(s[:,1]-sz)**2+(sz-s[:,0])**2)+3*s[:,2]**2)
o=np.argsort(-vm)[:5]; print('peak vM per 1000 g: %.1f MPa'%(1000*vm.max()),'99.5th pct %.1f'%(1000*np.percentile(vm,99.5)),[(round(x0+h*I[k],1),round(y0+h*J[k],1)) for k in o],'rib tip moves %.3f mm per 1000 g'%(1000*np.abs(u[2*en[(Y[I,J]>19.9)&(Y[I,J]<25)&(X[I,J]<21)]]).max()))
for lo,hi in((22.2,24.4),): w=(Y[I,J]>lo)&(Y[I,J]<hi)&(X[I,J]>22)&(X[I,J]<27); print('mid web mean/peak',round(1000*vm[w].mean(),1),round(1000*vm[w].max(),1))
