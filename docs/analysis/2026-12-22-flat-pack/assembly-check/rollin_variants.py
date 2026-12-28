from rollin import *
import rollin as c2
from multiprocessing import Pool
c2.A=(0,.25,.5,1,1.5,2,2.5,3,4,6)
T=[('bh.2 taper.4',dict(bh=.2,bt=.4,tch=.3,jg=.2,sx=.4,st=.1)),('bh.3 taper.5',dict(bh=.3,bt=.5,tch=.3,jg=.2,sx=.4,st=.1)),('bh.3 taper.6',dict(bh=.3,bt=.6,tch=.3,jg=.2,sx=.4,st=.1)),('bh.6',dict(bh=.6,tch=.3,jg=.2,sx=.4,st=.1)),('bh.3 t.5, .15 high',dict(bh=.3,bt=.5,h=.15,tch=.3,jg=.2,sx=.4,st=.1)),('back .4',dict(bh=.3,bt=.5,rear=.4,tch=.3,jg=.2,sx=.4,st=.1)),('tongue .4',dict(bh=.3,bt=.5,tch=.45,jg=.2,sx=.4,st=.1)),('jg.1',dict(bh=.3,bt=.5,tch=.3,jg=.1,sx=.4,st=.1))]
def go(t): return t[0],curve(**t[1])
if __name__=='__main__':
    print(c2.A)
    with Pool(4) as p:
        for r in p.imap(go,T): print(*r,flush=True)
