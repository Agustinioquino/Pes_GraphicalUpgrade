"""Cuantos pelos cruza el sol hasta cada pelo: mapa de opacidad del JUEGO (pes_hairdom_ps / pes_hairdom.hlsli) contra la vista previa (0.35 mm).
  probar_sombra_pelo.py carpeta_codigo_vista hair_high.fmdl hair_parts_bsm.ftex"""
import os,sys,numpy as np,numba,math
sys.argv=[sys.argv[0]]+sys.argv[1:]; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
B4=np.array([0,2,6,14,40.])*1e-3                      # capas de pes_hairdom (m)
@numba.njit(fastmath=True,cache=True)
def capas(q,hw,F,px,W,B,z0):
    nb=len(B)-1; O=np.zeros((nb,W,W),np.float32)
    for ps in range(2):
        for i in range(len(F)):
            a=F[i,0]; b=F[i,1]; ex=(q[b,0]-q[a,0])/px; ey=(q[b,1]-q[a,1])/px; L=math.hypot(ex,ey); n=int(L*2)+1
            for k in range(n):
                f=(k+0.5)/n; x=int(math.floor(q[a,0]/px+ex*f+W/2)); y=int(math.floor(q[a,1]/px+ey*f+W/2))
                if x<0 or y<0 or x>=W or y>=W: continue
                z=q[a,2]+(q[b,2]-q[a,2])*f
                if ps==0:
                    if z>z0[y,x]: z0[y,x]=z
                else:
                    d=z0[y,x]-z; j=0
                    if d>B[nb]: continue
                    while j<nb-1 and d>=B[j+1]: j+=1
                    O[j,y,x]+=2*(hw[a]+(hw[b]-hw[a])*f)*L/n/px
    return O
@numba.njit(fastmath=True,cache=True)
def leer(q,O,z0,px,W,B,mar,blin):
    nb=len(B)-1; o=np.zeros(len(q),np.float32)
    for i in range(len(q)):
        gx=q[i,0]/px+W/2-0.5; gy=q[i,1]/px+W/2-0.5; x=int(math.floor(gx)); y=int(math.floor(gy)); u=gx-x; v=gy-y
        if x<1 or y<1 or x>=W-2 or y>=W-2: continue
        cx=int(math.floor(gx+0.5)); cy=int(math.floor(gy+0.5)); s=0.0
        for k in range(4):
            X=x+(k&1); Y=y+(k>>1); w=(u if k&1 else 1-u)*(v if k>>1 else 1-v); z=z0[Y,X] if blin else z0[cy,cx]
            if z<-1e8: continue
            d=max(z-q[i,2]-mar,0.0)
            for j in range(nb): s+=w*O[j,Y,X]*min(max((d-B[j])/(B[j+1]-B[j]),0.0),1.0)
        o[i]=s
    return o
if __name__=='__main__':
    import emular_juego as EJ, pelo_luz_mov as PL
    M=EJ.leer_modelo(); P=M['P']; hw=M['hw']; F=M['F']; C=M['C']; pel=C[:,2]>60.5; F=F[~pel[F[:,0]]]; nz=lambda v:np.asarray(v,float)/np.linalg.norm(v)
    cab=(P[:,1]>1.74)&~pel
    LU=dict(foto=(np.sin(np.radians(35))*np.cos(np.radians(24)),np.sin(np.radians(24)),np.cos(np.radians(35))*np.cos(np.radians(24))),atras=(np.sin(np.radians(150))*np.cos(np.radians(22)),np.sin(np.radians(22)),np.cos(np.radians(150))*np.cos(np.radians(22))),mediodia=(0.2,0.95,0.2))
    B12=np.array([0,.5,1,1.5,2.2,3,4,5.5,7.5,10,14,22,40.])*1e-3
    for nm,L in LU.items():
        L=nz(L); R=PL.ejes(L); q=(P-PL.C0)@R.T; ref=PL.opacidad(P[F],hw[F],np.ones(F.shape,bool),L)(P)
        print(nm,'vista previa n p25/50/75',np.percentile(ref[cab],[25,50,75]).round(2))
        for tag,px,B,mar,bl in(('juego hoy 2.34 mm, 4 capas',2.34e-3,B4,2e-3,False),('igual, borde interpolado, margen 1 mm',2.34e-3,B4,1e-3,True),('caja propia 0.41 mm, 4 capas',0.41e-3,B4,1e-3,True),('caja propia 0.41 mm, 12 capas',0.41e-3,B12,1e-3,True),('caja propia 0.55 mm, 8 capas',0.55e-3,B12[[0,1,2,4,6,8,10,11,12]],1e-3,True)):
            W=int(0.42/px); z0=np.full((W,W),-1e9,np.float64); O=capas(q,hw,F,px,W,B,z0); n=leer(q,O,z0,px,W,B,mar,bl)
            a=np.exp(-0.9*ref[cab]); b=np.exp(-0.9*n[cab]); print('   %-40s n p50 %.2f | luz que queda: media %.3f (vista previa %.3f), error medio por pelo %.3f, corr %.2f'%(tag,np.median(n[cab]),b.mean(),a.mean(),np.abs(a-b).mean(),np.corrcoef(a,b)[0,1]),flush=True)
