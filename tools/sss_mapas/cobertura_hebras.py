import numpy as np,cv2,sys
from scipy.spatial import cKDTree
b=np.load('/tmp/occ/h/base.npz');msk=b['msk'];pos=b['pos'][msk];iy,ix=np.nonzero(msk)
z=np.load('/tmp/j1/hebras41.npz');T=cKDTree(pos)
# area por texel (m2)
P=b['pos'];du=np.gradient(P,axis=1);dv=np.gradient(P,axis=0);A=np.linalg.norm(np.cross(du,dv),axis=2)
A=np.where(msk,np.clip(A,1e-9,1e-6),1e-6);np.save('/tmp/occ/area.npy',A)
print('mm por texel p50',np.sqrt(np.percentile(A[msk],[5,50,95]))*1e3)
R={}
for g in 'prv':
    X=z[g+'_X'];H=z[g+'_HW'];nn=z[g+'_nn'].astype(int);ok=np.where(np.arange(X.shape[1])[None]<nn[:,None],H,0).max(1)>3e-6
    k=z[g+'_k'] if g!='p' else np.zeros(len(X),int)
    for c in np.unique(k):
        s=ok&(k==c); d,i=T.query(X[s,0],workers=4); m=np.zeros(msk.shape,np.float32);np.add.at(m,(iy[i],ix[i]),1)
        # huella: largo x ancho de la hebra a menos de 6 mm de la piel
        S=X[s];h=H[s];q=np.arange(X.shape[1]-1)[None]<nn[s][:,None]-1; mid=((S[:,1:]+S[:,:-1])/2)[q];L=np.linalg.norm(S[:,1:]-S[:,:-1],axis=2)[q];w=(h[:,1:]+h[:,:-1])[q]
        d2,j=T.query(mid,workers=4,distance_upper_bound=0.012);o=np.isfinite(d2);c2=np.zeros(msk.shape,np.float32);np.add.at(c2,(iy[j[o]],ix[j[o]]),(L*w)[o])
        R['%s%d_raiz'%(g,c)]=m;R['%s%d_cub'%(g,c)]=c2;print(g,c,s.sum(),'dist raiz mm p50/95',np.percentile(d,[50,95])*1e3)
np.savez('/tmp/occ/cob.npz',**R)
