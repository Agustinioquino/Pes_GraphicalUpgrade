# Continuidad de color y normal a traves de las costuras del UV de la mano (07/12, captura con "cortes notorios").
import sys; sys.path.insert(0,'/home/user/repo/tools/fox'); sys.path.insert(0,'/home/user/w/scripts')
import numpy as np
from fmdl import Fmdl, meshes
from prev_textura import sample
BSM=np.load(sys.argv[1]).astype(float)/255; NRM=np.load(sys.argv[2]).astype(float)/255
m=meshes(Fmdl(sys.argv[3]))[0]
P=m['pos'].astype(float); UV=m['uv'][:,:2].astype(float); F=m['faces']; N=m['nrm'][:,:3].astype(float); T=m['tan'].astype(float)
S=BSM.shape[0]
# area: mm por texel
a3=np.linalg.norm(np.cross(P[F[:,1]]-P[F[:,0]],P[F[:,2]]-P[F[:,0]]),axis=1)/2
uvp=UV*S; d1=uvp[F[:,1]]-uvp[F[:,0]]; d2=uvp[F[:,2]]-uvp[F[:,0]]; a2=np.abs(d1[:,0]*d2[:,1]-d1[:,1]*d2[:,0])/2
mmtx=np.sqrt(a3/np.maximum(a2,1e-9))*1000
print('mm por texel: mediana %.3f p10 %.3f p90 %.3f'%(np.median(mmtx),np.percentile(mmtx,10),np.percentile(mmtx,90)))
print('area UV de la mano: %.1f %% del atlas; brazo+mano'%(a2.sum()/S/S*100))
q=np.round(P,5); _,wi=np.unique(q,axis=0,return_inverse=True); wi=wi.ravel()
E=np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]); OPP=np.concatenate([F[:,2],F[:,0],F[:,1]])
W=np.sort(wi[E],1); key=W[:,0]*10**7+W[:,1]
o=np.argsort(key,kind='stable'); ks=key[o]; u,st,cn=np.unique(ks,return_index=True,return_counts=True)
res=[]
def side(e,opp,t):
    a,b=e; p=UV[a]+(UV[b]-UV[a])*t; c=UV[opp]
    # 2 texeles hacia adentro de la isla
    d=c-p; d/= max(np.linalg.norm(d)*S,1e-9); d*=2.0
    uv=p+d
    col=sample(BSM,np.array([uv[0]]),np.array([uv[1]]))[0,:3]
    nt=sample(NRM,np.array([uv[0]]),np.array([uv[1]]))[0]; nx,ny=nt[0]*2-1,nt[1]*2-1; nz=np.sqrt(max(0,1-nx*nx-ny*ny))
    n=N[a]+(N[b]-N[a])*t; n/=np.linalg.norm(n); tt=T[a,:3]+(T[b,:3]-T[a,:3])*t; tt-=n*(tt@n); tt/=np.linalg.norm(tt)
    B=np.cross(n,tt)*(-1 if T[a,3]<0 else 1)
    nw=nx*tt+ny*B+nz*n; return col,nw/np.linalg.norm(nw)
for s0,c in zip(st,cn):
    if c!=2: continue
    i0,i1=o[s0],o[s0+1]; e0=E[i0]; e1=E[i1]
    if {tuple(np.round(UV[e0[0]],5)),tuple(np.round(UV[e0[1]],5))}=={tuple(np.round(UV[e1[0]],5)),tuple(np.round(UV[e1[1]],5))}: continue
    # alinear e1 con e0 por posicion
    if wi[e1[0]]!=wi[e0[0]]: e1=e1[::-1]
    dc=[];dn=[]
    for t in (0.25,0.5,0.75):
        c0,n0=side(e0,OPP[i0],t); c1,n1=side(e1,OPP[i1],t)
        dc.append(np.abs(c0-c1).mean()); dn.append(np.degrees(np.arccos(np.clip(n0@n1,-1,1))))
    mid=(P[e0[0]]+P[e0[1]])/2
    res.append((np.mean(dc)*255,np.mean(dn),*mid,np.linalg.norm(P[e0[0]]-P[e0[1]])))
res=np.array(res); np.save(sys.argv[4],res)
print('aristas de costura',len(res),'largo total %.1f cm'%(res[:,5].sum()*100))
for k,nm in ((0,'color (0-255)'),(1,'normal (grados)')):
    v=res[:,k]; print(nm,'mediana %.1f p90 %.1f max %.1f'%(np.median(v),np.percentile(v,90),v.max()))
