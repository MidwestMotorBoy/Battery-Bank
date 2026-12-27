"""Tolerance stack of the port seal: every item between the port and the lid's funnel, their combined spread, and the ring's limit from ringgroove.py (2-D squeeze of a greased 50A cord).
'old' = own ring + 8 x 1.5 mm under the cover of 5c4ebb7, 'now' = the same rings under the stiffer cover, 'new' = 7 x 2 mm in the bare port's groove under the stiffer cover.
d = how much looser than drawn one spot of the funnel is (mm per side, + = looser). A spot seals while the ring still presses with 0.10 N per mm of its length. That is about 0.25 MPa, against 0.03 MPa for an IP65 water jet.
Item sizes are the ones in stack.py: owners' figures for Bambu H2 printers, the connector's drawing, the board maker's outline tolerance. Nothing here is measured on Logan's parts except the groove."""
import numpy as np, pickle
from stack import SC
n=100000; NEED=.10; P=(('stock','H3C, stock settings'),('tuned','H3C, tuned with one test print'))
r=pickle.load(open(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'ring_grid.pkl'),'rb'))      # (ring, cord, d, how far cover and lid have opened, N/mm on the port, N/mm on the cover)
# The rings push the cover up and the lid down. Opening at the rings per N of one port, average and at the worst spot (coverfe2.py, 30 N per port): new cover 0.19 and 0.28 mm, cover of 5c4ebb7 1.36 and 2.3 mm.
SOFT=dict(stiff=(.19/30,.28/30),weak=(1.36/30,2.3/30)); LEN=dict(new=27.,now=30.)      # LEN: length of the ring's contact round one port, mm
def table(k,c,j): D=sorted({x[2] for x in r}); H=sorted({x[3] for x in r if x[0]==k and x[1]==c}); return np.array(D),np.array(H),np.array([[[x[j] for x in r if x[0]==k and x[1]==c and x[2]==d and x[3]==h][0] for d in D] for h in H],float)
def at(k,c,j,d,h): D,H,T=table(k,c,j); return np.interp(h,H,[np.interp(d,D,t) for t in T])
def opening(k,cover,c=None):      # where ring force and cover stiffness balance, with the funnel as drawn: average, worst spot
    c=c or sorted({x[1] for x in r if x[0]==k})[1]; h=.1
    for _ in range(200): h=.7*h+.3*SOFT[cover][0]*LEN[k]*at(k,c,5,0.,h)
    return h,h*SOFT[cover][1]/SOFT[cover][0]
def curve(k,cover):
    cs=sorted({x[1] for x in r if x[0]==k}); lim=[]; h=opening(k,cover)[1]
    for c in cs:
        dd=np.linspace(-.4,.95,541); hh=min(h,.3) if c!=cs[1] else h; F=np.array([at(k,c,4,x,hh) for x in dd]); lim.append(dd[np.nonzero(F>=NEED)[0].max()])
    if h>.3: m=lim[1]; e=.05; lim=[m-e,m,m+e]      # thin and thick cord were only run up to 0.3 mm of opening
    return cs,lim
G={'new':curve('new','stiff'),'now':curve('now','stiff'),'old':curve('now','weak')}
def limit(k,c): return np.interp(c,*G[k])
def items(k,sc):     # name, sd, worst case; mm per side. x: front to back, y: along the board's edge
    m,s1,s2,sp=SC[sc]; rs,rw=(.05,.15) if k!='new' else (.03,.075)
    return dict(opening=((s1**2+s2**2)**.5,3*(s1**2+s2**2)**.5),part=(rs,rw),cover=((.05**2+.04**2)**.5,.19),place_x=((.02**2+2*sp**2)**.5,3*(.02**2+2*sp**2)**.5),place_y=((2*sp**2+.067**2+.05**2/3)**.5,.13*1.5+.05+3*2**.5*sp),conn=(.033/1.41,.05))
def mc(k,sc,shift=0.,seed=5):
    g=np.random.default_rng(seed); N=lambda s,*sh: g.normal(0,s,(n,*sh)); m,s1,s2,sp=SC[sc]; op=m+N(s1)[:,None,None]+N(s2,2,2); q=N(.05 if k!='new' else .03,2,2)
    x=N(.02)+N(sp)+N(sp); y=N(sp)+N(sp)+N(.067)+g.uniform(-.05,.05,n); a=g.uniform(0,2*np.pi,n); p=np.stack([x+shift*np.cos(a),y+shift*np.sin(a)],-1)[:,None,:]+N(.033/1.41,2,2); h=N(.05)[:,None,None]+N(.04,2)[:,:,None]
    d=np.stack([-op-q-p+h,-op-q+p+h],-1); c0={'now':1.46,'old':1.46,'new':1.95}[k]; c=c0+g.uniform(-.08,.08,(n,1)); L=limit(k,c)[:,None,None]; return d,L-d       # looseness and what is left before that spot leaks
if __name__=='__main__':
    for k in G: print(k,'limit, thin / nominal / thick cord',np.round(G[k][1],2))
    print({(k,c):np.round(opening(k,c),2).tolist() for k,c in(('new','stiff'),('now','stiff'),('now','weak'))},'mm opening, average and worst spot')
    for k in('old','now','new'):
        for s,sc in P:
            I=items(k,sc); ry=sum(I[i][0]**2 for i in('opening','part','cover','place_y','conn'))**.5; wc=sum(I[i][1] for i in('opening','part','cover','place_y','conn')); print(k,s,{i:(round(a,3),round(b,2)) for i,(a,b) in I.items()},'sd of one spot (y) %.3f, worst case %.2f, mean %.2f'%(ry,wc,-SC[sc][0]))
            for sh in(0,.15,.25,.35,.5):
                d,left=mc(k,sc,sh); w=d.max((1,2,3)); ok=(left>0).all((1,2,3)); l=left.min((1,2,3)); print('   shift %.2f loosest spot median %.2f, 95 %% under %.2f, 99 %% under %.2f | both seal %.1f %% | left median %.2f, 5 %% %.2f'%(sh,np.median(w),*np.percentile(w,[95,99]),100*ok.mean(),np.median(l),np.percentile(l,5)))
