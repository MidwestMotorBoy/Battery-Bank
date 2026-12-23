"""Does the lid stay flat enough to press the rim lips? Mindlin plate, held at the five posts, line load along the rim lip. Prints the lift at the lip."""
import numpy as np, scipy.sparse as sp, scipy.sparse.linalg as sl, sys
from matplotlib.path import Path
from flat2 import *
E,nu=1670.,.4
def run(q,t0=2.4,flange=0.,fw=3.,h=1.,rib=0.,rx=(3.45,11.6,25.5),rw=2.4,sq=.65):   # q = load per mm of both lips together at the nominal squeeze sq; they act as springs
    out=cav.offset(3.8,R_); b=out.bounds(); nx,ny=int((b[2]-b[0])/h)+1,int((b[3]-b[1])/h)+1
    X,Y=np.meshgrid(b[0]+h*(np.arange(nx)+.5),b[1]+h*(np.arange(ny)+.5),indexing='ij'); P=np.c_[X.ravel(),Y.ravel()]
    ins=lambda c:np.logical_xor.reduce([Path(np.asarray(p)).contains_points(P) for p in c.to_polygons()]).reshape(X.shape)
    S_=ins(out)&~ins(opening2); fl=S_&~ins(out.offset(-fw,R_)) if flange else 0*S_
    t=np.where(fl>0,(t0**3+flange)**(1/3) if False else t0+flange,t0)      # flange = extra height round the edge
    for x_ in rx: t=np.where(S_&(np.abs(X-x_)<=rw/2)&(np.abs(Y)>14)&(rib>0),np.maximum(t,t0+rib),t)
    gp=1/3**.5; xi=np.array([-1,1,1,-1]);et=np.array([-1,-1,1,1])
    def Bb(a,b_):
        dx=xi*(1+et*b_)/4*2/h;dy=et*(1+xi*a)/4*2/h;N=(1+xi*a)*(1+et*b_)/4
        k=np.zeros((3,12));k[0,1::3]=dx;k[1,2::3]=dy;k[2,1::3]=dy;k[2,2::3]=dx; g=np.zeros((2,12));g[0,0::3]=dx;g[0,1::3]=N;g[1,0::3]=dy;g[1,2::3]=N; return k,g
    D=np.array([[1,nu,0],[nu,1,0],[0,0,(1-nu)/2]])*E/12/(1-nu**2); G=E/2/(1+nu)*5/6
    kb=sum(Bb(a,c)[0].T@D@Bb(a,c)[0]*h*h/4 for a in(-gp,gp) for c in(-gp,gp)); g=Bb(0,0)[1]; ksh=g.T@g*G*h*h
    I,J=np.nonzero(S_); nid=lambda i,j:i*(ny+1)+j; en=np.stack([nid(I,J),nid(I+1,J),nid(I+1,J+1),nid(I,J+1)],1); ed=(3*en[:,:,None]+np.arange(3)).reshape(len(en),12); te=t[I,J]
    V=(te[:,None,None]**3*kb+te[:,None,None]*ksh); n=3*(nx+1)*(ny+1); K=sp.coo_matrix((V.ravel(),(np.repeat(ed,12,1).ravel(),np.tile(ed,(1,12)).ravel())),shape=(n,n)).tocsr()
    nxy=lambda k:(b[0]+h*(k//(ny+1)),b[1]+h*(k%(ny+1))); used=np.unique(en); ux,uy=nxy(used)
    fix=[3*k for k,x,y in zip(used,ux,uy) if min(np.hypot(x-a,y-c) for a,c in FSCR)<2.6]
    f=np.zeros(n); c=cav.offset(2.4,R_).to_polygons()[0]; c=np.vstack([c,c[:1]]); L=0
    path=[]; dg=np.zeros(n)
    for p0,p1 in zip(c[:-1],c[1:]):
        l=np.hypot(*(p1-p0)); m=max(1,int(l/.4))
        for s in (np.arange(m)+.5)/m: p=p0+s*(p1-p0); k=used[np.argmin((ux-p[0])**2+(uy-p[1])**2)]; f[3*k]+=q*l/m; dg[3*k]+=q/sq*l/m; path.append(k); L+=l/m
    free=np.setdiff1d(ed.ravel(),fix); u=np.zeros(n); u[free]=sl.spsolve((K+sp.diags(dg))[free][:,free].tocsc(),f[free]); w=u[3*np.array(path)]
    i=np.argmax(w); vol=(te.sum()*h*h)*1e-3; return w.max(),np.percentile(w,50),[round(float(v),1) for v in nxy(path[i])],L*q,vol
if __name__=='__main__':
    for q,fl,rb in((.12,0.,0.),(.24,0.,0.),(.24,1.6,0.),(.24,1.6,3.),(.24,1.6,4.),(.24,0.,4.),(.24,2.4,4.)):
        r=run(q,flange=fl,rib=rb); print(f'{q} N/mm, edge +{fl}, ribs +{rb}: squeeze left min {.65-r[0]:.2f}, median {.65-r[1]:.2f} of 0.65 mm at {r[2]}, lid {r[4]:.1f} cm3')
