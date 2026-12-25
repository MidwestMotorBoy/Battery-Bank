"""The snap clips: clashes, way in from below, click into the lid, and how thin the plastic round them gets."""
import mount as MT; from flat2 import *
import coupon as K
ov=lambda a,b:round((a^b).volume(),3); k=pins(); up=(0,0,ZL-ZT); H=MT.mholder(True); L=lid2(); P=lips2(); CA=U(*fcells); kk=k.translate(up)
print('bodies: clips',len(k.decompose()),'holder',len(H.decompose()),'lid',len(L.decompose()),'collars',len(P.decompose()),'| lid/collars',ov(L,P))
print('clip vs holder',ov(k,H),'lid',ov(kk,L),'collar grip',ov(kk,P),'cells',ov(k,CA),'%.2f'%k.min_gap(CA,2),'board',ov(k,MT.board()),'cup %.2f'%kk.min_gap(MT.mcup(),2),'| holder vs cells',ov(H,CA),'cup',ov(H,MT.mcup()),'| collars vs cover',ov(P,guard()))
def flex(a):      # clip with its leg bent back by a, as a shear between root and tip
    q=[]
    for s in(-1,1):
        m=pin1(s); leg=m^box(KXL[0]-1,KXL[1]+.01,*sorted((s*(PI-5),s*(PI+.1))),KZR,99); q+=[m-leg,leg.warp(lambda v,s=s:(v[0],v[1]+s*a*min(1,max(0,(v[2]-KZR)/(KZB-KZR))),v[2]))]
    return U(*q)
for a in(0,.15,.3): f=flex(a); print('way in from below, leg bent %.2f:'%a,'holder',max(ov(f.translate((0,0,-d)),H) for d in(1,3,5,7,9,11)),'carrier',max(ov(f.translate((0,0,-d)),K.carrier()) for d in(1,3,5,7,9,11)))
for a in(0,.4): f=flex(a).translate(up); print('lid off, leg bent %.2f:'%a,{d:ov(f.translate((0,0,-d)),L) for d in(.1,.5,1.,2.)})
ca=K.carrier(); print('carrier',len(ca.decompose()),'clip',ov(k,ca),'cup',ov(ca,K.t_cup()))
r=U(*[pz(kr(q,KXP,KVP,KCW),KLP,KLP+.99) for q in(-1,1)]); print('roof over the collars, missing mm3',round((r-L-keypocket()).volume(),3))
for z in(72.,76.,78.):
    s=H.slice(z)^csU(*[kr(q,KXP,(KVL[0]-3,KVP[1]+3),2.) for q in(-1,1)]); t=.7; print('holder walls under %.1f mm near the clips at z'%t,z,round((s-s.offset(-t/2,R_).offset(t/2+.02,R_)).area(),2),'mm2')
