# how hard the ridges press: cell 21.35 +-.15, bore and ridge printed with +-.12 (3 sigma .2), cell pushed to the far side of its bore
import numpy as np; r=np.random.default_rng(1); n=200000
R=10.675+r.normal(0,.0375,n); bore=11.0+r.normal(0,.06,n); tip=10.25+r.normal(0,.06,n); pl=bore-R; th=np.arcsin((11.375-5)/10.3)
gap=tip-(R-pl*np.cos(th)) ; cr=-gap
w=np.where(cr>0,.1+1.15*cr,0); F=w*2*60
print('angle',np.degrees(th),'pressed in mm',np.percentile(cr,[.1,5,50,95,99.9]).round(3),'touching %',(cr>0).mean()*100,'N per ridge',np.percentile(F,[5,50,95,99.9]).round(0),'slide-in force of a cell, 5 ridges and the far wall, N',np.percentile(F*5*2*.25,[5,50,95]).round(0))
