# (21/12 mg7osx, Agustin 17:30 local: "cuantos pelos individuales se mueven, faltan pelos no? como que faltan hebras")
# PELOS HIJOS: se simulan 36760 hebras (cintas de 0.31 mm = ~4 pelos) y se dibujan NH pelos por hebra (3 -> ~110 mil; una cabeza real
# tiene ~100 mil). Cada hijo nace en el cuero entre su hebra y dos vecinas del MISMO mechon y se mueve con la mezcla de las tres, asi no
# cruza de un mechon a otro.
# FINOS Y GRUESOS (Agustin 17:33 local: "pelos finos y gruesos mezcla"): el ancho de la hebra se reparte entre sus hijos en partes
# desiguales (MEZCLA = cuanto varian; 0 = todos iguales). La suma queda igual: misma cobertura, misma sombra, mismo peso de luz.
# Un pelo grueso lleva mas melanina en el camino de la luz (absorcion ~ diametro) y sale apenas mas oscuro; el fino, apenas mas claro.
import os, numpy as np, numba
from scipy.spatial import cKDTree
JUNTA=float(os.environ.get('JUNTA','0.6'))                               # 0 = los pelos quedan repartidos parejo hasta la punta, 1 = terminan juntos
@numba.njit(parallel=True, cache=True)
def _mover(X,P,A,B,w,frac,nn,dr,fa,junta):
    n=len(P); M=X.shape[1]; Y=np.empty((n,M,3),np.float32)
    for i in numba.prange(n):
        p=P[i]; a=A[i]; b=B[i]; na=max(nn[a]-1,1); nb=max(nn[b]-1,1)
        for j in range(M):
            f=frac[p,j]; ua=f*na; ja=min(int(ua),na-1); ta=ua-ja; ub=f*nb; jb=min(int(ub),nb-1); tb=ub-jb
            s=f*(0.6+0.4*np.sin(4.0*f+fa[i])); g=1-junta*f; wa=w[i,1]*g; wb=w[i,2]*g; wp=1-wa-wb          # hacia la punta los hermanos se juntan (mechoncitos)
            for k in range(3):
                Y[i,j,k]=wp*X[p,j,k]+wa*(X[a,ja,k]*(1-ta)+X[a,ja+1,k]*ta)+wb*(X[b,jb,k]*(1-tb)+X[b,jb+1,k]*tb)+s*dr[i,k]
    return Y
class Hijos:
    def __init__(s,X0,nn,cid,HW,VAL,nh=3,seed=7,mezcla=float(os.environ.get('MEZCLA','0.6'))):
        Ns,M,_=X0.shape; g=np.random.default_rng(seed); s.nh=nh; root=X0[:,0]; L=np.linalg.norm(np.diff(X0,axis=1),axis=-1).sum(1)
        E=np.c_[root,cid[:,None]*10.0]; _,ii=cKDTree(E).query(E,k=7,workers=-1)
        same=(cid[np.minimum(ii,Ns-1)]==cid[:,None])&(nn[ii]>=3)&(np.abs(L[ii]-L[:,None])<0.35*L[:,None]); ii=np.where(same,ii,np.arange(Ns)[:,None])
        P=np.repeat(np.arange(Ns),nh); k=np.tile(np.arange(nh),Ns); n=len(P); A=ii[P,1+g.integers(0,3,n)]; B=ii[P,4+g.integers(0,3,n)]
        w=g.dirichlet((2.2,1,1),n); w[k==0]=(1.0,0,0); s.P,s.A,s.B,s.w=P,A,B,w.astype(np.float32)          # el primer hijo es la hebra simulada
        s.frac=np.clip(np.arange(M)[None]/np.maximum(nn[:,None]-1,1),0,1).astype(np.float32); s.nn=nn.astype(np.int64); s.M=M
        # onda propia chica (0 en la raiz, hasta ~0.35 mm en la punta): cada pelo se separa un poco de sus hermanos, igual en todos los cuadros
        s.dir=(g.normal(size=(n,3))*(k>0)[:,None]*0.00035*np.clip(L[P]/0.03,0.3,1.2)[:,None]).astype(np.float32); s.fa=g.uniform(0,6.28,n).astype(np.float32)
        r=np.exp(g.normal(0,mezcla,(Ns,nh))) if nh>1 else np.ones((Ns,1)); r/=r.sum(1,keepdims=True); s.parte=r.ravel().astype(np.float32)          # suma 1 por hebra
        s.HW=HW[P]*s.parte[:,None]; s.VAL=VAL[P]; s.grosor=s.parte*nh                                                                              # 1 = pelo medio
        s.JIT=np.repeat(g.random((n,1)),M,1).astype(np.float32)
    def __call__(s,X): return _mover(X.astype(np.float32),s.P,s.A,s.B,s.w,s.frac,s.nn,s.dir,s.fa,JUNTA)
    def pigmento(s,SA): return (SA[s.P]*(s.grosor[:,None,None]**0.35)).astype(np.float32)                 # absorcion: mezcla chica para que no se sientan distintos
