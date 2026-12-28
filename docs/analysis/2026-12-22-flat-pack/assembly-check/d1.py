from base import *
D=MT.dots(); B=BT; up=(0,0,ZL-ZT)
print('buttons vs dots sweeping in',{h:V(B.translate((0,0,float(h)+.1)),D) for h in(28,30,31,32,33,34,35,36,37,38,40)}, 'side room',round(px_(B.project().hull() if 0 else circ(8.6,49,2.2),XF,XIN).min_gap(D,3),2),round(px_(circ(-8.6,49,2.2),XF,XIN).min_gap(D,3),2))
print('dots vs inductors',{n:V(D,hu[n]) for n in('L401','L501')},'others',sorted((round(D.min_gap(h,4),2),n) for n,h in hu.items() if n not in('L401','L501'))[:2],'dots attached to cup: bodies',len(U(cup,D).decompose()),V(cup,D))
n=MT.holder_nylon(); print('nylon holder bodies',len(n.decompose()),'vs cells',V(n,CA),'vs lid',V(n.translate(up),lid),'cup',V(n.translate(up),cup),'genus',n.genus(),'g PA12',round(n.volume()*1.01e-3,2)); q=n.slice(75.); print('leg free of the holder at z 75/77:',[len(n.slice(z).decompose()) for z in(73,75,77,78.5)])
w=U(WM['CELL1'],WM['CELL3']).translate(up)
for d in(-.3,-.2,.2,.3,.6,1.): print('top wires moved out by',d,V(WM['CELL3'].translate((0,d,ZL-ZT)),lid),V(WM['CELL1'].translate((0,-d,ZL-ZT)),lid))
print('lid thin spots round the wire slots: slot to port opening',round(14.55-(6.5+S.USB_RING_W/2+OW),2))
