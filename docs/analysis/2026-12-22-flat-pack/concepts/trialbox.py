"""Full-size trial box: the real cup with its two rim lips and two soft dots, the lid with its port lips, the port cover and the soft pad under the cells.
Goes with dry_run_core.3mf (holders, dummy cells, pins, soft buttons). Bumpers are left out until the drop runs are done.
python3 trialbox.py OUTDIR"""
import sys,os
from coupon import *
import mount as MT
if __name__=='__main__':
    o=sys.argv[1]; os.makedirs(o,exist_ok=True); cup,rl,lid,lp,gd,pd=MT.mcup(),rimlip(False),lid2(),lips2(),guard(),MT.mpad(True); dt=MT.dots(); ov=lambda a,b:round((a^b).volume(),3)
    z=cup.bounding_box()[2]; B=lambda m:m.translate((-16,0,-z)); L=lambda m:m.translate((-16,0,-ZL)); gp=gpad(); top=gp.bounding_box()[5]; T=lambda m:m.translate((-16,0,-top)).rotate((180,0,0)); p0=pd.bounding_box()[2]
    print('as printed: cup/lip',ov(cup,rl),'lid/lips',ov(lid,lp),'lip above cup',round(rl.bounding_box()[5]-ZR,2),'cup starts z',round(z,2),'ears/lip',ov(ears(ZL),rl))
    objs=[('Cup',[('Cup, rigid',B(cup),0),('Rim lips, soft',B(rl),1),('Dots, soft',B(dt),1)],(50,70)),('Lid',[('Lid, rigid',L(lid),0),('Clip collars, soft',L(lp),1)],(100,70)),('Port cover',[('Port cover, rigid',T(gd),0),('Port cover pad, soft',T(gp),1)],(125,70)),('Pad under the cells, soft',[('Pad',pd.translate((-16,0,-p0)),1)],(155,70))]
    mf3(f'{o}/trial_box.3mf',objs)
    for n,m in(('cup_rigid',B(cup)),('cup_rim_lips_soft',B(rl)),('cup_dots_soft',B(dt)),('lid_rigid',L(lid)),('lid_clip_collars_soft',L(lp)),('port_cover_rigid',T(gd)),('port_cover_pad_soft',T(gp)),('cell_pad_soft',pd.translate((-16,0,-p0)))):
        stl(f'{o}/trial_{n}.stl',m); b=m.bounding_box(); print(n,'bodies',len(m.decompose()),'first layer',round(m.slice(.1).area(),1),'z0',round(b[2],3),[round(b[i+3]-b[i],1) for i in range(3)])
