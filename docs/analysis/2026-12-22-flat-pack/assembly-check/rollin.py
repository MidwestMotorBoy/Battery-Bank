import numpy as np
from shapely.geometry import Polygon,MultiPolygon,box as B
from shapely.affinity import rotate,translate
from shapely.ops import unary_union as UU
from scipy.optimize import minimize
XR,ZLG,ZL,ZC,TOP=34.3,74.75,78.75,80.35,83.15
def cover(jc=.15,jg=.1,sb=.08,st=.01,sx=.2,bh=.2,tip=.15,flat=0.):
    front=B(21.03,ZC,XR+2.0,TOP).union(B(XR+jg,72.0-(jc-.15),XR+jg+1.9,TOP)); z=ZLG-jc
    # tooth: under the rim, sloping away to the tip
    tooth=Polygon([(XR+jg+.01,72.-(jc-.15)),(XR+jg+.01,z),(33.1+flat,z),(33.1,z-tip),(33.1,z-.75)]) if flat else Polygon([(XR+jg+.01,72.-(jc-.15)),(XR+jg+.01,z),(33.1,z-tip),(33.1,z-.75)])
    m=front.union(tooth).difference(B(30,ZL-sb,XR+.6+sx,ZC+st))
    back=B(15.5,81.25,21.03,TOP).union(B(15.5,81.25,22.6,83.95)).difference(B(18.4-2.6-bh,0,18.4+2.6+bh,82.25)).difference(B(17.2,0,19.6,99))
    return UU([m,back])
def lid(h=0.,rear=0.,tch=0.,bt=0.):
    t=Polygon([(26.9,ZL),(34.9-tch,ZL),(34.9,ZL+tch),(34.9,ZC-tch),(34.9-tch,ZC),(28.6,ZC),(26.9,79.8)])
    b=B(10,ZL,24.1,ZC).union(B(10,ZC-.1,20.83,81.15)).union(Polygon([(15.8,81.15),(15.8+bt,82.15),(21.-bt,82.15),(21.,81.15)]))
    m=UU([t,b,B(24,78.9,27,79.7)]); a=np.degrees((rear-h)/33.9); return translate(rotate(m,a,origin=(XR,ZL)),0,h)
cup=UU([B(30.1,ZLG,34.3,77.55),Polygon([(30.1,60),(33.4,60),(33.4,69.2),(31.8,70.76),(31.8,72.05),(32.98,73.3),(32.98,75),(30.1,75)])])
def room(c,obs,a,g=None):
    px=XR-.6; q=rotate(c,-a,origin=(px,ZLG))   # shapely: positive = counter-clockwise in (x,z); cover's back up
    def f(v):
        if max(abs(v[0]-g[0])-(.35 if a else .001),abs(v[1]-g[1])-(.35 if a else .001))>0: return -1-abs(v[0])-abs(v[1])
        w=translate(q,v[0],v[1]); return obs.distance(w)-(2*obs.intersection(w).area+.02 if obs.intersects(w) else 0)
    best=(-9,*g)
    for s in(g,(g[0]+.05,g[1]-.08),(g[0]-.04,g[1]-.03)):
        r=minimize(lambda v:-f(v),s,method='Nelder-Mead',options=dict(xatol=.004,fatol=.002,maxiter=90,initial_simplex=[s,(s[0]+.04,s[1]),(s[0],s[1]-.05)]))
        if -r.fun>best[0]: best=(-r.fun,*r.x)
    return best
A=(0,.5,1,1.5,2,2.5,3,3.5,4,5,6,7,8,10,12,15,20)
def curve(h=0.,rear=0.,tch=0.,bt=0.,**k):
    c=cover(**k); o=UU([lid(h,rear,tch,bt),cup]); g=(0.,0.); out=[]
    for a in A:
        r=room(c,o,a,g); g=r[1:]; out.append(round(float(r[0]),3))
    return out
if __name__=='__main__':
    print(A)
    # direction check
    print('closed overlap',round(cover().intersection(UU([lid(),cup])).area,4))
    for n,k in dict(now={},boss=dict(bh=.6),boss_slot=dict(bh=.6,sb=.25),slot_top=dict(bh=.6,sb=.08,st=.01,sx=.5),all=dict(bh=.6,sb=.25,jc=.35)).items(): print(n,curve(**k),flush=True)
