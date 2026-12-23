"""Can the lid's own soft lips pull a loose board to the middle? Force of the lip on the ring against overlap (lipbend.py), no cover on."""
import numpy as np
from multiprocessing import Pool
from lipbend import lip
def f(o): x,z,F,G=lip(.6,1.4,o,None,dz=.10); return F
O=[.10,.20,.30,.40,.50,.60,.70,.80,.90,1.0,1.1]
if __name__=='__main__':
    with Pool(4) as p: F=np.array(p.map(f,O))
    print('overlap',O); print('N/mm   ',np.round(F,3))
    # ports: ring 10.35 x 4.57 with round ends. net pull per lid (two ports) when the board is off by d along x or y
    a=np.linspace(0,2*np.pi,721)[:-1]; r=4.57/2; L=10.35-4.57
    for d in(.05,.1,.2,.3,.4):
        P=lambda o: np.interp(o,O,F)
        fx=2*(L*(P(.6+d)-P(.6-d)) + np.sum(P(.6+d*np.cos(a))*np.cos(a))*r*(a[1]-a[0])); fy=2*np.sum(P(.6+d*np.cos(a))*np.cos(a))*r*(a[1]-a[0])
        print(f'off by {d:.2f} mm: pull back to centre {fx:.2f} N front-back, {fy:.2f} N side to side')
