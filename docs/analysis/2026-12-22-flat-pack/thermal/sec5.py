"""flat_mid, first 6 minutes only, for the 5-minute section picture (needs grid_flat_mid.npz)"""
import flat3d as F
F.setup('flat_mid'); P=F.P; P.DERATE,P.DERATE_HOT,P.CHG_HOT=F.S.POLICIES['d44']; P.ntc_points=F.points
P.run_case(P.get_grid(),'dis100',h_ext=10.0,verbose=False,tag='_flat_mid_std',ntc_front=F.N.SPOT,hours=0.1)
