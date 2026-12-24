import sys,io,contextlib
from bendr import *
Rd,E=4.,65.
def dome(name,L,pre,Rd=4.,E=65.,**kw):   # pre: squeeze before the drop (negative = gap); two domes, Hertz, dynamic TPU
    w=.3
    for i in range(7):
        c=max(w+pre,1e-3); k=2*4/3*E*Rd**.5*c**.5
        with contextlib.redirect_stdout(io.StringIO()) as b: W,w2,e=go(name,L,k=190,wall=(0,)*4,mid=(k,-pre),**kw)
        if abs(w2-w)<.004: break
        w=.5*(w+w2) if i else w2
    print(b.getvalue().splitlines()[-1][:190],'| dot force each %.0f N, squeeze %.2f'%(k*c/2,c),flush=True)
P=[(.1,),(-.2,),(.35,),(-.35,)]
dome('dome R4 pre %.2f'%P[int(sys.argv[1])][0],330,P[int(sys.argv[1])][0])
