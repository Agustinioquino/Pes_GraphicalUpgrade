# pelo v3 vs v4 (mas resolucion) y cejas: 3 vistas con el render de prev4
import sys, numpy as np
sys.path.insert(0,'/tmp/mr/scr'); from prev4 import *
from PIL import Image
tag=sys.argv[1]; S,Fl=sys.argv[2],sys.argv[3]
sc=Scene([S,Fl],'/tmp/mr/out/tex/face_bsm_alp.png'); own=np.asarray(Image.open('/tmp/mr/sss2/own/966b8f46d9e7_para_ver.png').convert('RGB')).astype(np.float32)/255
sc.occ=np.ascontiguousarray(own[...,2]); sc.occk=0.55; prep(sc)
V={'pelo':dict(yaw=-26,pitch=-3,sunAz=-62,sunEl=36,fpx=3300,cy=1.768,cz=0.075),
   'cejas':dict(yaw=10,pitch=-2,sunAz=-38,sunEl=50,fpx=4700,cy=1.716,cz=0.12),
   'cejas_de_costado':dict(yaw=-68,pitch=-2,sunAz=-50,sunEl=42,fpx=5200,cy=1.716,cz=0.115)}
for k,kw in V.items(): Image.fromarray(render(sc,W=640,H=640,**kw)).save('/tmp/mr/real/c_%s_%s.png'%(k,tag)); print(k,tag,flush=True)
