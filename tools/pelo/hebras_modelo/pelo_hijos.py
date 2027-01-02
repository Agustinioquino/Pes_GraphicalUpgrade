# (21/12 mg7osx, Agustin 17:30 local: "cuantos pelos individuales se mueven, faltan pelos no? como que faltan hebras")
# PELOS HIJOS: se simulan 36760 hebras (cintas de 0.31 mm = ~4 pelos) y se dibujan NH pelos por hebra (3 -> ~110 mil; una cabeza real
# tiene ~100 mil). Cada hijo nace en el cuero entre su hebra y dos vecinas del MISMO mechon y se mueve con la mezcla de las tres, asi no
# cruza de un mechon a otro.
# FINOS Y GRUESOS (Agustin 17:33 local: "pelos finos y gruesos mezcla"): el ancho de la hebra se reparte entre sus hijos en partes
# desiguales (MEZCLA = cuanto varian; 0 = todos iguales). La suma queda igual: misma cobertura, misma sombra, mismo peso de luz.
# Un pelo grueso lleva mas melanina en el camino de la luz (absorcion ~ diametro) y sale apenas mas oscuro; el fino, apenas mas claro.
import os, numpy as np, numba
from scipy.spatial import cKDTree
# (21/12 noche, v36, Agustin: "centrate en el aspecto visual ... se puede mejorar?") comparado con sus fotos de Messi:
#   - casi todas las hebras tenian una esquina de mas de 30 grados entre tramos: ahora se suavizan antes de armar los hijos (SUAVE pasadas) y se
#     dibujan con curva (curvar);
#   - los hijos copiaban la curva de la hebra (grupos de tres iguales): onda propia mas grande con dos ritmos y largo propio (LARGOV);
#   - todos brillaban igual, como una cinta: cada pelo tiene su inclinacion (INCL), su tono (TONOV) y su brillo (BRILLOV).
SUAVE=int(os.environ.get('SUAVE','4')); LARGOV=float(os.environ.get('LARGOV','0.30')); ONDA=float(os.environ.get('ONDA','0.9'))*1e-3
INCL=float(os.environ.get('INCL','0.16')); TONOV=float(os.environ.get('TONOV','0.25')); BRILLOV=float(os.environ.get('BRILLOV','0.5'))
ANCHOMAX=float(os.environ.get('ANCHOMAX','360'))*1e-6                         # habia hebras de 0.65 mm: en el borde de la frente se veian como un peine negro
REMOLINO=np.array([-0.0061,1.7846,-0.0045])                            # centro del remolino de Messi (m, espacio de la cabeza)
PARADAS=float(os.environ.get('PARADAS','0.08'))
PATILLA_Y=float(os.environ.get('PATILLA_Y','1.688'))                  # altura donde la patilla ya casi no tiene pelo (m)
FILAS=float(os.environ.get('FILAS','3.0'))*1e-3; NUCA_Y=float(os.environ.get('NUCA_Y','1.640'))
MECHON=float(os.environ.get('MECHON','2.3'))*1e-3
GRISP=float(os.environ.get('GRISP','0.30')); AZULP=float(os.environ.get('AZULP','0.6'))                               # las fotos: el claro del pelo es marron apagado (R/B ~1.1), el modelo daba naranja (1.7)
JUNTA=float(os.environ.get('JUNTA','0.4'))                               # 0 = los pelos quedan repartidos parejo hasta la punta, 1 = terminan juntos
@numba.njit(parallel=True, cache=True)
def suavizar(X,nn,n_it):
    """saca las esquinas de cada hebra: raiz, primer tramo y punta quedan en su lugar"""
    Y=X.copy(); M=X.shape[1]
    for i in numba.prange(len(X)):
        m=nn[i]; t=np.empty((M,3),np.float32)
        for _ in range(n_it):
            for j in range(1,m-1):
                q=0.25 if j==1 else 0.5
                for k in range(3): t[j,k]=Y[i,j,k]+q*(0.5*(Y[i,j-1,k]+Y[i,j+1,k])-Y[i,j,k])
            for j in range(1,m-1):
                for k in range(3): Y[i,j,k]=t[j,k]
        for j in range(m,M):
            for k in range(3): Y[i,j,k]=Y[i,m-1,k]
    return Y
