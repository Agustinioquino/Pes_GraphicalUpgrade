import sys,numpy as np; sys.path.insert(0,'/home/user/ropa')
from fm import meshes_all
from scipy.spatial import cKDTree
O='/home/user/ropa/base/orig/Asset/model/character/uniform/nocloth/#Win/'
def bverts(m):
    F=m['faces']; from collections import Counter
    e=Counter()
    for t in F:
        for a,b in ((t[0],t[1]),(t[1],t[2]),(t[2],t[0])): e[(min(a,b),max(a,b))]+=1
    return np.array(sorted({v for k,c in e.items() if c==1 for v in k}))
def load(nm):
    f,ms=meshes_all(O+nm+'.fmdl'); return ms
def cmp(a,b,tol=0.004):
    A=load(a); B=load(b)
    for i,ma in enumerate(A):
        va=bverts(ma); Pa=ma['attrs'][0][va]; Na=ma['attrs'][2][va,:3]
        for j,mb in enumerate(B):
            vb=bverts(mb); Pb=mb['attrs'][0][vb]; Nb=mb['attrs'][2][vb,:3]
            d,k=cKDTree(Pb).query(Pa)
            s=d<tol
            if s.sum()<5: continue
            na=Na[s]/np.linalg.norm(Na[s],axis=1,keepdims=True); nb=Nb[k[s]]/np.linalg.norm(Nb[k[s]],axis=1,keepdims=True)
            ang=np.degrees(np.arccos(np.clip(np.sum(na*nb,1),-1,1)))
            print(f'{a}[{i}] - {b}[{j}]: {s.sum()} vert pareados de {len(va)}; hueco mm med {np.median(d[s])*1000:.2f} max {d[s].max()*1000:.2f}; angulo normales med {np.median(ang):.1f} p90 {np.percentile(ang,90):.1f} max {ang.max():.1f}')
cmp('shirt_out','sleeve_short_001'); cmp('collar_038','shirt_out',0.006); cmp('shirt_out','shirt_out',0.0005)
