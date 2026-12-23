from flat2 import *
ce=U(*fcells); n=U(nuts(),screws()); hb,ht=fholder(False),fholder(True); V=lambda a,b:round((a^b).volume(),3)
print('nut+screw vs cells',V(n,ce),'vs holders',V(U(nuts(),screws()),U(hb,ht)))
for g in(.05,.1,.15,.17,.2): print('gap test, cells moved toward the board by',g,V(n,ce.translate((g,0,0))))
for d in(-.5,.5): print('lower float',d,V(U(*[x for x in n.decompose() if x.bounding_box()[2]<40]).translate((0,0,d)),hb))
hu={k:M.trimesh_to_mf(None) if 0 else v for k,v in BP.items()}
print('bodies',len(hb.decompose()),len(ht.decompose()))

ho=U(hb,ht)
for g in(.0,.04,.06,.1): print('cells toward board',g,'holder overlap',V(ho,ce.translate((g,0,0))),'nut',V(n,ce.translate((g,0,0))))
for g in(.1,.25,.35): print('cells away',g,V(ho,ce.translate((-g,0,0))))
hu={k:MF.hull_points(v.reshape(-1,3)) for k,v in BP.items()}
print('screw/washer vs parts',{k:V(n,v) for k,v in hu.items() if V(n,v)>0},'closest',sorted((round(n.min_gap(v,3),2),k) for k,v in hu.items())[:4])
wm={k:U(wire(w['pts'],w['r']),wire(w['bare'],w['rb'])) for k,w in FW.items()}
print('wires',sorted((round(n.min_gap(v,3),2),k) for k,v in wm.items())[:3])
