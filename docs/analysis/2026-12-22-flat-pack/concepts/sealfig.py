import sys; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from sealstack import mc,items,G
T,S='#191919','#666666'; plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'text.color':T,'axes.labelcolor':S,'xtick.color':S,'ytick.color':T})
tu='H3C, tuned with one test print'; st='H3C, stock settings'
fig=plt.figure(figsize=(12,11.2),facecolor='white'); gs=fig.add_gridspec(3,1,height_ratios=[1.15,1,1],hspace=.5,left=.36,right=.96,top=.9,bottom=.07)
ax=fig.add_subplot(gs[0]); I=items('now',tu); J=items('now',st)
rows=[('Port along the board edge (outline, holder, lid)',I['place_y'][0]),("Bought ring's thickness (moves the ring's limit)",.066),('Port cover height',I['cover'][0]),("Red ring size (goes away with the 7 x 2 ring)",I['part'][0]),('Lid opening, stock settings',J['opening'][0]),('Port front to back (holder, lid)',I['place_x'][0]),('Lid opening, tuned',I['opening'][0]),('Port soldered on the board',I['conn'][0])]
rows=[(a,2*b) for a,b in rows]; rows.sort(key=lambda r:r[1]); y=np.arange(len(rows)); ax.barh(y,[r[1] for r in rows],height=.55,color='#257de0'); ax.set_yticks(y,[r[0] for r in rows])
for i,r in enumerate(rows): ax.text(r[1]+.003,i,'± %.2f'%r[1],va='center',color=T)
ax.set_xlim(0,.22); ax.set_title('What moves the gap round the port, mm per side (95 % of parts fall inside)',loc='left',fontsize=12.5,fontweight='bold'); ax.spines[['top','right','left']].set_visible(False); ax.tick_params(axis='y',length=0); ax.grid(axis='x',color='#e6e6e6',lw=.8); ax.set_axisbelow(True)
b=np.linspace(-.2,1.,121); m=(b[1:]+b[:-1])/2
for k,nm,row in(('now','Red ring kept + 8 x 1.5 mm ring, new port cover',1),('new','7 x 2 mm ring in the groove, red ring off, new port cover (chosen)',2)):
    ax=fig.add_subplot(gs[row]); lo,mi,hi=G[k][1]; ax.axvspan(lo,hi,color='#efefef',lw=0); ax.axvline(mi,color=T,lw=1.6)
    for sh,c,l in((0,'#257de0','As built'),(.25,'#f47230','Ports left 0.25 mm off by a knock')):
        d,left=mc(k,tu,sh); w=d.max((1,2,3)); h=np.histogram(w,b)[0]/len(w)*100; ax.fill_between(m,h,color=c,alpha=.16,lw=0); ax.plot(m,h,color=c,lw=2,label=l); ok=100*(left>0).all((1,2,3)).mean(); p=h.max(); q=m[h.argmax()]; ax.text(q-(.07 if sh==0 else -.07),p*(.93 if sh==0 else .72),'%s %% seal'%('99.9' if 99.9<=ok<99.95 else 'over 99.9' if ok>=99.95 else '%.0f'%ok if ok<99 else '%.1f'%ok),bbox=dict(fc='white',ec='none',pad=1.5,alpha=.85) if sh else None,zorder=5,ha='right' if sh==0 else 'left',color=T,fontsize=11)
    ax.text(mi+.008,5.1,'Ring lets go at %.2f mm\n(grey: thin to thick cord, %.2f to %.2f)'%(mi,lo,hi),color=T,va='top',fontsize=10.5)
    ax.set_ylim(0,5.4); ax.set_xlim(-.2,1.); ax.set_yticks([]); ax.spines[['top','right','left']].set_visible(False); ax.set_title(nm,loc='left',fontsize=12.5,fontweight='bold')
    ax.set_xlabel('Loosest spot round both ports: extra gap compared with the drawing, mm'); 
    if row==1: ax.legend(frameon=False,loc='lower left',bbox_to_anchor=(-.55,.45),labelcolor=T,fontsize=10)
fig.text(.02,.965,'Port seal: tolerance stack against what the ring can take',fontsize=16,fontweight='bold'); fig.text(.02,.938,'Simulated: 100,000 boxes, H3C with tuned settings, assumed print spreads. Nothing measured on real prints yet.',color=S)
fig.savefig('../seal-test-box/port-seal-tolerance.png',dpi=150)
