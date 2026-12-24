"""python3 any.py in.npz out.json "Name" ['[{"t":1.2,"p":"L401","s":"..."}]'] : replay for any drop direction. Viewer axes: y up from the floor, x along the pack's ports (across it for an end drop)."""
import sys,json; sys.path.insert(0,'/tmp/rp'); import numpy as np; from conv import pack
s=open('/tmp/rp/real.py').read(); NM=eval(s[s.index('NM=')+3:s.index('\ndef go')])
def axes(d):
    d=np.asarray(d,float); up=-d/np.linalg.norm(d); a=np.array([0,1.,0]) if abs(up[2])>.95 else np.array([0,0,1.]); x=a-up*(a@up); x/=np.linalg.norm(x); return np.array([x,up,np.cross(x,up)])
def go(src,out,name,ev=(),ddir=None):
    z=np.load(src); d=z['drop_dir'] if ddir is None else ddir; R=axes(d); fp=np.asarray(z['floor_point'],float)
    p=(z['pos'].astype(float)*float(z['scale'])-fp)@R.T; T=z['tri'].astype(int); pn=[NM.get(str(n),str(n)) for n in z['part_names']]; tp=z['tri_part']; t=z['t_ms']
    order=[];pr=[];n=0
    for k in dict.fromkeys(pn):
        i=np.nonzero(np.isin(tp,[j for j,q in enumerate(pn) if q==k]))[0]; order.append(i); pr.append([k,n,len(i)]); n+=len(i)
    h=dict(t=z['hist_t_ms'],floor=z['floor_kN']); st=z['board_strain_ue'].astype(float); pack(out,name,pr,T[np.concatenate(order)],t,p,st,int(z['board_first']),h,list(ev),perm=(0,1,2))
    print(name,'dir',d,'floor peak %.2f kN at %.2f'%(h['floor'].max(),h['t'][h['floor'].argmax()]),'lowest y',round(p[...,1].min(),2),'strain peak at',t[st.max(1).argmax()],'cells',np.round(z['cell_g'].max(1)),'board g',round(float(z['board_g'].max())),'parts',[k[0] for k in pr])
if __name__=='__main__': go(sys.argv[1],sys.argv[2],sys.argv[3],json.loads(sys.argv[4]) if len(sys.argv)>4 else [])
