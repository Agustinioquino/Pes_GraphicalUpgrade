import sys, numpy as np, cv2
sys.path.insert(0,'/tmp/mr/scr'); from prev4 import *
from PIL import Image
sc=Scene(['/tmp/mr/strands_full.npz','/tmp/mr/fill.npz'],'/tmp/mr/out/tex/face_bsm_alp.png')
F=sc.F; sk=np.unique(F[(sc.K==0)&(sc.M==0)]); v=sc.V[sk]; e=v[v[:,0]<v[:,0].min()+0.012]; print('oreja',e.mean(0),e.min(0),e.max(0))
W=H=900; dist=0.6; fpx=7000; C=e.mean(0)+np.array([0.012,-0.002,0.012]); R=rotm(-50,-3)
S=sc.proj(R,C,dist,fpx,W,H); zb,tid,bc=rast(S[F,0],S[F,1],S[F,2],sc.UV[F,0],sc.UV[F,1],sc.K,sc.ah,sc.af,W,H,0.35)
b=np.concatenate([bc,1-bc.sum(2,keepdims=True)],2); t=np.maximum(tid,0); f=F[t]; itp=lambda A:A[f[...,0]]*b[...,0:1]+A[f[...,1]]*b[...,1:2]+A[f[...,2]]*b[...,2:3]
uv=itp(sc.UV).astype(np.float32); m=tid>=0; alb=bil(sc.face,uv[...,0],uv[...,1])[...,:3]; alb=np.where(m[...,None],alb,60).astype(np.uint8)
wire=alb.copy(); vis=np.unique(tid[m]); skin=vis[(sc.K[vis]==0)&(sc.M[vis]==0)]
for i in skin:
    p=S[F[i],:2].astype(np.int32); cv2.polylines(wire,[p.reshape(-1,1,2)],True,(0,255,255),1)
N=nz(itp(sc.N)); L=np.array([np.sin(np.deg2rad(-62))*np.cos(np.deg2rad(36)),np.sin(np.deg2rad(36)),np.cos(np.deg2rad(-62))*np.cos(np.deg2rad(36))]); nl=np.clip((N*L).sum(-1),0,1)
# normal de cara (plana) vs interpolada
fn=nz(np.cross(sc.V[F[:,1]]-sc.V[F[:,0]],sc.V[F[:,2]]-sc.V[F[:,0]])); nlf=np.abs((fn[t]*L).sum(-1))
g=lambda a:np.repeat((np.clip(a,0,1)*255).astype(np.uint8)[...,None],3,2)
Image.fromarray(np.hstack([alb,wire,g(nl)])).save('/tmp/mr/real/dbg_oreja.png'); print(len(skin),'triangulos de piel en el cuadro')
