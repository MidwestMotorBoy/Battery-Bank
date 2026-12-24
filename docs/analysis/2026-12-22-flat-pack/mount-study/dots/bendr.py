from plate import *
Lu=sl.splu
ann=lambda y,z:(np.hypot(yy-y,zz-z)<2.3)&(np.hypot(yy-y,zz-z)>1.1)&(N>0)
PEG=[(-8.6,14.),(8.6,14.),(-8.6,68.),(8.6,68.)]
web=np.any([(abs(yy-y)<2.1)&(abs(zz-z)<2.6+(.4 if z>40 else .7)) for y,z in PEG],0)
padS=pads&~web; land=R(20.4,21.6,9.6,13.4)|R(20.4,21.6,9.6,68,-1)
hole=np.any([np.hypot(yy-y,zz-z)<1.0 for y,z in PEG],0)
def go(name,L,k=160.,wall=(-.1,)*4,on=(1,1,1,1),front=None,push=0.,two=None,gelk=1.5,mid=None,tie=None):
    # wall[i]= how far the wall has come past first touch at cap i (negative = gap). one-sided springs in caps, pads, lands; push= cells+holder pushing the pads forward (pads float, total force push)
    f0=F*L; kb=np.where(padS,2000.,np.where(pads,300.,0.))*1.; kt=np.zeros(ny*nz) if tie is None else np.where(padS,tie/padS.sum(),0.); kb=kb if tie is None else kb*0; kfv=np.zeros(ny*nz); g=np.full(ny*nz,9.)
    if two is None:
        for i,(y,z) in enumerate(PEG):
            if on[i]: a=ann(y,z); kfv[a]=k/a.sum(); g[a]=-wall[i]
        kfv[land]=2000.; g[land]=2.3
    if mid is not None: a=R(7.5,15.6,45,52.8); kfv[a]=mid[0]/a.sum(); g[a]=mid[1]
    if front is not None: kfv[front]=2000.; g[front]=0.
    s=0.; 
    def inner(s):
        af=kfv>0; ab=kb>0
        if two is not None: af=af&False
        for it in range(60):
            d=np.zeros(len(F)); f=f0.copy(); d[::3]=kfv*af+kb*ab+(2000.*two if two is not None else 0)+(gelk*gel if L<0 else 0)+1e-6+kt
            f[::3]+=kfv*af*g+kb*ab*s
            u=np.zeros(len(F)); u[act]=sl.spsolve((K+sp.diags(d)).tocsr()[act][:,act].tocsc(),f[act]); W=u[::3]
            nf=(kfv>0)&(W>g); nb=(kb>0)&(W<s)
            if two is not None: nf=nf&False
            if (nf==af).all() and (nb==ab).all(): break
            af,ab=nf,nb
        return u,W,(kb*ab*(s-W)).sum()
    if push:
        lo,hi=-1.,4.
        for _ in range(11):
            s=(lo+hi)/2; u,W,P_=inner(s)
            if P_<push: lo=s
            else: hi=s
    else: u,W,P_=inner(s)
    e=[]
    for i,j in els:
        n=[nid(i,j),nid(i,j+1),nid(i+1,j+1),nid(i+1,j)]; dd=np.array([3*q+m for q in n for m in range(3)]); kap=B(hy/2,hz/2)@C@u[dd]; e.append((Y[j]+hy/2,Z[i]+hz/2,1e6*t/2*np.abs(kap[:2]).max()))
    e=np.array(e); reg=lambda y0,y1,z0,z1:e[(e[:,0]>y0)&(e[:,0]<y1)&(e[:,1]>z0)&(e[:,1]<z1),2].max()
    ring=max(e[(np.hypot(e[:,0]-y,e[:,1]-z)>2.6)&(np.hypot(e[:,0]-y,e[:,1]-z)<4),2].max() for y,z in PEG)
    cor=[(q,round(float(W[np.argmin(np.hypot(yy-q[0],zz-q[1])+1e3*(N==0))]),2)) for q in((-21,78),(0,78),(21,78),(-21,49),(0,49),(21,49),(-15,5),(0,5),(15,5),(-8.6,14),(8.6,14),(-8.6,68),(8.6,68))]; print(name,cor)
    ts=(kt*np.maximum(W,0)).max()/(hy*hz) if tie is not None else 0; tf=(kt*W).sum()
    edge=e[(abs(e[:,0])>4)&(abs(e[:,0])<13.8)&(((e[:,1]>5)&(e[:,1]<26.6))|((e[:,1]>54.4)&(e[:,1]<74))),2].max()
    print(f'{name:44}{L:5.0f} | C431/4 {reg(16.5,20.5,40,46):5.0f} | other edge caps {reg(-20,-16.3,40,52.5):5.0f} | at the mounts {max(edge,ring):5.0f} | worst {e[:,2].max():5.0f} | moves {W[act[::3]].min():.2f}..{W[act[::3]].max():.2f} mm | glue pull peak {ts:.2f} MPa',flush=True)
    return W, (W[R(7.5,15.6,45,52.8)].mean()), e
