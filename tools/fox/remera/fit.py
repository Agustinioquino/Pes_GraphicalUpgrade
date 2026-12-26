import sys,numpy as np; sys.path.insert(0,'/home/user/ropa')
from fm import meshes_all
from scipy.spatial import cKDTree
def body():
    f,ms=meshes_all('/home/user/ropa/base/body/cuerpo_u_1.fmdl')
    P=np.concatenate([m['attrs'][0] for m in ms[1:]]); N=np.concatenate([m['attrs'][2][:,:3] for m in ms[1:]])
    N/=np.linalg.norm(N,axis=1,keepdims=True); return P,N
BP,BN=body(); BT=cKDTree(BP)
def ease(P):
    d,k=BT.query(P,k=4); 
    # promedio de los 4 vecinos: distancia con signo sobre la normal
    s=np.einsum('nkj,nkj->nk',P[:,None,:]-BP[k],BN[k]); w=1/(d+1e-4)
    return (s*w).sum(1)/w.sum(1)
if __name__=='__main__':
    O='/home/user/ropa/base/orig/Asset/model/character/uniform/nocloth/#Win/'
    for nm in sys.argv[1:]:
        f,ms=meshes_all(O+nm+'.fmdl')
        for i,m in enumerate(ms):
            P=m['attrs'][0]; e=ease(P)*1000
            print(nm,i,'nv',len(P),'holgura mm p5/50/95',np.percentile(e,[5,50,95]).round(1),'adentro del cuerpo',(e<0).sum())
            for lo,hi,lab in [(1.42,1.6,'hombros'),(1.25,1.42,'pecho'),(1.05,1.25,'panza'),(0.85,1.05,'cadera')]:
                s=(P[:,1]>=lo)&(P[:,1]<hi)&(np.abs(P[:,0])<0.2)
                if s.sum(): print('   ',lab,'n',s.sum(),'mediana',np.median(e[s]).round(1),'frente',np.median(e[s&(P[:,2]>0.03)]).round(1) if (s&(P[:,2]>0.03)).sum() else '-','espalda',np.median(e[s&(P[:,2]<0.0)]).round(1) if (s&(P[:,2]<0)).sum() else '-')
