import sys,numpy as np; sys.path.insert(0,'/home/user/ropa')
from fm import meshes_all
from scipy.spatial import cKDTree
def merged(path):
    f,ms=meshes_all(path); P=[];F=[];o=0;src=[]
    for i,m in enumerate(ms): P.append(m['attrs'][0]);F.append(m['faces']+o);src+= [(i,j) for j in range(m['nvert'])];o+=m['nvert']
    P=np.concatenate(P);F=np.concatenate(F)
    # soldar por posicion
    t=cKDTree(P); pairs=t.query_pairs(1e-5); rep=np.arange(len(P))
    for a,b in sorted(pairs): rep[max(a,b)]=rep[min(a,b)]
    while True:
        r2=rep[rep]
        if (r2==rep).all(): break
        rep=r2
    Fm=rep[F]; Fm=Fm[(Fm[:,0]!=Fm[:,1])&(Fm[:,1]!=Fm[:,2])&(Fm[:,0]!=Fm[:,2])]
    return P,Fm,src,rep
def boundary_edges(F):
    E=np.sort(np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]),1)
    u,c=np.unique(E,axis=0,return_counts=True); return u[c==1]
def loops(E):
    from collections import defaultdict
    adj=defaultdict(list)
    for a,b in E: adj[a].append(b); adj[b].append(a)
    seen=set(); out=[]
    for s in list(adj):
        if s in seen: continue
        comp=[];st=[s]
        while st:
            v=st.pop()
            if v in seen: continue
            seen.add(v); comp.append(v); st+=adj[v]
        out.append(comp)
    return out
if __name__=='__main__':
    for p in sys.argv[1:]:
        P,F,src,rep=merged(p); E=boundary_edges(F); L=loops(E)
        print(p.split('/')[-1])
        for c in L:
            q=P[c]; print('  lazo',len(c),'centro',q.mean(0).round(3),'y',q[:,1].min().round(3),q[:,1].max().round(3))
