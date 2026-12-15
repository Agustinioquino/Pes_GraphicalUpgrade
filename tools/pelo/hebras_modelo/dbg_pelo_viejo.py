# que pieza del pelo viejo (no de hebras) deja las manchas oscuras del nacimiento: misma vista con piezas sacadas
import sys, os, numpy as np
sys.path.insert(0,'/tmp/mr/scr')
import prev4
from prev3 import Scene
from PIL import Image
sc=Scene(['/tmp/mr/strands_v5.npz','/tmp/mr/fill_v4.npz'],'/tmp/mr/out/tex/face_bsm_alp.png')
own=np.asarray(Image.open('/tmp/mr/sss2/own/966b8f46d9e7_para_ver.png').convert('RGB')).astype(np.float32)/255; sc.occ=np.ascontiguousarray(own[...,2]); sc.occk=0.55
sc.hmod=2; sc.jit=np.random.default_rng(9).random(len(sc.F)).astype(np.float32)
# conteo de caras por pieza: tex M (0 cara, 1 pelo, 2 ojo), tipo K (0 opaco, 1 alfa pelo, 2 alfa cara)
print('caras por (M,K):',{(int(m),int(k)):int(((sc.M==m)&(sc.K==k)).sum()) for m in (0,1,2) for k in (0,1,2)})
F0,K0,M0,P0=sc.F.copy(),sc.K.copy(),sc.M.copy(),sc.Pv.copy()
# el casquete es la primera pieza con tex pelo: sus caras van antes de las hebras
hair=np.nonzero(M0==1)[0]; ncap=int(sys.argv[1]) if len(sys.argv)>1 else 0
kw=dict(prev4.VIEWS['pelo_contraluz']); kw['fpx']=kw['fpx']*420/760; pass
def run(name,keep):
    sc.F,sc.K,sc.M,sc.Pv=F0[keep],K0[keep],M0[keep],P0[keep]; prev4.prep(sc); sc.jit=np.random.default_rng(9).random(len(sc.F)).astype(np.float32)
    Image.fromarray(prev4.render(sc,W=420,H=420,gion=True,**kw)).save('/tmp/mr/r5/dv_%s.png'%name); print(name,keep.sum())
al=np.ones(len(F0),bool)
run('todo',al); run('sin_cascaras',K0!=2)
cap=np.zeros(len(F0),bool); cap[hair[:ncap]]=True
if ncap: run('sin_casquete',~cap); run('sin_los_dos',(K0!=2)&~cap)
