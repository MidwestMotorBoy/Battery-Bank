s=open('/tmp/rp/seal2.py').read(); exec(s[:s.index("f,(a,b)=")].replace("N0=0;",""))
from matplotlib.patches import Circle
C2=dict(lid='#a9bccb',cover='#4d7696',ring='#d8402a',port='#c9c9c9')
f,ax=plt.subplots(1,3,figsize=(15,4.6),dpi=140); T=['1. Drop the ring in, no pushing','2. The port cover comes down on it','3. Screws tight: the slope squeezes it on the port']
r=.73; zc=80.70; Y=[6.5+t*(S.USB_RING_W/2+.53) for t in(-1,1)]+[-6.5+S.USB_RING_W/2+.53]
for i,a in enumerate(ax):
    draw(a,L,'x',PX,C2['lid'],2);draw(a,J,'x',PX,C2['port'],2)
    if i<2: [a.add_patch(Circle((y,zc),r,fc=C2['ring'],ec='#222',lw=.7,zorder=3)) for y in Y[:2]]
    else: draw(a,O,'x',PX,C2['ring'],3)
    if i: draw(a,G if i==2 else G.translate((0,0,zc+r-ZC+.25)),'x',PX,C2['cover'],2)
    a.set_xlim(-.6,14.5);a.set_ylim(78.2,84.2);a.set_aspect('equal');a.axis('off');a.set_title(T[i],fontsize=14)
    a.text(6.5,79.75,'USB-C port',ha='center',fontsize=11,zorder=5)
ax[0].text(13.7,79.2,'lid',ha='center',fontsize=11,zorder=5);ax[0].text(12.2,81.75,'O-ring',ha='center',fontsize=11);ax[1].text(6.5,83.2,'port cover',ha='center',fontsize=11)
for y in(1.,12.): ax[1].annotate('',(y,83.2),(y,84.),arrowprops=dict(arrowstyle='->',lw=1.5),zorder=6)
plt.tight_layout();plt.savefig('/tmp/rp/funnel.png')