@numba.njit(parallel=True, cache=True)
def _mover(X,P,A,B,w,frac,nn,dr,dr2,d0,fa,ll,junta,dt):
    n=len(P); M=X.shape[1]; Y=np.empty((n,M,3),np.float32)
    for i in numba.prange(n):
        p=P[i]; a=A[i]; b=B[i]; np_=max(nn[p]-1,1); na=max(nn[a]-1,1); nb=max(nn[b]-1,1)
        for j in range(M):
            f=frac[p,j]*ll[i]; up=f*np_; jp=min(int(up),np_-1); tp=up-jp; ua=f*na; ja=min(int(ua),na-1); ta=ua-ja; ub=f*nb; jb=min(int(ub),nb-1); tb=ub-jb
            s=f*(0.6+0.4*np.sin(4.0*f+fa[i])); s2=f*np.sin(7.0*f+1.7*fa[i]); g=1-junta*f; wa=w[i,1]*g; wb=w[i,2]*g; wp=1-wa-wb          # hacia la punta los hermanos se juntan (mechoncitos)
            for k in range(3):
                Y[i,j,k]=wp*(X[p,jp,k]*(1-tp)+X[p,jp+1,k]*tp)+wa*(X[a,ja,k]*(1-ta)+X[a,ja+1,k]*ta)+wb*(X[b,jb,k]*(1-tb)+X[b,jb+1,k]*tb)+s*dr[i,k]+s2*dr2[i,k]+(1-frac[p,j])*d0[i,k]+dt[i,k]
    return Y
def curvar(a):
    """agrega el punto del medio de cada tramo sobre una curva suave (Catmull-Rom): a [N,M,...] -> [N,2M-1,...]"""
    p=np.concatenate([2*a[:,:1]-a[:,1:2],a,2*a[:,-1:]-a[:,-2:-1]],1); o=np.empty((a.shape[0],2*a.shape[1]-1)+a.shape[2:],a.dtype)
    o[:,0::2]=a; o[:,1::2]=(-p[:,:-3]+9*p[:,1:-2]+9*p[:,2:-1]-p[:,3:])/16; return o
def medios(a):
    """lo mismo en linea recta (color y ancho)"""
    o=np.empty((a.shape[0],2*a.shape[1]-1)+a.shape[2:],a.dtype); o[:,0::2]=a; o[:,1::2]=(a[:,:-1]+a[:,1:])/2; return o
def apagar(SA):
    """melanina con el tono apagado de las fotos"""
    SA=SA.copy(); SA[...,2]=SA[...,2]*(1-AZULP)+SA[...,1]*1.15*AZULP; return SA+(SA@np.array([0.2126,0.7152,0.0722],np.float32)[...,None]-SA)*GRISP
