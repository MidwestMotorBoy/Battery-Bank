import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.patches import Patch,PathPatch
from matplotlib.path import Path
import flat2 as N, flat2_v9 as O
from flat2 import *
from matplotlib.path import Path
hu={k:MF.hull_points(v.reshape(-1,3)) for k,v in BP.items()}
pcb=box(XB,XF,-21.6,21.6,4.3,78.65)-box(XB-1,XF+1,16.6,30,0,9.1)-box(XB-1,XF+1,-30,-16.6,0,9.1)
C=dict(cup='#7f97ab',cell='#d9cfa6',board='#2c7a4b',part='#3b3b3b',hit='#c8371f')
fig,a=plt.subplots(2,2,figsize=(11,10.4),facecolor='white')
def d(ax,m,z,c,**k):
    V=[];K=[]
    for p in m.slice(z).to_polygons(): P=np.asarray(p)[:,::-1]; V+=[*P,P[0]]; K+=[1]+[2]*(len(P)-1)+[79]
    if V: ax.add_patch(PathPatch(Path(V,K),color=c,lw=0,**k))
for r,(z,xl,hit) in enumerate(((45.,(12.5,31),('C421',)),(13.,(-28,-6),('L201',)))):
    for c,(F,t) in enumerate(((O,'Before'),(N,'Now'))):
        ax=a[r][c]; d(ax,F.cup2(),z,C['cup'])
        for x,y in FC: ax.add_patch(plt.Circle((y,x),CR,color=C['cell'],lw=0))
        d(ax,pcb,z,C['board'])
        for k,m in hu.items(): d(ax,m,z,C['hit'] if k in hit else C['part'])
        ax.set_xlim(*xl); ax.set_ylim(17.5,33.5); ax.set_aspect('equal'); ax.axis('off')
        ax.set_title(t+(', halfway up the board' if r==0 else ', near the bottom of the board'),fontsize=13,loc='left')
        n=lambda s,p,q,al='center':ax.annotate(s,p,q,fontsize=10.5,ha=al,va='center',arrowprops=dict(arrowstyle='-',color='k',lw=.9),bbox=dict(fc='white',ec='none',pad=1.5))
        if r==0:
            n('C421',(18.5,23.4),(15.6,21.0))
            if c==0: n('Rib foot, 0.7 mm away',(20.9,21.6),(25.,18.6))
            else: n('Foot cut back,\n1.9 mm away',(20.9,20.7),(25.6,18.8))
        else:
            n('L201',(-13.4,28.5),(-17.5,32.6))
            if c==0: n('Wall, 0.8 mm away',(-13.0,30.0),(-10.,32.8))
            else: n('Pocket, 1.4 mm away',(-13.0,30.6),(-10.2,32.8)); n('New stops for\nthe board edge',(-21.0,26.95),(-24.6,31.5)); n('',(-21.0,24.05),(-24.6,31.0))
fig.legend(handles=[Patch(color=C[k],label=l) for k,l in(('cup','Cup'),('cell','Cell'),('board','Circuit board'),('hit','Part that hit the cup'),('part','Other parts'))],loc='lower center',ncol=5,frameon=False,fontsize=11)
fig.tight_layout(rect=(0,.04,1,1)); fig.savefig('drop-fixes.png',dpi=110)
