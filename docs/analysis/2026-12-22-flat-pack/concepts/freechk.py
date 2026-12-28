"""PLUG=3 python3 freechk.py [png] : top holder that ends beside the outer cells, soft rings on those"""
import sys; from flat2 import *; import mount as MT
V=lambda a,b:round((a^b).volume(),3)
if __name__=='__main__':
    assert FREE; up=(0,0,ZL-ZT); H=MT.holder_petg(); R=MT.rings(); P=plugs(); C=U(*fcells)
    if len(sys.argv)>1:
        import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
        c=MT.mcup().translate((0,0,ZT-ZL)); fig,ax=plt.subplots(2,2,figsize=(24,20)); W=U(*[wire(w['pts'],w['r']) for w in FW.values()])
        for a,z in zip(ax.flat,(74.,77.3,77.8,78.4)):
            for m,col in((c,'0.7'),(C,'lightblue'),(fstrips(),'orange'),(MT.board(),'g'),(W,'r'),(P,'c'),(R,'m'),(H,'k')):
                for q in m.slice(z).to_polygons(): q=np.vstack([q,q[:1]]); a.plot(q[:,1],q[:,0],color=col,lw=1.6)
            a.set_title('z %.1f'%z); a.set_xlim(-2,48); a.set_ylim(-1,32); a.set_aspect('equal'); a.set_xticks(range(0,48,4)); a.grid(alpha=.3)
        plt.tight_layout(); plt.savefig(sys.argv[1],dpi=50); sys.exit()
    L=lid2(); cup=MT.mcup(); hu=U(*[MF.hull_points(v.reshape(-1,3)) for v in BP.values()]); W=U(*[U(wire(w['pts'],w['r']),wire(w['bare'],w['rb'])) for w in FW.values()])
    print('bodies holder/rings/plugs',[[round(b.volume(),1) for b in x.decompose()] for x in(H,R,P)],'g holder %.2f ring %.2f'%(H.volume()*1.27e-3,R.volume()/2*1.2e-3))
    for n,b in dict(holder=H,plugs=P,cells=C,strips=fstrips(),board=MT.board(),parts=hu,wires=W).items(): print('rings vs',n,V(R,b),'gap %.2f'%R.min_gap(b,3),flush=True)
    for n,b in dict(cup=cup,lid=L).items(): print('assembled rings vs',n,V(R.translate(up),b),'gap %.3f'%R.translate(up).min_gap(b,3),'holder',V(H.translate(up),b),flush=True)
    oc=U(*[pz(circ(PR,y,CR),Zc0,Zc1) for y in MT.OUT]); print('outer cells slide past the holder',{d:V(oc.translate((0,0,d)),H) for d in(-3.,-1.,1.,3.)},'holder vs cells',V(H,C))
    print('strips from above',{d:(V(fstrips().translate((0,0,d)),H)) for d in(.1,.8,2.)},'rings from above, after the strips',{d:(V(R.translate((0,0,d)),H),V(R.translate((0,0,d)),fstrips())) for d in(.1,.5,1.,2.)},'plugs through them',{d:V(P.translate((0,0,d)),R) for d in(1.,3.,5.)})
