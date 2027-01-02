import numpy as np
from scipy.spatial import cKDTree
g=np.load('/home/user/sim/m42/g0.npz'); V=g['V'];W=g['W'];s=g['sid'];A=g['C'][:,3]
o=np.argsort(s,kind='stable'); s=s[o];V=V[o];W=W[o];A=A[o]; ini=np.r_[0,np.nonzero(np.diff(s))[0]+1]
r=np.maximum.reduceat(W,ini)-np.minimum.reduceat(W,ini); suma=W.sum(1)
print('hebras',len(ini),'suma pesos',suma.min(),suma.max(),'| varia dentro de una hebra: max',r.max(),'hebras con > 0.05:',int((r.max(1)>.05).sum()))
R=V[ini]; WR=W[ini]; idx=np.random.default_rng(0).choice(len(ini),60000,False); d,j=cKDTree(R).query(R[idx],k=6,workers=-1)
dw=np.abs(WR[j[:,1:]]-WR[idx][:,None]).max(2); print('raices vecinas: distancia mediana mm',np.median(d[:,1])*1000,'diferencia de peso p99',np.percentile(dw,99),'max',dw.max())
b=WR.argmax(1); print('hueso principal',dict(zip(*np.unique(b,return_counts=True))))
