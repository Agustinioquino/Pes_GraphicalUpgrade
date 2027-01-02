import sys,numpy as np,trimesh; sys.path.insert(0,'/home/user/ropa')
from fm import meshes_all
R='/home/user/m7511/raw/7511/'
def body():
    f,bm=meshes_all('/home/user/ropa/base/body/cuerpo_u_1.fmdl')
    P=[];F=[];N=[];o=0
    for m in bm[1:]:
        P.append(m['attrs'][0]);N.append(m['attrs'][2][:,:3]);F.append(m['faces']+o);o+=m['nvert']
    P=np.concatenate(P);N=np.concatenate(N);N/=np.linalg.norm(N,axis=1,keepdims=True);F=np.concatenate(F)
    good=(F[:,0]!=F[:,1])&(F[:,1]!=F[:,2])&(F[:,0]!=F[:,2])
    vis=np.zeros(len(P),bool); vis[F[good].ravel()]=True
    # superficie completa: triangulos visibles + los vertices ocultos como puntos
    return trimesh.Trimesh(P,F[good],process=False),P,N,vis
TM,BP,BN,VIS=body()
from scipy.spatial import cKDTree
KT=cKDTree(BP)
def sdist(Q):
    cp,d,tri=trimesh.proximity.closest_point(TM,Q)
    bc=np.nan_to_num(trimesh.triangles.points_to_barycentric(TM.triangles[tri],cp),nan=1/3.)
    n=(BN[TM.faces[tri]]*bc[:,:,None]).sum(1); n/=np.linalg.norm(n,axis=1,keepdims=True)
    sd=d*np.sign(np.einsum('ij,ij->i',Q-cp,n))
    dv,kv=KT.query(Q)            # vertice del cuerpo mas cercano (incluye lo oculto)
    valid=(VIS[kv]) & (d<dv+0.004)   # lo mas cercano es piel que se ve
    return sd,n,valid
if __name__=='__main__':
    for p in sys.argv[1:]:
        f,ms=meshes_all(R+p)
        for i,m in enumerate(ms):
            Q=m['attrs'][0]; sd,_,v=sdist(Q); u=m['attrs'][8][:,0]
            bad=v&(sd<0.002)
            print(p.split('/')[-1],i,'nv',len(Q),'visibles',v.sum(),'min %.1f'%(sd[v].min()*1000 if v.any() else 0),'<2mm',bad.sum(),
                  'cinta(u<.24)',(bad&(u<0.24)).sum(),'y',np.round([Q[bad,1].min(),Q[bad,1].max()],3) if bad.any() else '-')
