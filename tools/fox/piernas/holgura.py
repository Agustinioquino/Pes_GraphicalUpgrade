import sys; sys.path.insert(0,'/home/user/Pes_GraphicalUpgrade/tools/fox/piernas'); sys.path.insert(0,'/home/user/Pes_GraphicalUpgrade/tools/fox')
import numpy as np
from exportar import assemble
from geom import closest_on_tris, vnormals, weld_index
names=sys.argv[1:] or ['socks_short','socks_middle','socks_long']
for op in 'ABC':
    V,UV,F,ys=assemble(op,'short'); N=vnormals(V,F,weld_index(V))
    nv=len(V)//2; cen=np.zeros_like(V)
    for h in (0,1):
        Vh=V[h*nv:(h+1)*nv].reshape(-1,65,3); c=Vh[:,:-1].mean(1); cen[h*nv:(h+1)*nv]=np.repeat(c,65,0)
    out=V-cen; out[:,1]=0; N=N*np.sign((N*out).sum(1))[:,None]
    for n in names:
        g=np.load('out_B/%s_geo.npz'%n); P=g['V']; P=P[(P[:,1]>0.125)&(P[:,1]<0.84)]
        t,b,d=closest_on_tris(P,V,F); cp=(V[F[t]]*b[:,:,None]).sum(1); nn=(N[F[t]]*b[:,:,None]).sum(1)
        sd=((P-cp)*nn).sum(1); bad=sd<0.0005
        h,_=np.histogram(P[bad,1],bins=[0.12,0.16,0.2,0.3,0.4,0.5,0.6,0.7])
        print(op,n,'<0.5mm: %.2f%%'%(bad.mean()*100),'min %.1f mm'%(sd.min()*1000),'por altura',h.tolist(), 'p1 %.1f p50 %.1f'%(np.percentile(sd,1)*1000,np.median(sd)*1000))
