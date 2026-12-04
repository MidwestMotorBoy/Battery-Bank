import json,sys,numpy as np,matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Rectangle, Circle
d=json.load(open(sys.argv[1])); obj=sys.argv[2]; out=sys.argv[3]
V=[];F=[];mat=None
for l in open(obj):
    p=l.split()
    if not p: continue
    if p[0]=='v': V.append([float(x) for x in p[1:3]])
    elif p[0]=='usemtl': mat=p[1]
    elif p[0]=='f': F.append((mat,[int(x.split('/')[0])-1 for x in p[1:]]))
V=np.array(V)
FETS={'Q401':(109.55,99.8),'Q402':(114.05,99.8)}
def toboard(L,c): return np.c_[c[0]-L[:,0], c[1]-L[:,1]]   # rotation 180
def jlc_local(P): return np.c_[P[:,1],P[:,0]]               # EasyEDA mesh -> footprint frame (KiCad, y down)
# real part, Vishay 76654 nominal, top view in footprint frame (y down, pin 1 top-left)
def rect(x0,x1,y0,y1): return np.array([[x0,y0],[x1,y0],[x1,y1],[x0,y1]])
REAL=[]
for y in(-0.975,-0.325,0.325,0.975):
    REAL.append(('lead',rect(-1.65,-1.33,y-0.2,y+0.2))); REAL.append(('lead',rect(1.33,1.65,y-0.2,y+0.2)))
REAL.append(('pad',rect(-1.08,-0.24,-1.35,1.35)))   # D2 (pin 1-4 side, drain D1)
REAL.append(('pad',rect(0.11,1.02,-1.35,1.35)))     # D1 (pin 5-8 side, S1/D2 = SW)
netcol={}
pal=['#c8a24a','#7fae6a','#6a9fc8','#c87a6a','#a87ac8','#8a8a8a','#c8c06a','#6ac8b8']
ROLE=[('GND','#4a7fd0','GND'),('SW','#e08a2a','SW1 / SW2 (switch node)'),('SNS','#c04040','drain: AC_SNS_N (Q401) / BAT_SNS_P (Q402)'),
      ('HG','#3a9a5a','gates HG/LG'),('LG','#3a9a5a','gates HG/LG')]
def col(n):
    short=n.split('/')[-1]
    for k,c,lab in ROLE:
        if (k=='GND' and short=='GND') or (k!='GND' and short.startswith(k) if k in('HG','LG') else k in short and k!='GND'):
            netcol[lab]=c; return c
    netcol['other nets']='#b0b0b0'; return '#b0b0b0'
fig,axs=plt.subplots(1,2,figsize=(13,4.9))
for ax,which in ((axs[0],'real'),(axs[1],'jlc')):
    for z in d['zones']:
        ax.add_patch(Polygon(z['pts'],closed=True,fc=col(z['net']),ec='none',alpha=.35,zorder=1))
        for h in z['holes']: ax.add_patch(Polygon(h,closed=True,fc='white',ec='none',zorder=1.1))
    for t in d['tracks']:
        if t['via']: ax.add_patch(Circle(t['s'],t['w']/2,fc='#bbbbbb',ec='k',lw=.3,zorder=2))
        else: ax.plot([t['s'][0],t['e'][0]],[t['s'][1],t['e'][1]],lw=t['w']*72/ (25.4) * 4.2,color=col(t['net']),alpha=.6,solid_capstyle='round',zorder=1.5)
    for p in d['pads']:
        for poly in p['poly']:
            q=p['ref'] in FETS
            ax.add_patch(Polygon(poly,closed=True,fc=col(p['net']),ec='k',lw=.8 if q else .3,alpha=.95 if q else .6,zorder=3))
    for ref,c in FETS.items():
        if which=='real':
            for kind,r in REAL:
                ax.add_patch(Polygon(toboard(r,c),closed=True,fc='#1f3fbf',ec='#0a1a60',lw=.6,alpha=.55,zorder=4))
            ax.add_patch(Polygon(toboard(rect(-1.65,1.65,-1.65,1.65),c),closed=True,fill=False,ec='#1f3fbf',lw=1.5,zorder=5))
            p1=toboard(np.array([[-1.49,-0.975]]),c)[0]
        else:
            for m,f in F:
                if m in('2','3'): ax.add_patch(Polygon(toboard(jlc_local(V[f]),c),closed=True,fc='#d02020',ec='none',alpha=.5,zorder=4))
            ax.add_patch(Polygon(toboard(rect(-1.5,1.5,-1.5,1.5),c),closed=True,fill=False,ec='#d02020',lw=1.5,zorder=5))
            p1=toboard(np.array([[-1.34,-0.975]]),c)[0]
        ax.plot(*p1,marker='*',color='yellow',mec='k',ms=11,zorder=6)
        ax.text(c[0],c[1]-2.15,ref,ha='center',fontsize=10,weight='bold',zorder=6)
    ax.set_xlim(106.6,117.0); ax.set_ylim(102.6,97.0); ax.set_aspect('equal')
    ax.set_xlabel('board x (mm)'); ax.set_ylabel('board y (mm)')
axs[0].set_title('Real SiZ240DT, Vishay case outline 76654 (3.3 x 3.3 mm)\nblue = its 8 leads and 2 paddles, fully on our pads\nGND leads 0.27 mm from the SW paddle pad',fontsize=10)
axs[1].set_title("JLC's library part C3289403 (EasyEDA model, 3.0 x 3.0 mm)\nred = its leads and paddles, leads half off our pads\nGND pins 5-7 end 0.12 mm from the SW paddle pad",fontsize=10)
h=[Rectangle((0,0),1,1,fc=col(n),alpha=.7) for n in netcol]
fig.legend(h,[n or '(no net)' for n in netcol],loc='lower center',ncol=min(6,len(netcol)),fontsize=8,frameon=False)
fig.suptitle('Q401 / Q402 on the board, top view (F.Cu copper and pads coloured by net; yellow star = pin 1, G1)',fontsize=11)
plt.tight_layout(rect=(0,0.07,1,0.95)); plt.savefig(out,dpi=150)
print(netcol)
