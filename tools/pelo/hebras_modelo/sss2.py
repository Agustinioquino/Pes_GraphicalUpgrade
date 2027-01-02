# nariz a contraluz baja: mapa de antes vs mejorado
import sys, numpy as np
sys.path.insert(0,'/tmp/mr/scr'); from prev3 import Scene, render
from PIL import Image, ImageDraw, ImageFont
sc=Scene(['/tmp/mr/strands_full.npz','/tmp/mr/fill.npz'],'/tmp/mr/out/tex/face_bsm_alp.png'); fn=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',20); out=[]
for d,lab in (('sss','mapa de antes'),('sss2','mapa mejorado')):
    own=np.asarray(Image.open('/tmp/mr/%s/own/966b8f46d9e7_para_ver.png'%d).convert('RGB')).astype(np.float32)/255
    sc.occ=np.ascontiguousarray(own[...,2]); sc.occk=0.55; sc.thk=np.ascontiguousarray(own[...,0])
    im=Image.fromarray(render(sc,W=640,H=640,dist=0.6,fpx=3000,cy=1.675,cz=0.11,yaw=-38,pitch=-4,sunAz=115,sunEl=10)); ImageDraw.Draw(im).text((10,8),'Sol bajo de atras al costado - '+lab,fill=(255,255,255),font=fn,stroke_width=2,stroke_fill=(0,0,0)); out.append(np.asarray(im))
Image.fromarray(np.hstack(out)).save(sys.argv[1]); print(sys.argv[1])