class Hijos:
    def __init__(s,X0,nn,cid,HW,VAL,nh=3,nor=None,seed=7,mezcla=float(os.environ.get('MEZCLA','0.6'))):
        Ns,M,_=X0.shape; g=np.random.default_rng(seed); s.nh=nh; root=X0[:,0]; L=np.linalg.norm(np.diff(X0,axis=1),axis=-1).sum(1)
        E=np.c_[root,cid[:,None]*10.0]; _,ii=cKDTree(E).query(E,k=7,workers=-1)
        same=(cid[np.minimum(ii,Ns-1)]==cid[:,None])&(nn[ii]>=3)&(np.abs(L[ii]-L[:,None])<0.35*L[:,None]); ii=np.where(same,ii,np.arange(Ns)[:,None])
        P=np.repeat(np.arange(Ns),nh); k=np.tile(np.arange(nh),Ns); n=len(P); A=ii[P,1+g.integers(0,3,n)]; B=ii[P,4+g.integers(0,3,n)]
        w=g.dirichlet((2.2,1,1),n); w[k==0]=(1.0,0,0); s.P,s.A,s.B,s.w=P,A,B,w.astype(np.float32)          # el primer hijo es la hebra simulada
        s.frac=np.clip(np.arange(M)[None]/np.maximum(nn[:,None]-1,1),0,1).astype(np.float32); s.nn=nn.astype(np.int64); s.M=M
        # onda propia chica (0 en la raiz, hasta ~0.6 mm en la punta): cada pelo se separa un poco de sus hermanos, igual en todos los cuadros
        am=ONDA*np.clip(L[P]/0.03,0.2,1.2)[:,None]; s.dir=(g.normal(size=(n,3))*np.where(k>0,0.6,0.25)[:,None]*am).astype(np.float32); s.dir2=(g.normal(size=(n,3))*0.3*am).astype(np.float32)
        # raices repartidas: 1 de cada 20 hebras nacia en el mismo punto que otras 8 o mas (se veia un manojo saliendo de un poro)
        d8=cKDTree(root).query(root,k=9,workers=-1)[0][:,8]; r0=g.normal(size=(n,3)); 
        if nor is not None: r0-=nor[P]*(r0*nor[P]).sum(1,keepdims=True)
        # borde del nacimiento (frente, sienes): las raices vecinas quedan todas de un lado. Ahi el pelo real es mas fino y ralo; aca nacia un peine negro parejo
        gr=np.unique((root/1.5e-3).round(),axis=0)*1.5e-3; dn,ni=cKDTree(gr).query(root,k=25,workers=-1); bo=np.linalg.norm(gr[ni].mean(1)-root,axis=1)/np.maximum(dn[:,-1],1e-5)      # contra una grilla pareja de 1.5 mm: un mechon apretado no cuenta 88 veces
        s.borde=np.clip((bo-0.22)/0.22,0,1).astype(np.float32); eb=s.borde[P]
        # y habia mechones enteros (hasta 88 hebras) que nacian en 1 mm: se abren a ~3 mm sobre el cuero, hacia adentro del pelo y a lo largo del borde
        nc=cid.max()+1; ct=np.bincount(cid,minlength=nc)+1e-9; mc=np.stack([np.bincount(cid,root[:,k_],nc)/ct for k_ in range(3)],1); sd=np.sqrt(np.bincount(cid,((root-mc[cid])**2).sum(1),nc)/ct/2)
        ab=np.sqrt(np.clip(MECHON**2-sd[cid]**2,0,None)); r1=g.normal(size=(Ns,3)); ad=gr[ni].mean(1)-root; ad/=np.maximum(np.linalg.norm(ad,axis=1,keepdims=True),1e-9)
        if nor is not None: r1-=nor*(r1*nor).sum(1,keepdims=True)
        pr=(r1*ad).sum(1,keepdims=True); r1+=ad*(np.abs(pr)-pr)*np.clip(s.borde*3,0,1)[:,None]
        s.d0=(r0*(0.2e-3+0.6*np.clip(1.4e-3-d8,0,None)[P]+0.2e-3*eb)[:,None]+(r1*ab[:,None])[P]).astype(np.float32)
        # coronilla: todos los pelos salen para afuera del remolino y en el centro se veia el cuero pintado de negro. Algunos nacen mas cerca del centro
        if nor is not None:
            hc_=REMOLINO-root; dh=np.linalg.norm(hc_,axis=1); mv=(g.random(n)*np.clip((0.016-dh)/0.006,0,1)[P])[:,None]*hc_[P]; mv-=nor[P]*(mv*nor[P]).sum(1,keepdims=True); s.d0+=mv.astype(np.float32)
        # puntas paradas: en las fotos el contorno no es liso, salen puntas de 1 a 5 mm del peinado
        pa=(k>0)&(g.random(n)<PARADAS)
        if nor is not None: s.dir+=(nor[P]*(pa*g.uniform(1.0,5.0,n)*1e-3*np.clip(L[P]/0.03,0.3,1.0))[:,None]).astype(np.float32)
        s.ll=np.where(k>0,1-LARGOV*g.random(n)**1.5,1.0).astype(np.float32)
        # (Agustin 19:53 local: "mas mejoras") nuca y costados: las hebras nacen en hileras (vienen de las tarjetas del juego) y, como miden casi lo
        # mismo, las puntas tambien quedaban en hileras: de atras se veian franjas horizontales cada ~6 mm, con cualquier luz. Cada pelo se corre a lo
        # largo de su caida (FILAS mm, sobre el cuero) y los cortos varian mas de largo.
        fl=X0[np.arange(Ns),np.maximum(nn-1,0)]-root
        if nor is not None: fl-=nor*(fl*nor).sum(1,keepdims=True)
        fl/=np.maximum(np.linalg.norm(fl,axis=1,keepdims=True),1e-9); corto=np.clip((0.035-L)/0.015,0,1)[P]
        la=np.cross(nor,fl) if nor is not None else np.zeros_like(fl); bd=root[bo>0.33]; de=cKDTree(bd).query(root,workers=-1)[0] if len(bd) else np.full(Ns,1.0)      # cerca del borde del pelo no se corren (saldrian a la piel)
        s.dt=((fl[P]*g.normal(size=(n,1))+la[P]*g.normal(size=(n,1)))*(FILAS*np.minimum(1,L[P]/0.010)*(0.3+0.7*corto)*np.clip(de[P]/(2.5*FILAS)-0.2,0,1))[:,None]).astype(np.float32)
        s.ll*=(1-0.25*corto*g.random(n)).astype(np.float32)
        # nuca: el nacimiento terminaba en una punta en V de ~2 cm; en las fotos baja parejo y se pierde de a poco (pelos mas cortos, finos y ralos)
        un=np.clip((root[:,1]-NUCA_Y)/0.016,0,1); un=np.where(root[:,2]<0.02,un*un*(3-2*un),1.0)[P]; s.ll*=(0.5+0.5*un).astype(np.float32); s.nuca=((0.4+0.6*un)*(g.random(n)<0.08+0.92*un)).astype(np.float32)
        # patillas: delante de la oreja el pelo se pierde de a poco hacia abajo (fotos 2026)
        upa=np.clip((root[:,1]-PATILLA_Y)/0.040,0,1); upa=(1-(1-upa*upa*(3-2*upa))*np.clip((root[:,2]-0.045)/0.015,0,1)*(np.abs(root[:,0])>0.055))[P]; s.ll*=(1-0.6*(1-upa)*g.random(n)).astype(np.float32); s.nuca*=((0.45+0.55*upa)*(g.random(n)<0.45+0.55*upa)).astype(np.float32)
        s.fa=g.uniform(0,6.28,n).astype(np.float32)
        r=np.exp(g.normal(0,mezcla,(Ns,nh))) if nh>1 else np.ones((Ns,1)); r/=r.sum(1,keepdims=True); s.parte=r.ravel().astype(np.float32)          # suma 1 por hebra
        u_=np.clip((s.frac-0.7)/0.3,0,1); s.HW=(np.minimum(HW,ANCHOMAX/2)*(1-0.6*u_)*np.clip(0.55+3*s.frac,0,1))[P]*(s.parte*(1-0.5*eb)*np.where((eb>0.3)&(g.random(n)<0.35),0.02,1)*s.nuca)[:,None]; s.VAL=VAL[P]; s.grosor=s.parte*nh                                                                              # 1 = pelo medio
        s.JIT=np.repeat(g.random((n,1)),M,1).astype(np.float32)
        s.incl=(INCL*g.normal(size=(n,1,3))).astype(np.float32); b=np.exp(g.normal(0,BRILLOV,n)); s.brillo=(b/b.mean()).astype(np.float32); s.tono=np.exp(g.normal(0,TONOV,n)).astype(np.float32)
    def __call__(s,X): return _mover(X.astype(np.float32),s.P,s.A,s.B,s.w,s.frac,s.nn,s.dir,s.dir2,s.d0,s.fa,s.ll,JUNTA,s.dt)
    def pigmento(s,SA): return (apagar(SA)[s.P]*(s.tono*s.grosor**0.35)[:,None,None]).astype(np.float32)          # absorcion: mezcla chica para que no se sientan distintos
