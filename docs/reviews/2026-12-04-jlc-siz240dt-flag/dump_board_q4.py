import pcbnew, json
b=pcbnew.LoadBoard('/p/Monolith.kicad_pcb')
X0,X1,Y0,Y1=105.5,118.5,96.0,103.6
def inwin(x,y): return X0<=x<=X1 and Y0<=y<=Y1
mm=pcbnew.ToMM
out={'pads':[],'tracks':[],'zones':[],'fps':[]}
F=pcbnew.F_Cu
for fp in b.GetFootprints():
    p=fp.GetPosition()
    if inwin(mm(p.x),mm(p.y)): out['fps'].append([fp.GetReference(),mm(p.x),mm(p.y),fp.GetOrientationDegrees()])
    for pad in fp.Pads():
        if not pad.IsOnLayer(F): continue
        c=pad.GetPosition()
        if not inwin(mm(c.x),mm(c.y)): continue
        poly=pad.GetEffectivePolygon(F)
        pts=[]
        for i in range(poly.OutlineCount()):
            o=poly.Outline(i); pts.append([[mm(o.CPoint(j).x),mm(o.CPoint(j).y)] for j in range(o.PointCount())])
        out['pads'].append(dict(ref=fp.GetReference(),num=pad.GetNumber(),net=pad.GetNetname(),poly=pts))
for t in b.GetTracks():
    if t.GetLayer()!=F and not isinstance(t,pcbnew.PCB_VIA): continue
    s,e=t.GetStart(),t.GetEnd()
    if not(inwin(mm(s.x),mm(s.y)) or inwin(mm(e.x),mm(e.y))): continue
    out['tracks'].append(dict(via=isinstance(t,pcbnew.PCB_VIA),s=[mm(s.x),mm(s.y)],e=[mm(e.x),mm(e.y)],w=mm(t.GetWidth()) if not isinstance(t,pcbnew.PCB_VIA) else mm(t.GetWidth(F)),net=t.GetNetname()))
for z in b.Zones():
    if not z.IsOnLayer(F): continue
    fp_=z.GetFilledPolysList(F)
    for i in range(fp_.OutlineCount()):
        o=fp_.Outline(i); pts=[[mm(o.CPoint(j).x),mm(o.CPoint(j).y)] for j in range(o.PointCount())]
        if any(inwin(*q) for q in pts) or True:
            xs=[q[0] for q in pts]; ys=[q[1] for q in pts]
            if max(xs)<X0 or min(xs)>X1 or max(ys)<Y0 or min(ys)>Y1: continue
            holes=[[[mm(fp_.Hole(i,h).CPoint(j).x),mm(fp_.Hole(i,h).CPoint(j).y)] for j in range(fp_.Hole(i,h).PointCount())] for h in range(fp_.HoleCount(i))]
            out['zones'].append(dict(net=z.GetNetname(),pts=pts,holes=holes))
json.dump(out,open('/p/q4.json','w'))
print(len(out['pads']),len(out['tracks']),len(out['zones']),out['fps'])
