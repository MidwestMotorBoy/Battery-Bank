"""Solver replay (.npz) -> compact JSON for the drop replay page. Display axes: x along the pack (ports to the right), y up from the floor, z across."""
import numpy as np, json, base64, zlib, sys
b64=lambda a:base64.b64encode(zlib.compress(np.ascontiguousarray(a).tobytes(),9)).decode()
def pack(out,name,parts,tri,times,pos,strain,strain_first,hist,events,perm=(2,0,1),sign=(1,1,1)):
    """parts [(name, tri start, tri count)], tri (T,3), pos (F,N,3) mm in pack axes, strain (F,Nb) microstrain for board nodes strain_first.."""
    P=pos[...,list(perm)]*np.array(sign); lo=P[0].min(0); hi=P[0].max(0); P=P-np.array([(lo[0]+hi[0])/2,0,(lo[2]+hi[2])/2])
    ref=np.round(P[0]*200).astype(np.int16); d=np.round((P-P[0])*500).clip(-32767,32767).astype(np.int16)     # 5 um and 2 um steps
    dd=np.diff(d,axis=0,prepend=d[:1]*0).astype(np.int16)
    planes=dd.transpose(0,2,1)                                                                                # frame, axis, node: compresses far better
    row=lambda o:json.dumps(o,separators=(',',':'))
    recs=[dict(k='head',name=name,parts=parts,n=int(P.shape[1]),t=[round(float(x),4) for x in times],strain0=int(strain_first),ns=int(strain.shape[1])),dict(k='hist',**{a:[round(float(x),4) for x in v] for a,v in hist.items()}),dict(k='events',list=events),dict(k='tri',d=b64(tri.astype(np.uint16 if P.shape[1]<65536 else np.uint32)),w=2 if P.shape[1]<65536 else 4),dict(k='ref',d=b64(ref.T))]
    recs+=[dict(k='frame',i=i,d=b64(planes[i]),s=b64(np.round(strain[i]/25).clip(0,255).astype(np.uint8))) for i in range(len(P))]
    open(out,'w').write('[\n'+',\n'.join(map(row,recs))+'\n]\n')
