"""How the 7 x 2 mm port ring seals when the port cover's hole gets wider (gap ce between port and cover edge), so that the ports don't hit it in a drop. python3 coverhole.py ce"""
import sys, pickle; from ringgroove import run, GR
ce=float(sys.argv[1])
for d in(0.,.3,.6):
    R=run(1.95,2.205+d,1.055+d,d,GR,ce,.22); print('ce %.2f loose %.2f port %.2f N/mm cover %.2f width %.2f lowest %.2f res %.4f'%(ce,d,R['nose'],R['cover'],R['width_nose'],R['low'],R['res']),flush=True)
