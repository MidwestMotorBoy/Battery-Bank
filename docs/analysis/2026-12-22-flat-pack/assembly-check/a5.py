from base import *
print('clip pushed DOWN by the lid: overlap with holder / cells / board+parts',{d:(V(K.translate((0,0,-d)),ht),V(K.translate((0,0,-d)),CA),V(K.translate((0,0,-d)),U(pcb,*hu.values()))) for d in(.1,.3,.5,1,2,4,8)})
print('clip with 21.35 cells',{d:V(K.translate((0,0,-d)),U(*[pz(circ(x,y,CNOM),Zc0,Zc1) for x,y in FC])) for d in(.3,1,2,4,8)})
print('clip out sideways: play',{d:V(K.translate((0,d,0)),ht) for d in(.05,.1,.2)})
# buttons on along x
P=U(*hu.values()); W=U(*WM.values())
for i,(y,z) in enumerate(S.CUP_PEGS):
    b=MT.button(y,z); c=max((V(b.translate((d,0,0)),P),d) for d in(0,.5,1,2,3,5,8)); w=max((V(b.translate((d,0,0)),W),d) for d in(0,.5,1,2,3,5,8)); hh=max((V(b.translate((d,0,0)),U(ht,hb)),d) for d in(0,.5,1,1.5,2,3)); print('button',(y,z),'parts',c,'wires',w,'holder (barb squeezes)',hh,'board',max(V(b.translate((d,0,0)),pcb) for d in(0,.5,1,1.5,2)), 'finger/tool: tallest part within 5 mm', sorted(((round(float(h.bounding_box()[3])-XF,1),n) for n,h in hu.items() if h.min_gap(px_(circ(y,z,2.2),XF,XF+.2),5)<3 and h.bounding_box()[3]>XF),reverse=True)[:3])
