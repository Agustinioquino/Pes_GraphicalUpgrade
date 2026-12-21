"""Messi 7511: el anillo del escote de shirt_out con la normal y la posicion exacta del cuello (collar_038) = la de la remera de Konami."""
import sys,numpy as np; sys.path[:0]=['/home/user/ropa','/home/user/m7511/w']
from fm import meshes_all
from fmw import write
from scipy.spatial import cKDTree
K='/home/user/ropa/base/orig/Asset/model/character/uniform/nocloth/#Win/shirt_out.fmdl'
C='/mnt/project-files/instalar/20261215_remera_argentina/content/remera-arg/collar_038.fmdl'
S='/home/user/m7511/out/nocloth/#Win/shirt_out.fmdl'
KP=np.concatenate([m['attrs'][0] for m in meshes_all(K)[1]]); KN=np.concatenate([m['attrs'][2] for m in meshes_all(K)[1]])
CP=np.concatenate([m['attrs'][0] for m in meshes_all(C)[1]]); tc=cKDTree(CP); tk=cKDTree(KP)
f,ms=meshes_all(S); Ps=[];Ns=[];Ts=[];n=0
for m in ms:
    P=m['attrs'][0].copy(); N=m['attrs'][2].copy(); T=m['attrs'][14].copy()
    d,k=tc.query(P); ring=d<0.0006
    P[ring]=CP[k[ring]]
    dk,kk=tk.query(P); N[ring,:3]=KN[kk[ring],:3]
    t=T[ring,:3]-N[ring,:3]*np.sum(T[ring,:3]*N[ring,:3],1,keepdims=True); T[ring,:3]=t/np.linalg.norm(t,axis=1,keepdims=True)
    n+=ring.sum(); Ps.append(P);Ns.append(N);Ts.append(T)
print('vertices del escote',n)
for d in ['/home/user/m7511/out2/shirt_out.fmdl','/home/user/m7511/out2/shirt_out_tight.fmdl']:
    import os; os.makedirs('/home/user/m7511/out2',exist_ok=True); write(S,d,Ps,Ns,Ts)
