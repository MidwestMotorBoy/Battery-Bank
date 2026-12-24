from mount import *
hb,ht=mholder(False),mholder(True);  CA=U(*fcells)
b=U(board(),*[MF.hull_points(v.reshape(-1,3)) for v in BP.values()]); rest=U(hb,ht,CA)      # the soft buttons are out
base=(b^rest).volume(); print('at rest',round(base,3))
for d in(1,2,3,3.5,4,4.5,5.5): print('lift',d,round((b.translate((d,0,0))^rest).volume(),3),end=' ')
print()
for lift in(4.5,5.5):
  for px in(XF,):
    print('lift',lift,{a:round((b.translate((-px,0,-4.3)).rotate((0,a,0)).translate((px+lift,0,4.3))^rest).volume(),2) for a in(5,15,30,45,60,90)})
# wire reach: straight distance from where each wire leaves its strip or glue to its hole, board lifted 5 mm
for k,w in FW.items():
    p=np.array(w['pts'],float); i=2 if k.startswith('TS') else 0; q=p[i:]; L=np.linalg.norm(np.diff(q,axis=0),axis=1).sum(); e=q[-1]+[5,0,0]; print(k,'free length %.1f needs %.1f spare %.1f'%(L,np.linalg.norm(e-q[0]),L-np.linalg.norm(e-q[0])))
