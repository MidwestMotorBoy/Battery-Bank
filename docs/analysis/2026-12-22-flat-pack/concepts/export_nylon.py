"""Files for a print service: the two nylon (PA12) holders of the full pack. python3 export_nylon.py outdir"""
import sys, os
import mount as MT; from coupon import stl; from flat2 import *
if __name__=='__main__':
    o=sys.argv[1]; os.makedirs(o,exist_ok=True)
    for n,m in(('top_holder_with_clips_PA12',MT.holder_nylon().rotate((180,0,0)).translate((0,0,0))),('bottom_holder_PA12',MT.mholder(False))):
        b=m.bounding_box(); m=m.translate((-(b[0]+b[3])/2,-(b[1]+b[4])/2,-b[2])); stl(f'{o}/{n}.stl',m); b=m.bounding_box(); print(n,'bodies',len(m.decompose()),'size',[round(b[i+3]-b[i],2) for i in range(3)],'%.2f g'%(m.volume()*1.01e-3),m.status())
