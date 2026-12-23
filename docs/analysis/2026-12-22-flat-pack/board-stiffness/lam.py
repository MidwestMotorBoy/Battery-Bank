import numpy as np
from scipy.ndimage import uniform_filter
z=np.load('cov.npz'); R=int(z['R']); L=['F.Cu','In1.Cu','In2.Cu','In3.Cu','In4.Cu','B.Cu']
def lam(Ef,Ec,p=1.,win=2.,nf=.15,nc=.34):
    tc=[.07,.0175,.0175,.0175,.0175,.07]; td=[.2,.3,.39,.3,.2]; st=[]
    for i,l in enumerate(L):
        c=uniform_filter(z[l][::4,::4].astype(np.float32),size=int(win*R/4)); st.append((tc[i],c))
        if i<5: st.append((td[i],None))
    m=np.ones_like(st[0][1],bool); m[:8]=m[-8:]=False; m[:,:8]=m[:,-8:]=False
    A=B=D=0.; h=sum(t for t,_ in st); zb=-h/2
    for t,c in st:
        Q=Ef/(1-nf**2) if c is None else (c**p)*Ec/(1-nc**2)+(1-c**p)*3000./(1-.35**2)      # gaps filled with resin (or mask)
        z0,z1=zb,zb+t; A=A+Q*t; B=B+Q*(z1**2-z0**2)/2; D=D+Q*(z1**3-z0**3)/3; zb=z1
    De=D-B*B/A; return h,De[m]
if __name__=='__main__':
    D0=22000*1.6**3/12/(1-.15**2); D1=22000*1.6**3/12/(1-.28**2)
    print('uniform 22 GPa, 1.6 mm: D',round(D0),'(nu .28:',round(D1),')')
    for Ef,Ec,p in((18000,70000,1.5),(20000,85000,1.3),(22000,100000,1.),(24000,117000,1.)):
        h,D=lam(Ef,Ec,p); print(f'FR4 {Ef/1e3:.0f} GPa, copper {Ec/1e3:.0f}, p {p}: h {h:.2f} D mean {D.mean():.0f} (harmonic {1/np.mean(1/D):.0f}), 10-90 % {np.percentile(D,10):.0f}-{np.percentile(D,90):.0f} N mm; equals E {12*D.mean()*(1-.15**2)/1.6**3/1000:.0f} GPa at 1.6 mm; D/D0 {D.mean()/D0:.2f}')
