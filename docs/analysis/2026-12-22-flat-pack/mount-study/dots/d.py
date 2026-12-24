import sys,io,contextlib
from bendr import *
def dome(name,pre,wall,Rd=4.,E=65.,F=330,lin=None,k=190):
    w=.3
    if lin: go(name,F,k=k,wall=(wall,)*4,mid=lin); return
    for i in range(6):
        c=max(w+pre,1e-3); km=2*4/3*E*Rd**.5*c**.5
        with contextlib.redirect_stdout(io.StringIO()) as b: W,w2,e=go(name,F,k=k,wall=(wall,)*4,mid=(km,-pre))
        if abs(w2-w)<.006: break
        w=.5*(w+w2) if i else w2
    print(b.getvalue().splitlines()[-1][:200].replace(' | glue pull peak 0.00 MPa',''),'| dot each %.0f N, squeeze %.2f'%(km*c/2,c),flush=True)
J=[lambda:dome('now, core centred',0,.15,lin=(250,.2)),lambda:dome('now, core forward .3',0,.45,lin=(250,-.1)),
lambda:dome('dome +.1, centred',.1,.15),lambda:dome('dome +.1, forward .3',.4,.45),lambda:dome('dome short .2, forward',.2,.45),lambda:dome('dome long .2, forward',.6,.45),
lambda:dome('R6 dome +.1, forward',.4,.45,Rd=6.),lambda:dome('now short .2, forward',0,.45,lin=(250,.1))]
i=int(sys.argv[1]); J[i](); J[i+4]()
