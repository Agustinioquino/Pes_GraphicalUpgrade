# nariz con el sol bajo de atras al costado: cuenta de antes (mal) vs cuenta del mod, con el dibujo de donde viene el sol
import sys, numpy as np, math
sys.path.insert(0,'/tmp/mr/scr'); import prev3
from prev3 import Scene, render
from PIL import Image, ImageDraw, ImageFont
def rosa(im,yaw,az,x0,y0,r=62):
    d=ImageDraw.Draw(im,'RGBA'); fn=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',14)
    d.rectangle([x0-r-58,y0-r-58,x0+r+58,y0+r+62],fill=(0,0,0,150))
    d.ellipse([x0-30,y0-36,x0+30,y0+36],fill=(205,165,140,255)); d.polygon([(x0-8,y0+33),(x0+8,y0+33),(x0,y0+50)],fill=(205,165,140,255))
    d.text((x0-22,y0-10),'cabeza',fill=(40,30,25,255),font=fn)
    def punta(a,lab,col,rr):
        t=math.radians(a); px=x0+math.sin(t)*rr; py=y0+math.cos(t)*rr; qx=x0+math.sin(t)*44; qy=y0+math.cos(t)*44
        d.line([(px,py),(qx,qy)],fill=col,width=4); ux,uy=(qx-px)/math.hypot(qx-px,qy-py),(qy-py)/math.hypot(qx-px,qy-py)
        d.polygon([(qx,qy),(qx-ux*12-uy*7,qy-uy*12+ux*7),(qx-ux*12+uy*7,qy-uy*12-ux*7)],fill=col)
        d.text((px-22+math.sin(t)*14,py-8+math.cos(t)*14),lab,fill=col,font=fn)
    punta(az,'SOL',(255,220,60,255),r+22); punta(yaw,'camara',(120,200,255,255),r+22)
    d.text((x0-r-52,y0+r+42),'visto desde arriba, nariz abajo',fill=(255,255,255,255),font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',12))
sc=Scene(['/tmp/mr/strands_full.npz','/tmp/mr/fill.npz'],'/tmp/mr/out/tex/face_bsm_alp.png'); fn=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',20); out=[]
own=np.asarray(Image.open('/tmp/mr/sss2/own/966b8f46d9e7_para_ver.png').convert('RGB')).astype(np.float32)/255
sc.occ=np.ascontiguousarray(own[...,2]); sc.occk=0.55
kw=dict(W=640,H=640,dist=0.6,fpx=3000,cy=1.675,cz=0.11,yaw=-38,pitch=-4,sunAz=115,sunEl=10)
old=Image.open('/mnt/project-files/instalar/20261214_messi_mapas_piel/sss_nariz_mapa_de_antes_y_mejorado.png').convert('RGB').crop((640,0,1280,640))
d=ImageDraw.Draw(old); d.rectangle([0,0,640,40],fill=(40,40,40)); d.text((10,8),'Lo que te mande (cuenta mia, MAL)',fill=(255,150,150),font=fn,stroke_width=2,stroke_fill=(0,0,0)); out.append(np.asarray(old))
im=Image.fromarray(render(sc,**kw)); d=ImageDraw.Draw(im); d.text((10,8),'Corregido (misma cuenta del mod en partido)',fill=(255,255,255),font=fn,stroke_width=2,stroke_fill=(0,0,0)); rosa(im,kw['yaw'],kw['sunAz'],130,500); out.append(np.asarray(im))
kw2=dict(kw,yaw=8,pitch=-3,fpx=2300,cy=1.67,cz=0.09)
im=Image.fromarray(render(sc,**kw2)); d=ImageDraw.Draw(im); d.text((10,8),'Corregido, mismo sol, visto de frente',fill=(255,255,255),font=fn,stroke_width=2,stroke_fill=(0,0,0)); rosa(im,kw2['yaw'],kw2['sunAz'],130,500); out.append(np.asarray(im))
Image.fromarray(np.hstack(out)).save(sys.argv[1]); print(sys.argv[1])
