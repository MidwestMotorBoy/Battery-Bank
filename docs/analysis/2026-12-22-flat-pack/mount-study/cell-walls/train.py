"""Rough 2D check of the four cells on a narrow-side drop: round cells, a cup that stops on its bumper, wedge fingers in the valleys. Compare only.
Units N, mm, ms, kg*... : mass in g -> F[N]=m[g]*a[mm/ms2]*1e0 (1 g*mm/ms^2 = 1 N)."""
import numpy as np, sys
R=10.925
def run(pitch=22.35,fing=None,dt=5e-5,T=2.0,v0=4.43,kb=2.0,kc=60.,mu=.0,strip=(8.,.12,900.),cl=.4,dbg=0):
    # y down = toward the floor (+). cells 0..3, 3 is next to the floor side wall. cup: y,mass 110 g incl. bumper, holders, board
    yc=np.array([-1.5,-.5,.5,1.5])*pitch; xc=np.zeros(4); vy=np.full(4,v0); vx=np.zeros(4); m=75.
    Y,V,M=0.,v0,110.
    F=[] if not fing else [dict(i=i,x=0.,y=0.,vx=0.,vy=v0,s=(1 if i!=1 else -1)) for i in range(3)]     # outer pairs: finger in front (+x), middle pair: at the back (-x)
    gmin=np.full(3,9.); pcc=np.zeros(3); pf=np.zeros(3); psup=np.zeros(3); cpk=0.; fl=0.; ax=np.zeros(4); peakg=np.zeros(4); n=int(T/dt); ps=np.zeros(3); sc=np.zeros(3)
    for k in range(n):
        fx=np.zeros(4); fy=np.zeros(4); FY=0.
        # floor on bumper: soft then stiff, 60 % loss on the way back
        s=Y; f=(kb*s+.35*max(s-1.2,0)*4) if s>0 else 0.; f=f*1e3*(1. if V>0 else .4) if s>0 else 0.; FY-=f; fl=max(fl,f)
        # last cell on the cup's side wall, first cell on the other side
        d=(yc[3]-1.5*pitch-Y)-cl
        if d>0: q=6e3*d; fy[3]-=q; FY+=q; cpk=max(cpk,q)
        d=-(yc[0]+1.5*pitch-Y)-cl
        if d>0: q=6e3*d; fy[0]+=q; FY-=q
        for i in range(4):     # cup back wall and front ribs in x
            d=abs(xc[i])-cl
            if d>0: fx[i]-=np.sign(xc[i])*8e3*d
        for i in range(3):
            dx,dy=xc[i+1]-xc[i],yc[i+1]-yc[i]; L=(dx*dx+dy*dy)**.5; g=L-2*R; gmin[i]=min(gmin[i],g); n_=(dx/L,dy/L)
            if g<0: q=-g*kc*1e3; pcc[i]=max(pcc[i],q); fx[i]-=q*n_[0]; fy[i]-=q*n_[1]; fx[i+1]+=q*n_[0]; fy[i+1]+=q*n_[1]
            if strip:         # the short strips of the holders: stiffness kN/mm, start at this can gap below the start, yield N
                c=(pitch-2*R-g)-2*strip[1]
                if c>0: q=min(strip[0]*1e3*c,strip[2]); ps[i]=max(ps[i],q); sc[i]=max(sc[i],c); fy[i]-=q; fy[i+1]+=q
        for w in F:
            i,s=w['i'],w['s']; Fx=Fy=0.; dc,c0,kf,slack,ks,fy_=fing['d'],fing['c'],fing['k'],fing['slack'],fing['ks'],fing['y']
            for j,sg in((i,-1),(i+1,1)):      # radial approach of the can to the finger's flank, contact at depth dc from the centre line
                nx,ny=s*dc/R,-sg*(1-(dc/R)**2)**.5      # from can centre to the finger
                a=((xc[j]-w['x'])*nx+(yc[j]-(sg*pitch/2+(i-1)*pitch)-w['y'])*ny)-c0
                if a>0: q=min(kf*1e3*a,fy_); pf[i]=max(pf[i],q); fx[j]-=q*nx; fy[j]-=q*ny; Fx+=q*nx; Fy+=q*ny
            b=s*w['x']-slack
            if b>0: q=ks*1e3*b; psup[i]=max(psup[i],q); Fx-=s*q
            w['vx']+=Fx/2.*dt*1; w['vy']+=Fy/2.*dt; w['x']+=w['vx']*dt; w['y']+=w['vy']*dt
        ay=fy/m; vy+=ay*dt; vx+=fx/m*dt; yc+=vy*dt; xc+=vx*dt; V+=FY/M*dt; Y+=V*dt
        peakg=np.maximum(peakg,np.abs(ay)*1e3/9.81)
    return dict(gap=gmin.round(2),cans_kN=(pcc/1e3).round(1),finger_kN=(pf/1e3).round(1),support_kN=(psup/1e3).round(1),strips_N=ps.round(),floor=round(fl/1e3,1),sink=None,g=peakg.round())
if __name__=='__main__':
    print('as dropped (strips only)',run())
