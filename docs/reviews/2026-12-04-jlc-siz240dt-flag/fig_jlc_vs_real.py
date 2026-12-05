import sys,re,numpy as np,matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon
fp=open(sys.argv[1]).read(); obj=sys.argv[2]; out=sys.argv[3]
pads=[(m.group(1),float(m.group(2)),float(m.group(3)),float(m.group(4)),float(m.group(5)))
      for m in re.finditer(r'\(pad "(\w+)" smd rect \(at ([-\d.]+) ([-\d.]+)\) \(size ([\d.]+) ([\d.]+)\) \(layers "F.Cu"',fp)]
V=[];F=[];mat=None
for l in open(obj):
    p=l.split()
    if not p: continue
    if p[0]=='v': V.append([float(x) for x in p[1:3]])
    elif p[0]=='usemtl': mat=p[1]
    elif p[0]=='f': F.append((mat,[int(x.split('/')[0])-1 for x in p[1:]]))
V=np.array(V)
# footprint frame, y up (KiCad y down -> flip); EasyEDA mesh turned -90 to footprint frame: (x,y)->(y,-x)
def tofp(P): return np.c_[P[:,1],-P[:,0]]
fig,axs=plt.subplots(1,2,figsize=(10.5,5.4))
def board(ax):
    for n,x,y,w,h in pads:
        cy=-y
        ax.add_patch(Rectangle((x-w/2,cy-h/2),w,h,fc='#e0b050',ec='k',lw=.5,alpha=.85,zorder=1))
        if h<1: ax.text(x+(0.17 if x>0 else -0.17),cy,n,ha='center',va='center',fontsize=7,zorder=5)
    ax.plot(-2.2,1.4,'ko',ms=5)
# left: JLC library part
ax=axs[0]; board(ax)
for m,f in F:
    if m in('2','3'): ax.add_patch(Polygon(tofp(V[f]),closed=True,fc='#3060c0',ec='none',alpha=.45,zorder=2))
ax.add_patch(Rectangle((-1.5,-1.5),3,3,fill=False,ec='#3060c0',lw=1.5,zorder=3))
ax.annotate('lead ends 0.05 mm\nfrom the D1 paddle',xy=(-1.16,0.975),xytext=(-2.9,2.3),fontsize=8,arrowprops=dict(arrowstyle='->'))
ax.set_title("JLC's library part C3289403: 3.0 x 3.0 mm body\nleads only 0.17 mm onto the pads, inner ends over the paddle gap",fontsize=9)
# right: real part per Vishay 76654
ax=axs[1]; board(ax)
for sx in(-1,1):
    for y in(-0.975,-0.325,0.325,0.975):
        x0=1.65-0.32
        ax.add_patch(Rectangle((sx*x0 if sx>0 else -1.65,y-0.2),0.32,0.4,fc='#3060c0',alpha=.45,ec='none',zorder=2))
ax.add_patch(Rectangle((-1.65,-1.65),3.3,3.3,fill=False,ec='#3060c0',lw=1.5,zorder=3))
ax.annotate('lead 0.20 mm\nfrom the paddle',xy=(-1.24,0.975),xytext=(-2.9,2.3),fontsize=8,arrowprops=dict(arrowstyle='->'))
ax.set_title('Real SiZ240DT (Vishay 76654): 3.3 x 3.3 mm body\nleads fully on the pads, as Vishay land pattern 78115 intends',fontsize=9)
for ax in axs:
    ax.set_xlim(-3,3); ax.set_ylim(-2.6,2.7); ax.set_aspect('equal'); ax.set_xticks([]); ax.set_yticks([])
fig.suptitle('Q401/Q402/Q501/Q502 footprint at 0 deg (gold = board pads, blue = part leads and body outline). Left: JLC paddles drawn too; right: real paddles left off for clarity.',fontsize=9)
plt.tight_layout(); plt.savefig(out,dpi=130)
