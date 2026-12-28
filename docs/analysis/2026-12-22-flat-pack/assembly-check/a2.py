from base import *
# soldering iron access: chisel tip 1.6 mm wide at the joint, 10 mm long cone to 5 mm, then 12 mm grip body from 25 mm on
def iron(p,d,L=60):
    d=np.array(d)/np.linalg.norm(d); a=np.degrees(np.arctan2(np.hypot(d[0],d[1]),d[2])); b=np.degrees(np.arctan2(d[1],d[0]))
    c=U(MF.cylinder(12,.6,2.6,24).translate((0,0,.5)),MF.cylinder(14,2.6,3.2,24).translate((0,0,12.4)),MF.cylinder(40,6,6,24).translate((0,0,26)))
    return c.rotate((0,a,0)).rotate((0,0,b)).translate(p)
H=U(ht,hb,K); O=U(*hu.values())
bt=BT
for k,w in FW.items():
    y,z=w['hole']; p=(XF+.4,y,z); own=U(*[WM[j] for j in WM if j!=k]); res=[]
    for el in(0,20,40,60):
        for az in range(0,360,30) if el else (0,):
            e=np.radians(el);q=np.radians(az); d=(np.cos(e),np.sin(e)*np.cos(q),np.sin(e)*np.sin(q)); I=iron(p,d)
            if (I^U(pcb,H,O)).volume()>.02: continue
            gb=I.min_gap(bt,6); gw=I.min_gap(own,6); gh=I.min_gap(H,6)
            res.append((round(min(gb,gh,gw*1.),2),el,az,round(gb,2),round(gw,2),round(gh,2)))
    res.sort(reverse=True); near=sorted((round(M.cylx(y,z,1.0,XF,XF+.6).min_gap(h,6),2),n) for n,h in hu.items())[:3]
    print(k,'free directions',len(res),'best (min,elev,az,button,wire,holder)',res[:2],'| nearest parts',near,'| hole to button head',round(min(np.hypot(y-a,z-b) for a,b in S.CUP_PEGS)-MT.CAPR,2),flush=True)
