import sys;sys.path.insert(0,'/tmp/fp2')
from flat2 import *
import mount as MT, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.path import Path; from matplotlib.patches import PathPatch
up=(0,0,ZL-ZT); L=lid2();G=guard();H=MT.mholder(True).translate(up);K=pins().translate(up);O=oring();P=lips2();B=MT.board().translate(up);C=MT.mcup();R=rimlip()
J=U(*[MF.hull_points(BP[n].reshape(-1,3)[BP[n].reshape(-1,3)[:,2]>78.55]) for n in('J401','J501')]).translate(up)
def cut(m,ax_,c):      # section plane; returns polygons in (horizontal, z)
    q=m.translate((0,-c,0)).rotate((-90,0,0)) if ax_=='y' else m.translate((-c,0,0)).rotate((0,0,-90)).rotate((-90,0,0))
    return [np.asarray(p) for p in q.slice(0.).to_polygons()]
def draw(a,m,ax_,c,col,z=1):
    v=[];k=[]
    for p in cut(m,ax_,c): v+=[*p,p[0]];k+=[1]+[2]*(len(p)-1)+[79]
    if v: a.add_patch(PathPatch(Path(v,k),fc=col,ec='#222',lw=.7,zorder=z))
f,(a,b)=plt.subplots(1,2,figsize=(12,5.6),dpi=170,gridspec_kw=dict(width_ratios=[1.25,1]))
CL=dict(lid='#a9bccb',cover='#4d7696',ring='#d8402a',port='#c9c9c9',hold='#d9c48a',key='#2f9e5b',soft='#e58a5a',pcb='#3c7a4a',cup='#8b97a3')
for m,c,z in((L,'lid',2),(G,'cover',2),(J,'port',2),(O,'ring',3),(B,'pcb',1),(H,'hold',1)): draw(a,m,'x',PX,CL[c],z)
for m,c,z in((L,'lid',2),(H,'hold',1),(K,'key',3),(P,'soft',2)): draw(b,m,'x',20.4,CL[c],z)
a.set_xlim(-.6,14.5);a.set_ylim(77.4,83.6);b.set_xlim(17,28.5);b.set_ylim(69,84.6)
s=1
print([a.get_xlim(),cut(O,'x',PX)[0][:3]])
N=dict(xycoords='data',textcoords='data',fontsize=12,arrowprops=dict(arrowstyle='-',lw=1),ha='center')
a.annotate('O-ring, pushed in\nfrom outside',(12.2,79.7),(12.3,82.6),**N);a.annotate('port cover holds it in',(1.15,80.8),(3.2,82.9),**N);a.annotate('lid',(13.9,79.5),(14.1,78.1),**N);a.text(6.5,79.75,'USB-C port',ha='center',fontsize=12)
b.annotate('lid',(25.9,80.3),(27.3,81.8),**N);b.annotate('snap clip',(22.75,75.5),(19.0,71.2),**N);b.annotate('soft collar\ncentres it',(25.2,79.05),(27.3,76.2),**N);b.annotate('cell holder',(25.9,72.5),(27.2,70.2),**N)
a.set_title('Seal round each port',fontsize=14);b.set_title('Clip that ties the lid to the cells and board',fontsize=14)
for q in(a,b): q.set_aspect('equal');q.axis('off')
plt.tight_layout();plt.savefig('/tmp/rp/seal2.png')
