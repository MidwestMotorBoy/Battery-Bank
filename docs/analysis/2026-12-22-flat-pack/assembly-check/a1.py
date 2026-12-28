from base import *
print('Zc0',Zc0,'Zc1',Zc1,'XB',XB,'XF',XF,'LIP',LIP,'XIN',XIN,'pegs',S.CUP_PEGS,'r18',r18,r28)
print('hb bbox',np.round(hb.bounding_box(),2),'ht',np.round(ht.bounding_box(),2))
H=[('ht',ht),('hb',hb)]
# strips laid on from outside
print('top strips down onto holder+clips',{d:V(ST.translate((0,0,d)),U(ht,K)) for d in(0,.5,1,2,4,8)})
print('bottom strips up onto holder',{d:V(SB.translate((0,0,-d)),hb) for d in(0,.5,1,2,3,4,6)})
# board on along x, with everything on it
B=U(pcb,*hu.values()); O=U(ht,hb,K)
print('board on along x',{d:(V(B.translate((d,0,0)),O),V(pcb.translate((d,0,0)),O)) for d in(0,.2,.5,1,2,3,4,6,8,12)})
for k,h in hu.items():
    m=max((V(h.translate((d,0,0)),O),d) for d in(0,.2,.5,1,2,3,4,6,8))
    if m[0]>0: print('  part',k,m)
print('board vs wires in final place at x+4 (all bent):',{k:V(pcb.translate((4,0,0)),w) for k,w in WP.items() if V(pcb.translate((4,0,0)),w)>0})
# wires: which need threading? move each wire (insulated run up to the front) away from the holder in -z, in -x
for k,w in FW.items():
    h=ht if k in('CELL1','CELL3') else hb; s=1 if h is ht else -1; m=WP[k]
    print(k,'static',V(m,h),'cells',V(m,CA),'out in z',{d:V(m.translate((0,0,s*d)),h) for d in(.5,1,2,3,5)},'out in -x',{d:V(m.translate((-d,0,0)),h) for d in(1,3,6)})
