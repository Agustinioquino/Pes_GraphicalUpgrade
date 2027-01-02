"""Short de Argentina: pants_001 / pants_002 (la parte de abajo de la pierna del short; la cintura pants_out_sub esta en el common_package y NO se toca).
Pierna apenas en A (mas abierta atras y afuera, casi nada adentro), soldadura con pants_out_sub intacta (posicion y normal)."""
import sys,numpy as np; sys.path.insert(0,'/home/user/ropa')
from fm import meshes_all
from fmw import write
from scipy.spatial import cKDTree
def ss(a,b,x): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def fix_frame(N0,T0,G0,G1):
    s=np.sign(np.sum(N0[:,:3]*G0,1,keepdims=True)); s[s==0]=1
    n=N0[:,:3]+s*(G1-G0); n/=np.linalg.norm(n,axis=1,keepdims=True)
    t=T0[:,:3]-n*np.sum(T0[:,:3]*n,1,keepdims=True); t/=np.linalg.norm(t,axis=1,keepdims=True)+1e-12
    return np.concatenate([n,N0[:,3:4]],1),np.concatenate([t,T0[:,3:4]],1)
def geo_normals(meshes_P, meshes_F):
    allP=np.concatenate(meshes_P); key=np.round(allP*2e4).astype(np.int64)
    _,wid=np.unique(key,axis=0,return_inverse=True); wid=wid.ravel()
    acc=np.zeros((wid.max()+1,3)); base=0; offs=[]
    for P,F in zip(meshes_P,meshes_F):
        fn=np.cross(P[F[:,1]]-P[F[:,0]],P[F[:,2]]-P[F[:,0]])
        for c in range(3): np.add.at(acc,wid[base+F[:,c]],fn)
        offs.append(base); base+=len(P)
    acc/=np.linalg.norm(acc,axis=1,keepdims=True)+1e-12
    return [acc[wid[o:o+len(P)]] for o,P in zip(offs,meshes_P)]
O='/home/user/ropa/base/orig/Asset/model/character/uniform/nocloth/#Win/'
SUB=meshes_all('/home/user/ropa/base/cpkg/pants_out_sub.fmdl')[1][0]
T=meshes_all('/home/user/ropa/base/cpkg/thigh_short.fmdl')[1][0]; TP=T['attrs'][0]; TN=T['attrs'][2][:,:3]; TN/=np.linalg.norm(TN,axis=1,keepdims=True)
tt=cKDTree(TP)
def thigh_center(y,side):
    s=(np.sign(TP[:,0])==side)&(np.abs(TP[:,1]-y)<0.01); return TP[s][:,[0,2]].mean(0)
def ease(Q):
    d,k=tt.query(Q,k=4); s=np.einsum('nkj,nkj->nk',Q[:,None,:]-TP[k],TN[k]); w=1/(d+1e-4); return (s*w).sum(1)/w.sum(1)
def build(nm):
    m=meshes_all(O+nm+'.fmdl')[1][0]; P=m['attrs'][0].copy(); N0=m['attrs'][2]; T0=m['attrs'][14]
    dw,kw=cKDTree(SUB['attrs'][0]).query(P); weld=dw<1e-4
    dtop,_=cKDTree(P[weld]).query(P)
    w=ss(0.0,0.11,dtop)                                  # 0 en la soldadura (sin quiebre), 1 en el ruedo
    Q=P.copy()
    for side in (1,-1):
        s=np.sign(P[:,0])==side
        C=np.array([thigh_center(y,side) for y in np.round(P[s,1],3)])
        v=P[s][:,[0,2]]-C; r=np.linalg.norm(v,axis=1); u=v/r[:,None]
        a=np.arctan2(u[:,0]*side,u[:,1])                    # 0 = frente, +90 = afuera, 180 = atras, -90 = adentro
        out=np.clip(np.sin(a),0,1); back=np.clip(-np.cos(a),0,1); inn=np.clip(-np.sin(a),0,1); fr=np.clip(np.cos(a),0,1)
        extra=(0.010*out+0.012*back+0.005*fr+0.000*inn)*w[s]   # metros, maximo en el ruedo
        Q[s,0]+=u[:,0]*extra; Q[s,2]+=u[:,1]*extra
    # nunca menos de 12 mm sobre el muslo (correr / patear)
    e=ease(Q); Qn=Q.copy()
    d,k=tt.query(Q,k=4); nb=TN[k].mean(1); nb/=np.linalg.norm(nb,axis=1,keepdims=True)
    Q=Q+nb*(np.clip(0.010-e,0,0.02)*w)[:,None]
    Q[weld]=P[weld]
    G0,G1=geo_normals([P],[m['faces']])[0],geo_normals([Q],[m['faces']])[0]
    N,Tg=fix_frame(N0,T0,G0,G1)
    N[weld]=N0[weld]; Tg[weld]=T0[weld]
    import os; os.makedirs('/home/user/ropa/out/model',exist_ok=True)
    write(O+nm+'.fmdl','/home/user/ropa/out/model/'+nm+'.fmdl',[Q],[N],[Tg])
    mv=np.linalg.norm(Q-P,axis=1)*1000
    print(nm,'soldados',weld.sum(),'mov mm p50/max',np.median(mv).round(1),mv.max().round(1),'holgura muslo mm antes p5/50',np.percentile(ease(P)*1000,[5,50]).round(1),'despues',np.percentile(ease(Q)*1000,[5,50]).round(1))
for nm in ['pants_001','pants_002']: build(nm)
