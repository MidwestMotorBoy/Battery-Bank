"""All port seals through the same test: print errors, ring size, port position and port height together, as built and after a drop has left the ports shifted.
Lip results come from lipgrid.py (2-D strip model). good = presses on the side of the ring all round; touch = touches everywhere, maybe only on the ring's front edge."""
import numpy as np, sys
from stack import SC
n=60000
SEAT=.1      # closed box: the board is pushed up 0.10 mm until it touches the lid, so the ports sit that much higher than drawn
def errs(sc,shift=0.,low=0.,tie='now',ring='n',seed=5):
    rng=np.random.default_rng(seed); N=lambda s,*sh: rng.normal(0,s,(n,*sh)); U=lambda a,b,*sh: rng.uniform(a,b,(n,*sh))
    m,s1,s2,sp=SC[sc]; op=(m+N(s1))[:,None,None]+N(s2,2,2); r=N(.05,2,2) if ring=='n' else U(-.15,.15,2,2); pp=N(.033/1.41,2,2)
    x=N(.02)+N(sp)+N(sp); y=N(sp)+N(sp)+N(.067)+U(-.05,.05); a=U(0,2*np.pi); d=np.stack([x+shift*np.cos(a),y+shift*np.sin(a)],-1)[:,None,:]+pp
    e=np.stack([op+r+d,op+r-d],-1); z=N(.07)[:,None]+N(.03,2)+SEAT-low      # e: extra overlap [case, port, axis, side]; z: port height
    return e,z
def lipcase(g,nom,**k):
    q=np.load('/tmp/fp2/grid_'+g+'.npz'); R,DZ,O=q['R'],q['DZ'],q['O']; e,z=errs(**k); good=np.ones(n,bool); touch=good.copy(); jam=np.zeros(n,bool)
    j=np.abs(z[:,:,None]-DZ).argmin(-1)
    for a in(0,1):
        for s in(0,1):
            o=nom[a]+e[:,:,a,s]; i=np.clip(np.round((o-O[0])/(O[1]-O[0])).astype(int),0,len(O)-1); F,C,H,D=np.moveaxis(R[a][j,i],-1,0)
            jam|=(C>=2).any(1); t=(F>=.1); touch&=t.all(1); good&=(t&(D>=.1)&(C<2)).all(1)
    return [round(100*v.mean()) for v in(good,touch&~jam,jam)]
SH=((0,0),(.15,.10),(.25,.25),(.15,.35))
if __name__=='__main__':
    P=list(SC)[0],list(SC)[1]
    for name,g,nom in(('lip as drawn','.6_1.4_80.35',(.55,.55)),('cover .15 lower, free 1.1','.6_1.1_80.2',(.55,.55)),('cover .25 lower, free 1.1','.6_1.1_80.1',(.55,.55)),('same, 0.45','.6_1.1_80.1',(.45,.45)),('same, 0.60 / 0.50','.6_1.1_80.1',(.60,.50)),('same, 0.65','.6_1.1_80.1',(.65,.65)),('cover .25 lower, free 1.25','.6_1.25_80.1',(.55,.55)),('same, 0.45','.6_1.25_80.1',(.45,.45))):
        print(f'{name:28}',*[f'| {sc[5:10]} '+' '.join('%3d/%3d/%2d'%tuple(lipcase(g,nom,sc=sc,shift=a,low=b)) for a,b in SH) for sc in P])
    print('columns: good / touches all round / jams, in %, as built, then sideways/low 0.15/0.10, 0.25/0.25, 0.15/0.35 mm')
