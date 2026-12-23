"""cross-section temperature pictures at z 42, t = 5 min into 100 W, same colours: today vs flat pack with gel"""
import numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt, flat3d as F, sys
import multiprocessing as mp
def one(a):
    v,out,ln,lx=a; F.setup(v); g=F.P.get_grid(); z=np.load(f'results/fp/dis100_{v}_std.npz'); T=np.full(g.n,np.nan); T[g.dom]=z['snap_t5']+25
    k=np.searchsorted(g.edges[2],42)-1; e=g.edges; fig=plt.figure(figsize=(9,4.6),dpi=110); ax=fig.add_axes([.02,.02,.96,.96]); ax.set_facecolor('w')
    im=ax.pcolormesh(e[1],e[0],np.ma.masked_invalid(T[:,:,k]),cmap='inferno',vmin=25,vmax=60,shading='flat')
    th=np.linspace(0,7,200)
    for _,cx,cy,_ in F.P.CELLS: ax.plot(cy+10.85*np.sin(th),cx+10.85*np.cos(th),color='w',lw=.8)
    ax.set_aspect('equal'); ax.set_xlim(-64,64); ax.set_ylim(np.mean(e[0][[0,-1]])-41,np.mean(e[0][[0,-1]])+31); ax.axis('off')
    cb=fig.add_axes([.3,.11,.4,.03]); c=fig.colorbar(im,cax=cb,orientation='horizontal'); c.set_label('°C',fontsize=11); fig.savefig(out,transparent=False,facecolor='w'); return v,float(np.nanmax(T[:,:,k]))
if __name__=='__main__':
    with mp.get_context('spawn').Pool(2) as p: print(p.map(one,[('today','/tmp/fp2/sec_today.png',0,0),(sys.argv[1],'/tmp/fp2/sec_flat.png',0,0)]))
