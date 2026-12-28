from base import *
# loose rings while the cover rolls down
nose=lambda q,g:rrect(PX-S.USB_RING_H/2+NOSE-g,PX+S.USB_RING_H/2-NOSE+g,q*6.5-S.USB_RING_W/2+NOSE-g,q*6.5+S.USB_RING_W/2-NOSE+g,max(.3,S.USB_RING_R-NOSE+g))
o=[]
for q in(-1,1):
    for i in range(16):
        t0,t1=np.pi*i/16,np.pi*(i+1)/16; tm=(t0+t1)/2; r=.97*np.sin(tm); o.append(pz(nose(q,.97+.05+r)-nose(q,.97+.05-r),ZC+.03-.97*np.cos(t0),ZC+.03-.97*np.cos(t1)))
R=U(*o); print('loose ring z',np.round(R.bounding_box(),2),'vs lid',V(R,lid))
px,pz_=XR-JD/2,ZLG
for a in(1,2,3,4,5,6,7,8,10,12,14):
    q=grd.translate((-px,0,-pz_)).rotate((0,a,0)).translate((px,0,pz_)); c=(q^R); up=(q.translate((0,0,.6))^cup).volume()
    b=c.bounding_box() if c.volume()>1e-3 else None
    y=(SBK[0]-px)*np.cos(np.radians(-a)); lift=(px-SBK[0])*np.sin(np.radians(a))
    print('angle',a,'ring squeezed mm3',round(c.volume(),2),'contact x',None if b is None else (round(b[0],1),round(b[3],1)),'| lip still caught if lifted .6:',round(up,2),'| cover this high at back screw',round(lift,2))
