import sys, numpy as np
sys.path.insert(0,'/tmp/mr/scr'); from prev3 import Scene, render
from PIL import Image, ImageDraw, ImageFont
sc=Scene(['/tmp/mr/strands_full.npz','/tmp/mr/fill.npz'],'/tmp/mr/out/tex/face_bsm_alp.png'); fn=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',20)
own=np.asarray(Image.open('/tmp/mr/sss2/own/966b8f46d9e7_para_ver.png').convert('RGB')).astype(np.float32)/255; sc.occ=np.ascontiguousarray(own[...,2]); sc.occk=0.55
kw=dict(W=640,H=640,dist=0.6,fpx=1900,cy=1.68,cz=0.06,yaw=-28,pitch=-2,sunAz=-150,sunEl=22); out=[]
for cw,lab in ((False,'Cuenta del mod de hoy'),(True,'Propuesta: pesa por como le pega el sol')):
    sc.cosw=cw; im=Image.fromarray(render(sc,**kw)); ImageDraw.Draw(im).text((10,8),lab,fill=(255,255,255),font=fn,stroke_width=2,stroke_fill=(0,0,0)); out.append(np.asarray(im))
Image.fromarray(np.hstack(out)).save(sys.argv[1])
