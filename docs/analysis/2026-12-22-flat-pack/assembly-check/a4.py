from base import *
# bumpers: can they go on? the inner outline has to pass the rim, ears and lid
sl,bd=bump2(True); T=[sl,bd,back(True),face(True)]; TT=U(*T); print('top bumper bodies',[round(b.volume()) for b in TT.decompose()])
sb,bb=bump2(False); BB=U(sb,bb,back(False),face(False)); print('bottom bumper bodies',[round(b.volume()) for b in BB.decompose()]); sd=strips_side(); print('side strips bodies',[round(b.volume()) for b in sd.decompose()],'z',np.round(sd.bounding_box(),2))
gp=gpad(); box_=U(cup,lid,grd,gp)
def inner(m,z):
    s=m.slice(z).to_polygons(); return sorted([(round(CS([p]).area()),round(float(np.linalg.norm(np.diff(np.r_[p,p[:1]],axis=0),axis=1).sum()),1)) for p in s if CS([p]).area()<0])[:2], len(s)
def per(cs): return sum(float(np.linalg.norm(np.diff(np.r_[p,p[:1]],axis=0),axis=1).sum()) for p in cs.to_polygons() if len(p)>2)
mx=csU(mouth,ears2()); hullm=mx.hull()
print('outline to pass: rim+ears perimeter',round(per(mx),1),'hull',round(per(hullm),1),'cup wall perimeter',round(per(fsh),1),'hull',round(per(fsh.hull()),1))
for z in(71.5,72.5,73.5,74.5,75.5,77,79,80.5): 
    s=TT.slice(z); hol=s.hull()-s; ins=max(hol.decompose(),key=lambda c:c.area()); print('z',z,'hole perimeter',round(per(ins),1),'its hull',round(per(ins.hull()),1),'pieces',len(s.decompose()))
print('top bumper lifted off, overlap mm3',{d:V(TT.translate((0,0,d)),box_) for d in(0,.5,1,2,3,4,6,8,10)})
print('bottom bumper pulled off',{d:V(BB.translate((0,0,-d)),cup) for d in(0,.5,1,2,4,8)})
print('side strips off sideways',{d:V(sd.translate((0,d*0,0)),cup) for d in(0,)},'gap to cup',round(sd.min_gap(cup,2),3),'to bumpers',round(sd.min_gap(TT,2),3),round(sd.min_gap(BB,2),3))
print('gpad vs top bumper gap',round(gp.min_gap(TT,3),3),V(gp,TT))
