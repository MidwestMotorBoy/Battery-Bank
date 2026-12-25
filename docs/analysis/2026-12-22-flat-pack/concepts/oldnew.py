"""Check of the tolerance model against the box that is known to leak: today's cup, where the port's own rubber ring presses in a rigid nylon hole,
against the flat pack's soft lip. Same port, same ring spread. All mm per side.
Today's cup (hardware/mechanical/monolith_cup.py on master): hole 0.15 smaller than the ring per side; the core floats +-0.2 in the cup front to back,
the board rides on the cans; sideways the board floats, so the holes centre it and only the port spacing and the hole spacing count.
Nylon from a service: +-0.3 on the size of a hole, 0.06 sd for a printed position."""
import numpy as np
n=200000
def old(ring='n',core=.2,s1=.03,s2=.045,need=.03,sq=.15,seed=5,shift=0.):
    rng=np.random.default_rng(seed); N=lambda s,*sh: rng.normal(0,s,(n,*sh)); U=lambda a,b,*sh: rng.uniform(a,b,(n,*sh))
    r=N(.05,2,2) if ring=='n' else U(-.15,.15,2,2); b=N(s1)[:,None,None]+N(s2,2,2)
    x=U(-core,core)+N(.05)+N(.06)+N(.06)                       # core in cup, cells, rail block, hole position
    y=N(.033/1.41,2)+N(.06,2); y=y-y.mean(1,keepdims=True)     # what is left once the two holes have centred the board
    a=U(0,2*np.pi); x=x+shift*np.cos(a); y=y+(shift*np.sin(a))[:,None]          # what a drop leaves behind
    d=np.stack([np.repeat(x[:,None],2,1),y],-1); s=np.stack([sq+r+b+d,sq+r+b-d],-1)     # [case, port, axis, side]
    port=(s>need).all((2,3)); return dict(box=round(100*port.all(1).mean()),one_port=round(100*port[:,0].mean()),back_front=round(100*(s[:,:,0]>need).all((1,2)).mean()),sides=round(100*(s[:,:,1]>need).all((1,2)).mean()),worst_gap=round(float(-np.percentile(s.min((1,2,3)),50)),2))
if __name__=='__main__':
    for k,v in {'as drawn':{},'ring anywhere in its drawing limits':dict(ring='u'),'core dead centre in the cup':dict(core=0.),'any touch counts as sealed':dict(need=0.),'0.10 mm off after a drop':dict(shift=.1),'0.15 mm off':dict(shift=.15),'0.25 mm off':dict(shift=.25),'hole twice as accurate':dict(s1=.015,s2=.022)}.items(): print(f'{k:38}',old(**v))
