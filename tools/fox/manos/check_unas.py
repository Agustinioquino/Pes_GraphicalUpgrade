import sys, pickle, numpy as np
sys.path.insert(0,'/home/user/w/hd/scripts'); sys.path.insert(0,'/home/user/repo/tools/fox')
from datos_mano import transfer
from fmdl import Fmdl, meshes
for sd in 'lr':
    path='unas/mesh/hand_%s.fmdl'%sd
    m=meshes(Fmdl(path))[0]; P=m['pos'].astype(float); N=m['nrm'][:,:3].astype(float); T=np.asarray(m['faces']).reshape(-1,3)
    meta=pickle.load(open(path+'.unas.pkl','rb'))
    nsk=meta[0]['start']; Ts=T[(T<nsk).all(1)]; Ts=Ts[(Ts[:,0]!=Ts[:,1])|(Ts[:,1]!=Ts[:,2])]
    bs=np.array([(a,b,1-a-b) for a in np.linspace(0,1,7) for b in np.linspace(0,1,7) if a+b<=1.0001])
    for mt in meta:
        NU=9; NV=5; top=mt['faces'][: (NV+2-1)*(NU-1)*2]+mt['start']
        rows=np.repeat(np.arange(NV+1),(NU-1)*2)
        Q=(P[top][:,None,:,:]*bs[None,:,:,None]).sum(2).reshape(-1,3)
        tri,bar,d=transfer(P,Ts,Q,K=12); f=Ts[tri]
        cp=(P[f]*bar[...,None]).sum(1); n=(N[f]*bar[...,None]).sum(1); n/=np.linalg.norm(n,axis=1,keepdims=True)
        per=((Q-cp)*n).sum(1).reshape(-1,len(bs)); on=per[rows<NV-1].ravel()
        print(sd, mt['f'], 'apoyada: min %.3f p5 %.3f max %.3f mm | borde libre min %.3f'%(on.min()*1e3,np.percentile(on,5)*1e3,on.max()*1e3, per[rows>=NV-1].min()*1e3))
