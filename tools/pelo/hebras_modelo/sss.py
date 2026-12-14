# Estudio del SSS de la cara de Messi: 2 vistas x 4 angulos del sol, con el mapa de grosor y la oclusion propios (fila 645).
import sys, numpy as np
sys.path.insert(0,'/tmp/mr/scr'); from prev3 import Scene, render
from PIL import Image, ImageDraw, ImageFont
sc=Scene(['/tmp/mr/strands_full.npz','/tmp/mr/fill.npz'],'/tmp/mr/out/tex/face_bsm_alp.png')
own=np.asarray(Image.open('/tmp/mr/sss2/own/966b8f46d9e7_para_ver.png').convert('RGB')).astype(np.float32)/255
sc.occ=np.ascontiguousarray(own[...,2]); sc.occk=0.55; sc.thk=np.ascontiguousarray(own[...,0])
V=[('Tres cuartos',dict(yaw=-28,pitch=-2)),('Perfil',dict(yaw=-82,pitch=0))]
L=[('sol de frente alto',-15,50),('sol de costado',-95,25),('sol de atras al costado',-150,22),('contraluz',175,28),('sol del otro lado',70,30),('sol rasante de atras',-170,8)]
vi=int(sys.argv[2]); sel=[L[int(i)] for i in sys.argv[3:]]; vn,vk=V[vi]; W=H=640; fn=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',20); out=[]
for name,az,el in sel:
    im=Image.fromarray(render(sc,W=W,H=H,dist=0.6,fpx=1900,cy=1.68,cz=0.06,sunAz=az,sunEl=el,**vk)); ImageDraw.Draw(im).text((10,8),vn+' - '+name,fill=(255,255,255),font=fn,stroke_width=2,stroke_fill=(0,0,0)); out.append(np.asarray(im))
Image.fromarray(np.hstack(out)).save(sys.argv[1]); print(sys.argv[1])
