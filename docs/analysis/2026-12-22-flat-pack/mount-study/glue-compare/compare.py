import sys
from bend import *
scr=np.any([ann(y,z) for y,z in PEG],0); A=padS.sum()*hy*hz
if sys.argv[1]=='0': print('pad area mm2',A)
E_=dict(ep=lambda th:3000*1.3*A/th, si=lambda th,Ec=6.:Ec*A/th)
C=[('four screws',dict(two=scr)),('buttons only',dict(k=190,wall=(0,)*4)),('buttons + 2 dots (chosen)',dict(k=190,wall=(0,)*4,mid=(250,.2))),
('hard glue (epoxy/CA) on the 4 pads',dict(tie=E_['ep'](.15),on=(0,)*4)),('hard glue + dots',dict(tie=E_['ep'](.15),on=(0,)*4,mid=(250,.2))),
('soft silicone 0.3 mm on the 4 pads',dict(tie=E_['si'](.3),on=(0,)*4)),('soft silicone + dots',dict(tie=E_['si'](.3),on=(0,)*4,mid=(250,.2))),('silicone + buttons + dots',dict(tie=E_['si'](.3),k=190,wall=(0,)*4,mid=(250,.2))),('four screws + dots',None)]
for i,(n,k) in enumerate(C):
    if k is None or i%4!=int(sys.argv[1]): continue
    for L in(330,-330): go(n,L,**k)
