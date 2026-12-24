import sys,os; sys.path.insert(0,'/tmp/rp'); import numpy as np; from conv import pack
NM=dict(shell_pa12='cup',cup='cup',lid='lid',guard='lid',bump_top='bumper',bump_bot='bumper',carrier='holder',rails_n='holder',rails_p='holder',spacers='holder',hold_t='holder',hold_b='holder',C1='cells',C2='cells',C3='cells',C4='cells',usb='parts')
def go(src,out,name,ev,tcut=None):
    z=np.load(src); p=z['pos'].astype(float)*float(z['scale']); p[...,0]-=z['floor_point'][0]; T=z['tri'].astype(int); pn=[NM.get(str(n),str(n)) for n in z['part_names']]; tp=z['tri_part']; t=z['t_ms']
    order=[];pr=[];n=0
    for k in dict.fromkeys(pn):
        i=np.nonzero(np.isin(tp,[j for j,q in enumerate(pn) if q==k]))[0]; order.append(i); pr.append([k,n,len(i)]); n+=len(i)
    orig=[str(q) for q in z['part_names']]; X=lambda k,f=None:p[:,np.unique(T[tp==orig.index(k)]),0]
    sh=orig.index('shell_pa12' if 'shell_pa12' in orig else 'cup')
    for k in('C531','C534','L201','L401','C421'):
        c=p[:,np.unique(T[tp==orig.index(k)])]; lo,hi=c[0,:,1:].min(0),c[0,:,1:].max(0); v=np.unique(T[tp==sh]); q=p[0,v]; top=c[0,:,0].max()
        m=v[(q[:,1]>lo[0]-6)&(q[:,1]<hi[0]+6)&(q[:,2]>lo[1]-12)&(q[:,2]<hi[1]+12)&(q[:,0]>top)]
        if len(m): g=p[:,m,0].min(1)-c[:,:,0].max(1); print(name,k,'gap to front wall start %.2f min %.2f at %.2f ms'%(g[0],g.min(),t[g.argmin()]))
    h=dict(t=z['hist_t_ms'],floor=z['floor_kN']); pack(out,name,pr,T[np.concatenate(order)],t,p,z['board_strain_ue'].astype(float),int(z['board_first']),h,ev)
    print(name,'floor peak',h['floor'].max(),'kN at',h['t'][h['floor'].argmax()],'min y',round(p[...,0].min(),2),'strain max per frame at',t[z['board_strain_ue'].max(1).argmax()],os.path.getsize(out)/1e6,'MB', 'tilt: lowest y at port end / bottom end', [ (round(p[f][p[0][:,2]>75][:,0].min(),2),round(p[f][p[0][:,2]<5][:,0].min(),2)) for f in(0,12,24,36,49)])
D='/home/user/pub3/'
go('in/replay_today_back.npz',D+'today-back.json',"Today's pack",[dict(t=1.39,p='C531',s='C531 and C534 reach the wall'),dict(t=1.39,p='C534',s='')])
go('in/replay_flat_f52082a_back.npz',D+'flat-back.json','Flat pack',[dict(t=.79,p='C421',s='C421 hits a rib foot'),dict(t=1.15,p='C556',s='C556 hits a rib foot'),dict(t=2.26,p='L201',s='L201 hits the front wall')])
go('in/replay_flat_ede752e_back.npz',D+'flat2-back.json','Flat pack',[])
