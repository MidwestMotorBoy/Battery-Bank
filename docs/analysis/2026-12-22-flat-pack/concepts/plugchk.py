"""PLUG=1 python3 plugchk.py : the soft plugs and the clips without a tongue: clashes, way in, walls round them"""
import sys, mount as MT; from flat2 import *
V=lambda a,b:round((a^b).volume(),3)
if __name__=='__main__':
    assert PLUG; up=(0,0,ZL-ZT); H=MT.holder_petg(); L=lid2(); P=plugs(); K=pins(); C=U(*fcells); cup=MT.mcup()
    print('bodies holder/lid/clips/plugs',[len(x.decompose()) for x in(H,L,K,P)],'mm3 plug',round(P.volume()/2,1),'section',round(plugsec(1).area(),1))
    print('plug vs holder',V(P,H),'clips',V(P,K),'cells',V(P,C),'%.2f'%P.min_gap(C,3),'board',V(P,MT.board()),'%.2f'%P.min_gap(MT.board(),3),'lid',V(P.translate(up),L),'cup %.2f'%P.translate(up).min_gap(cup,3))
    print('plug in from above',{d:V(P.translate((0,0,d)),H) for d in(.5,1.,3.,5.)},'lid on from above',{d:V(P.translate(up),L.translate((0,0,d))) for d in(.3,.8,1.5)},'clip in lid',V(K.translate(up),L),'clip in holder',V(K,H),'holder/lid',V(H.translate(up),L),'holder/cup',V(H.translate(up),cup))
    print('lid roof over the plugs, missing mm3',round((U(*[pz(plugsec(q,.6),KLP,KLP+.99) for q in(-1,1)])-L-keypocket()).volume(),2))
    for n,b,zz in(('holder',H,(74.5,75.5,77.,78.2)),('lid',L,(ZL+.3,80.))):
        for z in zz:
            s=b.slice(z)^csU(*[plugsec(q,2.2) for q in(1,)]); t=.8; w=s-s.offset(-t/2,R_).offset(t/2+.02,R_); print(n,z,'under 0.8 mm:',[([round(float(x),1) for x in e.bounds()],round(e.area(),2)) for e in w.decompose() if e.area()>.1])
