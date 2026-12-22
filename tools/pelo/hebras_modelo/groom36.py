# (21/12 v36 mg7osx, Agustin 20:05 local: "busca fotorealismo", regla del hilo) PEINADO 2026 DE ARRIBA.
# MEDIDO en strands_v34.npz contra sus fotos 2026: el pelo de arriba mide 30 a 37 mm pero va ACOSTADO (la punta queda 1 a 4 mm sobre el cuero)
# y peinado al costado, como el corte viejo del modelo del juego. En las fotos esta mas corto, parado y con volumen (unos 2 cm sobre la frente).
# QUE HACE (solo arriba; costados y nuca quedan igual): cada hebra gira alrededor de su raiz, alejandose del cuero (LEVANTA grados adelante,
# menos hacia la coronilla), se acorta (CORTA) y cada mechon y cada hebra llevan su propio angulo para que no quede un cepillo parejo.
# No cambia la cantidad de hebras ni de nodos: sirve el mismo fisica35.py (hay que simular de nuevo con STR=strands_v36.npz).
# groom36.py strands_v34.npz strands_v36.npz [carpeta_reposo]      (carpeta_reposo: guarda frames.npy con 1 cuadro quieto para las fotos)
import sys, os, numpy as np
IN,OUT=sys.argv[1],sys.argv[2]; LEV=np.radians(float(os.environ.get('LEVANTA','38'))); CORTA=float(os.environ.get('CORTA','0.22')); VARM=np.radians(float(os.environ.get('VARM','9'))); VARH=np.radians(float(os.environ.get('VARH','6')))
CENTRO=np.array([0,1.72,0.06]); g=np.random.default_rng(36); nz=lambda a:a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-12); sm=lambda x:np.clip(x,0,1)**2*(3-2*np.clip(x,0,1))
S=dict(np.load(IN)); V=S['V'].astype(np.float64); sid=S['sid']; st=np.flatnonzero(np.r_[True,np.diff(sid)!=0]); en=np.r_[st[1:],len(sid)]; nn=(en-st)//2; Ns=len(st); b=st//2
cen=(V[0::2]+V[1::2])/2; half=(V[1::2]-V[0::2])/2; hs=np.repeat(np.arange(Ns),nn); root=cen[b]; tip=cen[b+nn-1]; L=np.add.reduceat(np.r_[np.linalg.norm(np.diff(cen,axis=0),axis=1),0]*(np.arange(len(cen))!=np.repeat(b+nn-1,nn)),b)
n0=nz(root-CENTRO); d=tip-root; d=nz(d-n0*(d*n0).sum(1,keepdims=True))                                        # normal del cuero y caida del pelo sobre el cuero
w=sm((root[:,1]-1.768)/0.022)*sm((L-0.018)/0.010)*(0.55+0.45*sm((root[:,2]-0.02)/0.09))                       # 1 = arriba adelante; 0 = costados, nuca y pelo corto
cid=S['cid'] if 'cid' in S else np.zeros(Ns,int); th=w*np.clip(LEV+g.normal(0,VARM,cid.max()+1)[cid]+g.normal(0,VARH,Ns),0,np.radians(70)); ya=np.arcsin(np.clip(((tip-root)*n0).sum(1)/np.maximum(np.linalg.norm(tip-root,axis=1),1e-9),-1,1))
th=np.clip(th-np.maximum(ya,0)*w,0,None)                                                                         # lo que ya estaba levantado no se suma
ax=nz(np.cross(d,n0)); k=ax[hs]; c=np.cos(th)[hs,None]; s_=np.sin(th)[hs,None]
rot=lambda v:v*c+np.cross(k,v)*s_+k*(k*v).sum(1,keepdims=True)*(1-c)                                             # Rodrigues: gira d hacia la normal
esc=(1-CORTA*w)[hs,None]; cen2=root[hs]+rot(cen-root[hs])*esc; half2=rot(half)
# (v36c, Agustin 22:52 local: "arregla esa linea del costado") en el costado y atras, entre y 1.77 y 1.78, el pelo pasaba de golpe de caer (punta 10 mm mas abajo que la
# raiz) a salir hacia arriba: una raya recta con una franja de brillo debajo. Cerca de esa altura cada hebra gira hacia la direccion media de las que tiene a ~1 cm, con
# algo de desorden por mechon: la direccion cambia de a poco y no queda borde. El nacimiento de la frente (z > 0.10) no se toca.
UNE=float(os.environ.get('UNE','0.9')); giros=[]
if UNE>0:
    from scipy.spatial import cKDTree
    m_=UNE*sm((root[:,1]-1.738)/0.016)*(1-sm((root[:,1]-1.788)/0.018))*(1-sm((root[:,2]-0.085)/0.02)); q=np.flatnonzero(m_>0.01); tr=cKDTree(root); d_i,i_i=tr.query(root[q],k=600,workers=-1)
    for vuelta in range(2):                                                                                     # dos pasadas: la transicion se reparte en ~3 cm
        dd=nz(cen2[b+nn-1]-root); g_=np.exp(-0.5*(d_i/float(os.environ.get('UNE_R','0.010')))**2); av=(dd[i_i]*g_[...,None]).sum(1)/g_.sum(1)[:,None]; n_=n0[q]; av=nz(av+n_*(0.10-np.minimum((av*n_).sum(1),0.10))[:,None])
        if vuelta==1: av=nz(av+(g.normal(0,0.16,(cid.max()+1,3))[cid]+g.normal(0,0.09,(Ns,3)))[q])
        de=dd[q]; meta=nz(de*(1-m_[q,None])+av*m_[q,None]); ej=np.cross(de,meta); si=np.linalg.norm(ej,axis=1); an=np.arctan2(si,(de*meta).sum(1)); K=np.zeros((Ns,3)); K[:,0]=1; K[q]=np.where(si[:,None]>1e-6,ej/np.maximum(si,1e-9)[:,None],K[q]); A=np.zeros(Ns); A[q]=an
        R_=lambda v,h_,K=K,A=A: v*np.cos(A)[h_,None]+np.cross(K[h_],v)*np.sin(A)[h_,None]+K[h_]*(K[h_]*v).sum(1,keepdims=True)*(1-np.cos(A)[h_,None])
        cen2=root[hs]+R_(cen2-root[hs],hs); half2=R_(half2,hs); giros.append(R_)
