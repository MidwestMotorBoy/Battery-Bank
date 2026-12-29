"""Print files for the soft outer parts: top bumper, bottom bumper, two side strips (TPU 95A). The cushions in front of the board and on the back are drawn as real honeycomb
(tunnels along x, one line of 0.45 mm per wall) with the same plastic share as the drop model's FBT, FBB and HC. python3 bumpers.py OUTDIR"""
import sys,os
from coupon import *
W=.45     # one line of the 0.4 mm nozzle
def lattice(D,y0,y1,z0,z1):     # flat-top hexagons in (y,z), flat to flat D, wall W; returns the holes
    s=D/3**.5; px=1.5*s; h=[]; r=(D-W)/3**.5
    for i in range(int((y1-y0)/px)+3):
        for j in range(int((z1-z0)/D)+3):
            y=y0+(i-1)*px; z=z0+(j-1)*D+(D/2 if i%2 else 0); h.append(CS([[(y+r*math.cos(math.radians(60*k)),z+r*math.sin(math.radians(60*k))) for k in range(6)]]))
    return csU(*h)
GY=dict(sparse_infill_density='30%',sparse_infill_pattern='gyroid',wall_loops='2',top_shell_layers='2',bottom_shell_layers='2'); SO=dict(sparse_infill_density='100%',wall_loops='2')
X0,X1=-30.,60.
ex=lambda c:MF.extrude(c,X1-X0).rotate((90,0,90)).translate((X0,0,0))      # (y,z) section, pulled along x
def honey(m,D,strips):      # strips: closing walls at 'lo' and/or 'hi' z. The slab closes the other side. The crush strength goes with (W/D)^3, so the cells stay small: D 4.3 to 5 mm
    m.num_tri(); pr=m.rotate((0,0,-90)).rotate((-90,0,0)).project(); q=pr.bounds(); V=m.volume()      # outline seen along x, as (y,z)
    core=rect(-99,99,q[1]+(W if 'lo' in strips else -1),q[3]-(W if 'hi' in strips else -1)); r=m-ex(core^lattice(D,q[0],q[2],q[1],q[3])); r.num_tri()
    d=[x for x in r.decompose() if x.volume()>.5]; return (MF.compose(d) if len(d)>1 else d[0]),r.volume()/V,len(d)
HB={(True,'back'):(4.8,('lo',)),(True,'face'):(5.2,('lo','hi')),(False,'back'):(4.8,('hi',)),(False,'face'):(4.6,('hi',))}
if __name__=='__main__':
    o=sys.argv[1]; os.makedirs(o,exist_ok=True); objs=[]; P=[]
    for top,nm in((True,'Top bumper'),(False,'Bottom bumper')):
        s,b=bump2(top); bk,v1,n1=honey(back(top),*HB[top,'back']); fc,v2,n2=honey(face(top),*HB[top,'face'])
        al=U(s,b,bk,fc); al.num_tri(); print(nm,'back share %.3f (model %.2f) pieces %d | front share %.3f (model %.2f) pieces %d'%(v1,FBT if top else FBB,n1,v2,HC,n2),'whole: bodies',[round(x.volume(),1) for x in al.decompose()])
        q=al.bounding_box(); T=(lambda m,z=q[5]:m.translate((-16,0,-z)).rotate((180,0,0))) if top else (lambda m,z=q[2]:m.translate((-16,0,-z)))
        solid=U(b,bk,fc)-s; objs.append((nm,[(nm+', slab, 30 % gyroid',T(s),1,GY),(nm+', bands and cushions, solid',T(solid),1,SO)],(50 if top else 110,70))); P+=[(nm.split()[0].lower()+'_bumper_slab',T(s)),(nm.split()[0].lower()+'_bumper_bands',T(solid))]
        print('  grams about %.1f slab, %.1f rest'%(s.volume()*.36e-3,solid.volume()*1.2e-3))
    st=strips_side(); L=[]
    for i,m in enumerate(sorted(st.decompose(),key=lambda m:m.bounding_box()[1])):
        c=m.bounding_box(); m=m.translate((-(c[0]+c[3])/2,-(c[1]+c[4])/2,-c[2])); m=m.rotate((0,0,-90 if i else 90)); objs.append((f'Side strip {"AB"[i]}',[(f'Side strip {"AB"[i]}, 30 % gyroid',m,1,GY)],(180,50+35*i))); P.append((f'side_strip_{"ab"[i]}',m)); print('strip',[round(m.bounding_box()[k+3]-m.bounding_box()[k],1) for k in range(3)],'first layer',round(m.slice(.1).area(),1))
    mf3(f'{o}/bumpers.3mf',objs)
    for n,m in P: stl(f'{o}/{n}.stl',m); b=m.bounding_box(); print(n,'bodies',len(m.decompose()),'z0',round(b[2],2),'size',[round(b[i+3]-b[i],1) for i in range(3)])
