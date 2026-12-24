"""Sol que llega a la PIEL debajo del pelo, la barba y las cejas: cuenta del JUEGO contra la vista previa (mapa de 0.35 mm).
  hoy    = PESCharShadowCore: 16 lecturas del atlas (1.17 mm), cada texel tapado o libre, sesgo de 1.3 a 5.3 mm (w309 = 1.5)
  nueva  = las mismas 16 lecturas, pero donde lo primero que ve el sol es pelo se usa el mapa de 4 capas (t63): exp(-pelos cruzados)
  probar_sombra_piel.py carpeta_codigo_vista hair_high.fmdl hair_parts_bsm.ftex"""
import os,sys,math,numpy as np,numba
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from probar_sombra_pelo import capas,B4
@numba.njit(cache=True)
def atlas(q,hw,F,px,W):                                  # como la pasada de sombras: cinta sin ensanchar, un texel vale si su centro cae adentro
    z0=np.full((W,W),-1e9)
    for i in range(len(F)):
        a=F[i,0]; b=F[i,1]; ax=q[a,0]/px+W/2-0.5; ay=q[a,1]/px+W/2-0.5; ex=(q[b,0]-q[a,0])/px; ey=(q[b,1]-q[a,1])/px; L2=ex*ex+ey*ey; r=max(hw[a],hw[b])/px
        if L2<1e-12: continue
        for y in range(int(math.ceil(min(ay,ay+ey)-r)),int(math.floor(max(ay,ay+ey)+r))+1):
            for x in range(int(math.ceil(min(ax,ax+ex)-r)),int(math.floor(max(ax,ax+ex)+r))+1):
                if x<0 or y<0 or x>=W or y>=W: continue
                t=((x-ax)*ex+(y-ay)*ey)/L2
                if t<0 or t>1: continue
                d=abs((x-ax)*ey-(y-ay)*ex)/math.sqrt(L2)
                if d>(hw[a]+(hw[b]-hw[a])*t)/px: continue
                z=q[a,2]+(q[b,2]-q[a,2])*t
                if z>z0[y,x]: z0[y,x]=z
    return z0
@numba.njit(cache=True)
def leer(q,nl,g,z0,O,PD,px,B,modo,mar,k_,semilla):
    np.random.seed(semilla); W=z0.shape[0]; W2=W//2; o=np.zeros(len(q)); nb=len(B)-1
    for i in range(len(q)):
        ang=np.random.random()*6.2831853; cs=math.cos(ang); sn=math.sin(ang); zP=q[i,2]
        bias=1.5*0.00176*(0.5+1.5*(1-min(max(nl[i],0),1))); bS=0.0; bN=0
        for j in range(8):
            ox=PD[2*j,0]*cs-PD[2*j,1]*sn; oy=PD[2*j,0]*sn+PD[2*j,1]*cs; x=int(math.floor((q[i,0]+ox*0.03)/px+W/2)); y=int(math.floor((q[i,1]+oy*0.03)/px+W/2))
            z=z0[min(max(y,0),W-1),min(max(x,0),W-1)]; pl=min(max((g[i,0]*ox+g[i,1]*oy)*0.03,-0.12),0.12)
            if z>-1e8 and z-bias>zP+pl: bS+=z; bN+=1
        dB=max(bS/bN-zP,0) if bN else 0.0
        if modo==0 and bN==0: o[i]=1; continue
        r=min(max(0.002+0.012*dB,0.0025),0.03); s=0.0
        for j in range(16):
            ox=PD[j,0]*cs-PD[j,1]*sn; oy=PD[j,0]*sn+PD[j,1]*cs; gx=(q[i,0]+ox*r)/px+W/2; gy=(q[i,1]+oy*r)/px+W/2; x=min(max(int(math.floor(gx)),0),W-1); y=min(max(int(math.floor(gy)),0),W-1); zR=zP+min(max((g[i,0]*ox+g[i,1]*oy)*r,-0.12),0.12)
            if modo==0: s+=0.0 if (z0[y,x]>-1e8 and z0[y,x]-bias>zR) else 1.0
            else:
                X=x>>1; Y=y>>1; f=max(z0[2*Y,2*X],z0[2*Y,2*X+1],z0[2*Y+1,2*X],z0[2*Y+1,2*X+1])
                if f<-1e8: s+=1.0; continue
                d=max(f-zR-mar,0.0); c=0.0
                for m in range(nb): c+=O[m,Y,X]*min(max((d-B[m])/(B[m+1]-B[m]),0.0),1.0)
                s+=math.exp(-k_*c)
        v=s/16
        if modo==0: v=v+(1-v)*(1-min(max((dB-0.004)/0.016,0),1)**2*(3-2*min(max((dB-0.004)/0.016,0),1)))*(1-min(max((nl[i]-0.05)/0.25,0),1)**2*(3-2*min(max((nl[i]-0.05)/0.25,0),1)))
        o[i]=v
    return o
