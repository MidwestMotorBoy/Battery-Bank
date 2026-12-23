"""How far off-centre the ports can sit in the lid's soft openings, and what that does to the seal. Lengths mm, spreads +-3 sigma, slack = uniform.
before: core loose in the cup, lid loose on its screws. after: ports set in a jig on two pins of the holder, the lid's soft sockets sit on the same two pins."""
import numpy as np
rng=np.random.default_rng(3); n=300_000; g=lambda s,*sh: rng.normal(0,s/3,(n,*sh)); u=lambda s,*sh: rng.uniform(-s,s,(n,*sh))
def place(how,err):     # offset of both ports together, per axis (x, y)
    if how=='assumed until now': return g(.10,2)
    if how=='as drawn until now, nothing centres it': return u(.4,2)+u(.2,2)+np.stack([g(.10),u(.30)],-1)+g(err,2)
    if how=='pins only, no jig': return np.stack([g(.10),u(.30)],-1)+g(err,2)+g(.10,2)
    return u(.08,2)+g(err,2)+g(.10,2)      # play of the jig on the metal shells, lid and jig printed differently, sockets not quite central
def run(how,err,lo,s0=.60,hi=.95):
    r=g(.15,2,2)+g(err,2,2); d=g(.07,2,2)+g(err*.35,2,2)     # ring and opening size; port-to-port difference
    d=d+place(how,err)[:,None,:]; s=np.stack([s0+r+d,s0+r-d],-1); return 100*((s>lo)&(s<hi)).all((1,2,3)).mean(), np.percentile(np.abs(d).max((1,2)),[50,95])
rows={'free':[],'jig':[],'aged':[]}
for err in(.10,.15,.25,.35):
    for how in('assumed until now','as drawn until now, nothing centres it','pins only, no jig','jig + pins'):
        a,q=run(how,err,.10); b,_=run(how,err,.25); print(f'print +-{err:.2f}  {how:40} new {a:5.1f} %  aged {b:5.1f} %  off-centre typical {q[0]:.2f}, 1 in 20 above {q[1]:.2f}')
        if err>.1:
            if how.startswith('as drawn'): rows['free'].append(round(a))
            if how=='jig + pins': rows['jig'].append(round(a,1)); rows['aged'].append(round(b,1))
open('mc_rows.txt','w').write('\n'.join(k+'='+','.join(map(str,v)) for k,v in rows.items()))
