from flat2 import *
import mount as MT, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
P=[('cup',MT.mcup(),'#cfcfc8'),('rim',rimlip(),'#d8402a'),('lid',lid2(),'#a9bccb'),('lips',lips2_bent(),'#f0603a'),('guard',guard(),'#4d7696'),('gpad',gpad(),'#e8a070'),('band',U(*bump2(True)),'#eebb88'),('face',face(True),'#f5d7b0'),('ht',MT.mholder(True),'#d9c48a'),('pcb',MT.board(),'#3a8f5a'),('usb',U(*[MF.hull_points(BP[n].reshape(-1,3)) for n in('J401','J501')]),'#888')]
f,a=plt.subplots(1,3,figsize=(21,8))
for ax,y in zip(a,(6.5,17.5,34.)):
    for n,m,c in P:
        q=m.translate((0,-y,0)).rotate((90,0,0))      # y -> z
        for p in q.slice(0.001).to_polygons():
            s=.5*(p[:,0]@np.roll(p[:,1],-1)-p[:,1]@np.roll(p[:,0],-1)); ax.fill(p[:,0],-p[:,1],color=c if s>0 else 'w',ec='k',lw=.6)
    ax.set_xlim(17,42);ax.set_ylim(66,90);ax.set_aspect('equal');ax.set_title(f'y {y}')
plt.tight_layout();plt.savefig('/tmp/ear/secg.png',dpi=55)
