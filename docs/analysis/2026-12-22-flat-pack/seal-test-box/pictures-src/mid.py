import sys; sys.path.insert(0,'/tmp/fp2')
import inspect,numpy as np,ringgroove as R
from multiprocessing import Pool
src=inspect.getsource(R.run)
src=src.replace('lift=0.,E','lift=0.,wall=99.,E',1); a="f[:,0]+=fcx+nose"; assert a in src
src=src.replace(a,"wl=np.maximum(x[:,0]-wall,0)*k; f[:,0]+=-wl+fcx+nose",1).replace("return dict(","return x,dict(wallF=wl.sum(),",1).replace("low=x[:,1].min(),","low=x[:,1].min(),high=x[:,1].max(),",1)
ns=dict(np=np); exec(src,ns); run=ns['run']; w,t,g,ce=R.K['new']
def job(a): c,wall,lift,d=a; r=run(c,w,t,d,g,ce,lift,wall=wall); return a,r[1]
if __name__=='__main__':
    J=[(c,wl,l,d) for c in(1.95,) for l,d in((0.,0.),(.1,0.),(0.,.25)) for wl in(99.,1.68)]
    with Pool(8) as p:
        for a,r in p.imap(job,J): print(a,{k:round(float(v),2) for k,v in r.items()},flush=True)