if __name__=='__main__':
    import emular_juego as EJ, pelo_luz_mov as PL
    PD=np.array([[-0.613,0.617],[0.170,-0.040],[-0.299,0.791],[0.645,0.493],[-0.651,0.718],[0.421,0.027],[-0.817,-0.271],[-0.705,-0.668],[0.977,-0.108],[0.063,-0.966],[0.507,-0.856],[0.402,0.744],[-0.329,-0.115],[-0.051,0.358],[0.743,-0.415],[-0.290,-0.640]])
    M=EJ.leer_modelo(); P=M['P']; hw=M['hw'].astype(np.float64); F=M['F']; C=M['C']; pel=C[:,2]>60.5; F=F[~pel[F[:,0]]]
    niz=lambda v:v/np.linalg.norm(v,axis=-1,keepdims=True)
    raiz=np.setdiff1d(F[:,0],F[:,1]); nr=niz(P[raiz]-np.array([0,1.70,0.0]))
    from scipy.spatial import cKDTree                                  # normal de la piel: plano por las 40 raices vecinas
    _,v=cKDTree(P[raiz]).query(P[raiz],40,workers=-1); X=P[raiz][v]; X=X-X.mean(1,keepdims=True); N=np.linalg.eigh(np.einsum('nki,nkj->nij',X,X))[1][:,:,0]; N*=np.sign((N*nr).sum(1))[:,None]
    S=P[raiz]-0.0002*N; y,zz=P[raiz][:,1],P[raiz][:,2]
    zona=np.where(y>1.755,'cabeza',np.where((y<1.70)&(zz>0.02),'barba','resto'))
    for nm,az,el in(('foto (35, 24)',35,24),('costado (80, 30)',80,30),('mediodia (10, 65)',10,65),('atras (150, 22)',150,22)):
        az,el=np.radians([az,el]); L=np.array([np.sin(az)*np.cos(el),np.sin(el),np.cos(az)*np.cos(el)]); R=PL.ejes(L); q=((P-PL.C0)@R.T).astype(np.float64); s=((S-PL.C0)@R.T).astype(np.float64); nl=N@L
        n3=N@R.T; g=np.clip(-n3[:,:2]/np.maximum(n3[:,2:],0.05),-4,4); g0=np.zeros_like(g)                      # pendiente del plano de la piel (profundidad por metro)
        ref=np.exp(-PL.opacidad(P[F],hw[F],np.ones(F.shape,bool),L)(S,True)); px=1.171875e-3; W=int(0.42/px)//2*2
        zA=atlas(q,hw,F,px,W); z2=np.full((W//2,W//2),-1e9); O=capas(q,hw,F,2*px,W//2,B4,z2).astype(np.float64)
        print(nm)
        for t in('cabeza','barba','resto'):
            k=(zona==t)&(nl>0.1)
            if k.sum()<200: continue
            r=ref[k]; print('  %-7s %6d puntos | vista previa %.3f'%(t,k.sum(),r.mean()),end='')
            for tag,gg,modo in(('hoy',g0,0),('hoy + plano',g,0),('nueva',g0,1),('nueva + plano',g,1)):
                a=leer(s[k],nl[k],gg[k],zA,O,PD,px,B4,modo,0.0005,1.0,1); print(' | %s %.3f, error %.3f'%(tag,a.mean(),np.abs(a-r).mean()),end='')
            print()
