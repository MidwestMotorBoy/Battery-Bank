from base import *
F=U(ht,pcb,CA,*hu.values(),*WM.values()); F.num_tri()
for q in(1,-1):
    # an 8 mm wide, 5 mm thick fingertip coming from the front, right under the clip's head
    for w,x0 in((8,22.6),(8,24),(6,22.6),(4,21)):
        for yc in(22.75,23.5,24.5,26):
            f=box(x0,50,*sorted((q*(yc-w/2),q*(yc+w/2))),64.5,69.6); v=(f^F).volume()
            if v<.01: print('side',q,'free: width',w,'from x',x0,'centre y',yc); break
        else: print('side',q,'width',w,'x0',x0,'blocked, least',round(v,1))
# top wire ends, PACK wire room in front once in the cup
for k in('PACK−','PACK+'): b=WM[k].bounding_box(); print(k,'front of the bend x %.2f, wall at %.2f'%(b[3],XIN))
# strips: free weld area beside the solder joints
for k in('PACK−','1N','PACK+','4P','CELL1','CELL3','CELL2'): p=FW[k]['pts'][0]; print(k,'joint at',np.round(p,1),'nearest cell centre y',min(YC,key=lambda y:abs(y-p[1])))
