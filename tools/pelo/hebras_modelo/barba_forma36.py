# (22/12 v36e mg7osx, Agustin 23:49 y 23:52 local: "la barba esta muy negra", "compara con ... fotos") En las fotos la barba baja sin corte desde la patilla y sigue, rala,
# debajo de la mandibula. El relleno dejaba un hueco delante de la oreja (y 1.68 a 1.70: 12 pelos por lado) y un borde recto.
# QUE HACE: agrega pelos de barba (tipo 0) en esa franja y bajo la mandibula hasta la cantidad por cm2 pedida. Cada uno copia al pelo de barba mas cercano, apoyado en la piel
# y con los pesos de la cara de la piel de abajo. Lo demas no cambia.   barba_forma36.py fill_v36d.npz fill_v36e.npz      (con PESR)
import sys,os; H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H)
import numpy as np, prev4, cara_pose as CP
from scipy.spatial import cKDTree
ent,sal=sys.argv[1:3]; g=np.random.default_rng(37); nz=lambda a:a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-12); sm=lambda x:np.clip(x,0,1)**2*(3-2*np.clip(x,0,1))
sc=prev4.Scene([ent],os.environ.get('FACETEX','/tmp/mr/out/tex/face_bsm_alp.png')); D=dict(np.load(ent)); fs=D['sid']; st=np.flatnonzero(np.r_[True,np.diff(fs)!=0]); en=np.r_[st[1:],len(fs)]; kd=D['kind'][st]; q=np.flatnonzero(kd==0); J=(en[q[0]]-st[q[0]])//2; assert (en[q]-st[q]==2*J).all()
V=sc.V[len(sc.V)-len(fs):]; ce=(V[0::2]+V[1::2])/2; ce=ce[st[q][:,None]//2+np.arange(J)]; ro=ce[:,0]
def pedido(p):                                                          # pelos por cm2 en cada punto de la piel (m, cabeza en reposo), 0 = nada
    x,y,z=np.abs(p[:,0]),p[:,1],p[:,2]; ade=np.interp(y,[1.640,1.655,1.67,1.685,1.70,1.712],[.130,.127,.121,.115,.109,.104]); atr=np.interp(y,[1.63,1.65,1.67,1.70],[.080,.083,.085,.086])
    fr=sm((y-1.640)/.012)*sm((1.716-y)/.010)*sm((z-atr)/.007)*sm((ade-z)/.012)*(x>.045)                    # delante de la oreja: une patilla y barba
    cu=sm((y-1.532)/.030)*sm((1.592-y)/.012)*sm((z-.050)/.030)                                                # debajo de la mandibula: rala, se pierde en el cuello
    return float(os.environ.get('BARBA_UNE','75'))*fr, float(os.environ.get('BARBA_CUELLO','28'))*cu
F=sc.F[(sc.M==0)&(sc.K==0)]; A,B,C=[sc.V[F[:,i]] for i in range(3)]; ar=np.linalg.norm(np.cross(B-A,C-A),axis=1)/2; me=(A+B+C)/3; u=(me[:,1]>1.52)&(me[:,1]<1.73)&(me[:,2]>.03); F,ar=F[u],ar[u]
n=int(ar.sum()*1e4*400); it=g.choice(len(F),n,p=ar/ar.sum()); a,b=np.sqrt(g.random(n)),g.random(n); w=np.c_[1-a,a*(1-b),a*b]; P=(sc.V[F[it]]*w[...,None]).sum(1); N=nz((sc.N[F[it]]*w[...,None]).sum(1)); paso=ar.sum()*1e4/n      # cm2 por candidato
p1,p2=pedido(P); hay=cKDTree(ro); d_=np.array([len(z_) for z_ in hay.query_ball_point(P,3e-3)])/(np.pi*.3**2); falta=np.maximum(p1+p2-d_,0); el=g.random(n)<falta*paso
P,N,it,w=P[el],N[el],it[el],w[el]; m=len(P); _,ii=hay.query(P,k=8); ii=ii[np.arange(m),g.integers(0,8,m)]                                                        # a que pelo copia
_,vi=cKDTree(sc.V[np.unique(F)]).query(ro); N0=nz(sc.N[np.unique(F)][vi]); R=ce[ii]-ro[ii][:,None]; al=(R*N0[ii][:,None]).sum(-1); T=R-al[...,None]*N0[ii][:,None]; Lt=np.linalg.norm(T,axis=-1); T=T-(T*N[:,None]).sum(-1,keepdims=True)*N[:,None]; T=nz(T)*Lt[...,None]
es=np.clip(np.exp(g.normal(-0.15,0.25,m)),.5,1.3)*np.where(P[:,1]>1.66,.8,.75); gi=g.normal(0,np.radians(14),m); T=T*np.cos(gi)[:,None,None]+np.cross(N[:,None],T)*np.sin(gi)[:,None,None]; X=P[:,None]+(T+al[...,None]*N[:,None])*es[:,None,None]
hw=np.linalg.norm(V[1::2]-V[0::2],axis=1)[st[q[ii]][:,None]//2+np.arange(J)]/2*.85; t=nz(np.gradient(X,axis=1)); bi=nz(np.cross(t,N[:,None])); ix=(st[q[ii]][:,None]+np.arange(2*J)).ravel(); Nv={k_:v_[ix].copy() for k_,v_ in D.items() if len(v_)==len(fs)}
VV=np.zeros((m,2*J,3)); VV[:,0::2]=X-bi*hw[...,None]; VV[:,1::2]=X+bi*hw[...,None]; Nv['V']=VV.reshape(-1,3); Nv['N'][:,:3]=np.repeat(N,2*J,0); Nv['T'][:,:3]=np.repeat(t.reshape(-1,3),2,0); Nv['sid']=np.repeat(np.arange(m)+int(fs.max())+1,2*J)
DF=CP.Deform(sc.V,[ent]); hb=[DF.BI[b_['name']] for b_ in CP.HF.bones][:D['W'].shape[1]]; Wn=(DF.W[F[it]]*w[...,None]).sum(1)[:,hb]; ok=Wn.sum(1)>.5; Wn=np.where(ok[:,None],Wn/np.maximum(Wn.sum(1,keepdims=True),1e-6),D['W'][st[q[ii]]]); Nv['W']=np.repeat(Wn,2*J,0)
# van al final del bloque de barba: los tipos quedan contiguos y ordenados como antes
a1=en[q[-1]]; Fo=D['F']; mo=Fo[(Fo.min(1)>=st[q[0]])&(Fo.min(1)<en[q[0]])]-st[q[0]]; Fn=(mo[None]+(np.arange(m)*2*J)[:,None,None]).reshape(-1,3)+a1; an=Fo.min(1)<a1; de=2*J*m
O={k_:(np.concatenate([v_[:a1],Nv[k_].astype(v_.dtype),v_[a1:]]) if len(v_)==len(fs) else v_) for k_,v_ in D.items()}; O['F']=np.concatenate([Fo[an],Fn,Fo[~an]+de]).astype(Fo.dtype); O['barba36']=np.array([1]); np.savez_compressed(sal,**O)
print('barba: %d pelos + %d agregados (delante de la oreja %d, bajo la mandibula %d); con pesos de la piel %.0f %%'%(len(q),m,(P[:,1]>1.63).sum(),(P[:,1]<=1.6).sum(),ok.mean()*100)); k2=O['kind'][np.flatnonzero(np.r_[True,np.diff(O['sid'])!=0])]; print('orden de tipos',k2[np.r_[0,1+np.flatnonzero(np.diff(k2))]])
