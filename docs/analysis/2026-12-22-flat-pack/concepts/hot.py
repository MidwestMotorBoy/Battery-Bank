import numpy as np,sys
E,NU,H=1700.,.4,.5
for t in sys.argv[1:]:
    z=np.load(f'/tmp/ear/lid{t}.npz'); u,X,con,ne=z['u'],z['X'],z['con'],z['ne']; dN=np.array([[(-1,1)[i],(-1,1)[j],(-1,1)[k]] for i in(0,1) for j in(0,1) for k in(0,1)]).T/4/H; o=0
    for nm,n in zip(('cup','lid','cover'),ne):
        c=con[o:o+n]; o+=n; ue=u[(c[:,:,None]*3+np.arange(3))]; g=np.einsum('eac,ba->ecb',ue,dN); e=(g+g.transpose(0,2,1))/2; tr=np.trace(e,axis1=1,axis2=2); s=E/(1+NU)*e; s[:,range(3),range(3)]+=E*NU/((1+NU)*(1-2*NU))*tr[:,None]
        p1=np.linalg.eigvalsh(s)[:,2]; p=np.trace(s,axis1=1,axis2=2)/3; d=s.copy(); d[:,range(3),range(3)]-=p[:,None]; v=np.sqrt(1.5*(d**2).sum((1,2))); q=X[c].mean(1); print(t,nm,'vm>35 mm3',round((v>35).sum()*H**3,1),'>45',round((v>45).sum()*H**3,1)); used=np.zeros(n,bool)
        for k in range(6):
            i=np.argmax(np.where(used,-1,v)); used|=np.linalg.norm(q-q[i],axis=1)<4; print('   ',np.round(q[i],1),'vm',round(v[i],1),'tension',round(p1[i],1))
