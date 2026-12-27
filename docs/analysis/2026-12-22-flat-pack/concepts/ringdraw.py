"""Outline of the 7 x 2 mm ring's cord for the page: free (round) and squeezed (from ringgroove.py). x from the bare port's side, z from the cover's underside."""
import numpy as np, re, inspect, ringgroove as R
src=inspect.getsource(R.run); src=src.replace('return dict(','return x,X,idx,dict(',1); ns=dict(np=np); exec(src,ns)
w,t,g,ce=R.K['new']; c=1.95; x,X,idx,_=ns['run'](c,w,t,0.,g,ce,0.)
b=np.concatenate([idx[:-1,0],idx[-1,:-1],idx[:0:-1,-1],idx[0,:0:-1]]); r=c/2
FREE=X[b]; SQ=x[b]; ZLOOSE=r*(1+2**.5)-w      # where the round cord rests on the slope, touching the port
area=lambda p:abs(np.sum(p[:,0]*np.roll(p[:,1],-1)-p[:,1]*np.roll(p[:,0],-1)))/2
if __name__=='__main__': print(area(FREE),area(SQ),SQ.min(0),SQ.max(0),ZLOOSE)
