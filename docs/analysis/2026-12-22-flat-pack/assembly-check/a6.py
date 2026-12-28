from base import *
# lid onto the bare core; wires in place, core 0.1 low
core=dict(ht=ht,cells=CA,pcb=pcb,parts=U(*[h for n,h in hu.items() if n[:2]!='J4' and n[:2]!='J5']),ports=U(hu['J401'],hu['J501']),W=U(*WM.values()),strips=st,buttons=BT)
for k,m in core.items(): print('lid coming down',k,{d:V(m.translate((0,0,ZL-ZT-d)),lid) for d in(0,.3,.6,1,1.5,2,3,5,8)},'gap closed',round(m.translate((0,0,ZL-ZT)).min_gap(lid,3),2),flush=True)
# tilt while pressing down over the ports
for a in(1,2,3,5):
    for ax in('x','y'):
        q=lid.translate((-PX,0,-ZL)).rotate((a,0,0) if ax=='x' else (0,a,0)).translate((PX,0,ZL)); print('tilt',ax,a,{d:round((q.translate((0,0,d))^U(core['ports'],core['pcb']).translate((0,0,ZL-ZT))).volume(),1) for d in(1,2,3,4,6)},flush=True)
