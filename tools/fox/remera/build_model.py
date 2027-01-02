import sys,pickle,numpy as np; sys.path.insert(0,'/home/user/ropa')
from fm import meshes_all
from fmw import write
from fit import ease
from scipy.spatial import cKDTree
O='/home/user/ropa/base/orig/Asset/model/character/uniform/nocloth/#Win/'
OUT='/home/user/ropa/out/model/'
import os; os.makedirs(OUT,exist_ok=True)
res=pickle.load(open('/home/user/ropa/work/drape.pkl','rb'))
def ss(a,b,x): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def geo_normals(meshes_P, meshes_F):
    """normales geometricas por vertice, soldando por posicion entre todas las mallas (las caras de Konami van al reves: signo por malla)"""
    allP=np.concatenate(meshes_P); key=np.round(allP*2e4).astype(np.int64)
    _,wid=np.unique(key,axis=0,return_inverse=True); wid=wid.ravel()
    acc=np.zeros((wid.max()+1,3)); base=0; offs=[]
    for P,F in zip(meshes_P,meshes_F):
        fn=np.cross(P[F[:,1]]-P[F[:,0]],P[F[:,2]]-P[F[:,0]])
        for c in range(3): np.add.at(acc,wid[base+F[:,c]],fn)
        offs.append(base); base+=len(P)
    acc/=np.linalg.norm(acc,axis=1,keepdims=True)+1e-12
    return [acc[wid[o:o+len(P)]] for o,P in zip(offs,meshes_P)]
def fix_frame(N0,T0,G0,G1):
    """normal de Konami + el giro de la superficie (G1-G0); tangente reortogonalizada"""
    s=np.sign(np.sum(N0[:,:3]*G0,1,keepdims=True)); s[s==0]=1
    n=N0[:,:3]+s*(G1-G0); n/=np.linalg.norm(n,axis=1,keepdims=True)
    t=T0[:,:3]-n*np.sum(T0[:,:3]*n,1,keepdims=True); t/=np.linalg.norm(t,axis=1,keepdims=True)+1e-12
    N=np.concatenate([n,N0[:,3:4]],1); T=np.concatenate([t,T0[:,3:4]],1); return N,T
def build(shirt, sleeves):
    S=meshes_all(O+shirt+'.fmdl')[1]
    newS=res[shirt]
    oldP=np.concatenate([m['attrs'][0] for m in S]); newP=np.concatenate(newS); disp=newP-oldP
    tree=cKDTree(oldP)
    out={}
    for sl in sleeves:
        M=meshes_all(O+sl+'.fmdl')[1]; NP=[]
        for m in M:
            P=m['attrs'][0]; d,k=tree.query(P,k=6); w=1/(d+1e-3); D=(disp[k]*w[...,None]).sum(1)/w.sum(1)[:,None]
            fall=1-ss(0.0,0.05,d[:,0])
            Q=P+D*fall[:,None]
            # manga mas pegada al brazo: holgura objetivo 8 mm lejos de la sisa
            N=m['attrs'][2][:,:3]; N=N/np.linalg.norm(N,axis=1,keepdims=True)
            e=ease(Q); g=(1-fall)*0.7
            Q=Q-N*(np.clip(e-0.008,0,0.03)*g)[:,None]
            d0,k0=tree.query(P); w0=d0<1e-4; Q[w0]=newP[k0[w0]]   # soldadura exacta en la sisa
            NP.append(Q)
        out[sl]=(M,NP)
    # normales con todo soldado
    allP=[*newS]+[q for sl in sleeves for q in out[sl][1]]
    allF=[m['faces'] for m in S]+[m['faces'] for sl in sleeves for m in out[sl][0]]
    oldPl=[m['attrs'][0] for m in S]+[m['attrs'][0] for sl in sleeves for m in out[sl][0]]
    G1=geo_normals(allP,allF); G0=geo_normals(oldPl,allF)
    allM=list(S)+[m for sl in sleeves for m in out[sl][0]]
    NT=[fix_frame(m['attrs'][2],m['attrs'][14],g0,g1) for m,g0,g1 in zip(allM,G0,G1)]
    # normales y tangentes iguales a ambos lados de la sisa
    SN=np.concatenate([NT[j][0] for j in range(len(S))]); ST=np.concatenate([NT[j][1] for j in range(len(S))])
    for j,m in enumerate(allM[len(S):],start=len(S)):
        d0,k0=tree.query(m['attrs'][0]); w0=d0<1e-4
        NT[j][0][w0,:3]=SN[k0[w0],:3]
    i=0
    write(O+shirt+'.fmdl',OUT+shirt+'.fmdl',newS,[NT[j][0] for j in range(i,i+len(S))],[NT[j][1] for j in range(i,i+len(S))]); i+=len(S)
    for sl in sleeves:
        M,NP=out[sl]; write(O+sl+'.fmdl',OUT+sl+'.fmdl',NP,[NT[j][0] for j in range(i,i+len(M))],[NT[j][1] for j in range(i,i+len(M))]); i+=len(M)
        print(sl,'holgura manga p50 antes',np.median(ease(np.concatenate([m['attrs'][0] for m in M])))*1000,'despues',np.median(ease(np.concatenate(NP)))*1000)
build('shirt_out',['sleeve_short_001'])
print('ok')
