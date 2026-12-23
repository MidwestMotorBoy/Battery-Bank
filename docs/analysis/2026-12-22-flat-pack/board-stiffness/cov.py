import re,numpy as np,sys
from PIL import Image,ImageDraw
F='/home/user/Battery-Bank/hardware/Production/Monolith.kicad_pcb'; s=open(F).read()
def tok(s):
    st=[];cur=[]
    for m in re.finditer(r'"((?:[^"\\]|\\.)*)"|([()])|([^\s()"]+)',s):
        if m[2]=='(': st.append(cur);cur=[]
        elif m[2]==')': x=cur;cur=st.pop();cur.append(x)
        else: cur.append(m[1] if m[1] is not None else m[3])
    return cur[0]
T=tok(s); get=lambda n,k:[c for c in n if isinstance(c,list) and c and c[0]==k]; f=lambda a:[float(q) for q in a]
edge=[]; 
for g in T:
    if isinstance(g,list) and g and g[0] in('gr_line','gr_arc','gr_rect','gr_poly') and get(g,'layer') and get(g,'layer')[0][1]=='Edge.Cuts': edge+= [f(c[1:3]) for k in('start','end') for c in get(g,k)]
E=np.array(edge); print('edge',E.min(0),E.max(0)); x0,y0=E.min(0)-1; W,H=E.max(0)+1-(x0,y0); R=20    # px per mm
L=['F.Cu','In1.Cu','In2.Cu','In3.Cu','In4.Cu','B.Cu']; im={l:Image.new('L',(int(W*R),int(H*R))) for l in L}; dr={l:ImageDraw.Draw(im[l]) for l in L}; P=lambda p:((p[0]-x0)*R,(p[1]-y0)*R)
nz=0
for z in get(T,'zone'):
    for fp in get(z,'filled_polygon'):
        l=get(fp,'layer')[0][1]
        if l in dr: dr[l].polygon([P(f(q[1:3])) for q in get(fp,'pts')[0][1:] if q[0]=='xy'],fill=255); nz+=1
for t in get(T,'segment')+get(T,'arc'):
    l=get(t,'layer')[0][1]
    if l in dr:
        w=float(get(t,'width')[0][1])*R; a,b=P(f(get(t,'start')[0][1:3])),P(f(get(t,'end')[0][1:3])); dr[l].line([a,b],fill=255,width=max(1,round(w)))
for fpn in get(T,'footprint'):
    at=f(get(fpn,'at')[0][1:]); r=np.radians(at[2] if len(at)>2 else 0)
    for p in get(fpn,'pad'):
        pa=f(get(p,'at')[0][1:]); sz=f(get(p,'size')[0][1:3]); c=(at[0]+pa[0]*np.cos(r)+pa[1]*np.sin(r),at[1]-pa[0]*np.sin(r)+pa[1]*np.cos(r)); q=np.radians(pa[2] if len(pa)>2 else 0)
        cs=[(c[0]+dx*np.cos(q)+dy*np.sin(q),c[1]-dx*np.sin(q)+dy*np.cos(q)) for dx,dy in((-sz[0]/2,-sz[1]/2),(sz[0]/2,-sz[1]/2),(sz[0]/2,sz[1]/2),(-sz[0]/2,sz[1]/2))]
        for l in get(p,'layers')[0][1:]:
            for k in(L if l=='*.Cu' else ['F.Cu','B.Cu'] if l=='F&B.Cu' else [l]):
                if k in dr: dr[k].polygon([P(a) for a in cs],fill=255)
A={l:np.asarray(im[l],np.float32)/255 for l in L}; yy,xx=np.mgrid[0:A['F.Cu'].shape[0],0:A['F.Cu'].shape[1]]; X=xx/R+x0; Y=yy/R+y0
print('zones',nz); np.savez_compressed('cov.npz',x0=x0,y0=y0,R=R,**{l:(A[l]>.5) for l in L})
ins=(X>E.min(0)[0])&(X<E.max(0)[0])&(Y>E.min(0)[1])&(Y<E.max(0)[1])
for l in L: print(l,'copper %.0f %%'%(100*A[l][ins].mean()))
