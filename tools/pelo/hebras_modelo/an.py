import sys; sys.path.insert(0,'/home/user/Pes_GraphicalUpgrade/tools/fox'); sys.path.insert(0,'/home/user/Pes_GraphicalUpgrade/tools/crowd')
import fmdl, subdividir_publico as sp, numpy as np
from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
F=fmdl.Fmdl('/tmp/mh/orig/hair_high.fmdl')
for mi in (1,2):
    M=sp.read_mesh(F,mi); print('malla',mi,[(v['usage'],v['fmt'],v['s'],v['voff']) for v in M['vfs']],[s['stride'] for s in M['streams']])
    A={vf['usage']:sp.decode(vf,sp.get_attr(M,vf)) for vf in M['vfs']}
    for k,a in A.items(): print('  uso',k,a.shape,a.min(0).round(3),a.max(0).round(3))
    T=M['faces']; n=M['nvert']
    # soldar por posicion
    key=np.round(A[0]*1e5).astype(np.int64); _,inv=np.unique(key,axis=0,return_inverse=True); inv=inv.ravel()
    g=coo_matrix((np.ones(len(T)*3),(inv[T].ravel(),inv[np.roll(T,1,1)].ravel())),shape=(inv.max()+1,)*2)
    nc,lab=connected_components(g,directed=False); tl=lab[inv[T[:,0]]]
    print('  componentes',nc,'tri por comp',np.bincount(tl)[:20], 'mediana',np.median(np.bincount(tl)))
    P=A[0]; UV=A[8]
    ar=0.5*np.linalg.norm(np.cross(P[T[:,1]]-P[T[:,0]],P[T[:,2]]-P[T[:,0]]),axis=1); print('  area total cm2',ar.sum()*1e4)
    d1=UV[T[:,1]]-UV[T[:,0]]; d2=UV[T[:,2]]-UV[T[:,0]]; au=0.5*np.abs(d1[:,0]*d2[:,1]-d1[:,1]*d2[:,0]); print('  m por uv (mediana)',np.median(np.sqrt(ar/np.maximum(au,1e-12))))
    # tile por comp
    for c in range(min(nc,400)):
        pass
    cu=np.array([UV[T[tl==c]].reshape(-1,2).mean(0) for c in range(nc)]); 
    import collections; print('  comps por tile u(4) v(2):',collections.Counter(zip((cu[:,0]*4).astype(int),(cu[:,1]*2).astype(int))))
    np.savez('/tmp/mh/m%d.npz'%mi,T=T,tl=tl,**{'a%d'%k:a for k,a in A.items()})