r0=np.linalg.norm(cen-CENTRO,axis=1); r2=np.linalg.norm(cen2-CENTRO,axis=1); bajo=r2<r0-3e-4; cen2[bajo]=CENTRO+(cen2[bajo]-CENTRO)*((r0[bajo]-3e-4)/r2[bajo])[:,None]      # nunca mas adentro que antes
Vn=np.empty_like(V); Vn[0::2]=cen2-half2; Vn[1::2]=cen2+half2; S['V']=Vn.astype(S['V'].dtype)
for a in ('N','T'):
    if a in S: x=S[a].astype(np.float64); k2=np.repeat(k,2,0); c2=np.repeat(c,2,0); s2=np.repeat(s_,2,0); v=x[:,:3]; x[:,:3]=v*c2+np.cross(k2,v)*s2+k2*(k2*v).sum(1,keepdims=True)*(1-c2); h2=np.repeat(hs,2); x[:,:3]=__import__('functools').reduce(lambda v_,R_:R_(v_,h2),giros,x[:,:3]); S[a]=x.astype(S[a].dtype)
# (v36b, 22:1x local) LAS ZONAS DE LA FISICA SE GUARDAN CON EL LARGO DE ANTES DE CORTAR: zonas_pelo pide 30 mm para el flequillo, y con el corte
# 1959 hebras del flequillo (un tercio) pasaban a "arriba adelante" (mas firmes). Son las zonas nuevas del peinado parado (zonas_pelo.zonas36,
# con la 6 = borde de arriba). fisica35.py usa S['zona'] si esta.
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import zonas_pelo as ZP; S['zona']=ZP.zonas36(root,L,cid).astype(np.int8)
np.savez_compressed(OUT,**S); t2=cen2[b+nn-1]; q=w>0.5
print('hebras levantadas (peso > 0.5): %d de %d'%(q.sum(),Ns)); print('punta sobre el cuero mm p10 / p50 / p90: antes %s  ahora %s'%(np.percentile(((tip-root)*n0).sum(1)[q]*1e3,[10,50,90]).round(1),np.percentile(((t2-root)*n0).sum(1)[q]*1e3,[10,50,90]).round(1)))
print('alto maximo del pelo (y): antes %.3f  ahora %.3f'%(tip[:,1].max(),t2[:,1].max()))
if len(sys.argv)>3:
    M=int(nn.max()); X=np.zeros((Ns,M,3),np.float32); X[hs,np.arange(len(cen))-np.repeat(b,nn)]=cen2; X=np.where(np.arange(M)[None,:,None]<nn[:,None,None],X,X[np.arange(Ns),nn-1][:,None]); os.makedirs(sys.argv[3],exist_ok=True); np.save(sys.argv[3]+'/frames.npy',X[None])
