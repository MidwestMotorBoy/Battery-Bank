import sys; from tilt import *; from flat2 import *
wall=fsh; rimo=csU(mouth,ears2()); top=csU(rimo.offset(EDGE+25,R_).offset(-25,R_),fsh.offset(SIDE,R_)^csU(rect(-20,60,YS,99),rect(-20,60,-99,-YS)))
old=csU(fsh.offset(1.5,R_),fsh.offset(SIDE,R_)^csU(rect(-20,60,YS,99),rect(-20,60,-99,-YS)))
def case(name,d,tb,tr,ts,bo,bb,br,bs,rec=0.):
    lt,gt,tt,dy=prof(top,rimo,d); lb,gb,tbk,dyb=prof(bo,wall,d); lo=min(lt,lb)
    e=[(76.2 if not ts else 78.,lt-lo,[(tb,tr,gt,tt,dy)]+([(7.,ts,gt+rec,tt+15,dy)] if ts else [])),((FL0+bb/2) if not bs else 1.5,lb-lo,[(bb,br,gb,tbk,dyb)]+([(3.,bs,gb+rec,tbk+15,dyb)] if bs else []))]
    print(f'{name:34s}',sim(e),flush=True)
