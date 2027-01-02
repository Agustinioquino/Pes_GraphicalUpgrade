"""collar_038: la tira se apoya en el cuello (borde de arriba a ~7 mm de la piel en vez de ~14); la costura con la remera no se mueve."""
import sys,numpy as np; sys.path.insert(0,'/home/user/ropa')
from fm import meshes_all
from fmw import write
from build_model import geo_normals, fix_frame, ss
from drape import BPa,BNa
from scipy.spatial import cKDTree
O='/home/user/ropa/base/orig/Asset/model/character/uniform/nocloth/#Win/'
m=meshes_all(O+'collar_038.fmdl')[1][0]
P=m['attrs'][0]; N=m['attrs'][2]; T=m['attrs'][14]
S=meshes_all(O+'shirt_out.fmdl')[1]; SP=np.concatenate([s['attrs'][0] for s in S])
dseam,_=cKDTree(SP).query(P)          # distancia a la remera (la costura queda fija)
tree=cKDTree(BPa); dd,k=tree.query(P,k=4); w=1/(dd+1e-4)
e=(np.einsum('nkj,nkj->nk',P[:,None,:]-BPa[k],BNa[k])*w).sum(1)/w.sum(1)
nb=(BNa[k]*w[...,None]).sum(1); nb/=np.linalg.norm(nb,axis=1,keepdims=True)
move=np.clip(e-0.007,0,0.012)*ss(0.004,0.025,dseam)*ss(1.50,1.55,P[:,1])
c=np.array([0.0,0.0,0.03]); r=P[:,[0,2]]-c[[0,2]]
outer=np.sum(r*N[:,[0,2]],1)>0
# las dos capas de la tira se mueven igual (si no, la de afuera atraviesa a la de adentro en el doblez)
_,ko=cKDTree(P[outer]).query(P); D=(nb*move[:,None])[outer][ko]
Q=P-D
SNEW=np.concatenate([s['attrs'][0] for s in meshes_all('/home/user/ropa/out/model/shirt_out.fmdl')[1]])
SNN=np.concatenate([s['attrs'][2] for s in meshes_all('/home/user/ropa/out/model/shirt_out.fmdl')[1]])
d0,k0=cKDTree(SP).query(P); w0=d0<1e-4; Q[w0]=SNEW[k0[w0]]
G0=geo_normals([P],[m['faces']])[0]; G1=geo_normals([Q],[m['faces']])[0]
N2,T2=fix_frame(N,T,G0,G1)
N2[w0,:3]=SNN[k0[w0],:3]
write(O+'collar_038.fmdl','/home/user/ropa/out/model/collar_038.fmdl',[Q],[N2],[T2])
print('movidos',(move>0.0005).sum(),'max mm',move.max()*1000)
