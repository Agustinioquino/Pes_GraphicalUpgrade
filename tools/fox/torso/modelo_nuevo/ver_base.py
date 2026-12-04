# pasada 1: forma base nueva (arriba) y Konami (abajo), con brazos reales, cuello y cabeza generica; sin normal map (solo forma)
import sys, numpy as np
R="/home/user/Pes_GraphicalUpgrade/tools/fox"; sys.path[:0]=[R+"/torso/modelado",R+"/torso/escultura",R]
import torso_modelado as TM, render_soft as RS
from fmdl import Fmdl, meshes
from PIL import Image, ImageDraw, ImageFont
d=np.load(sys.argv[1]); out=sys.argv[2]; SK=(0.80,0.60,0.50)
def liso(P,F,n=2):
    N=TM.normales(P,F)
    for _ in range(n): P,F,(N,)=TM.subdividir(P,F,(N,))
    return (P,F,SK,N/np.linalg.norm(N,axis=1,keepdims=True))
def part(f,ks,col):
    o=[]
    for k in ks:
        m=meshes(Fmdl(f))[k]
        if m["pos"] is not None: o.append((m["pos"].astype(float),m["faces"].reshape(-1,3),col,None))
    return o
Zp="full/zip/"
ref=part("med/vivo/arm.fmdl",(0,),SK)+part("med/vivo/neck.fmdl",(0,),SK)+part(Zp+"face_high.fmdl",(0,2,4),SK)+part(Zp+"hair_high.fmdl",(0,4),(0.25,0.2,0.17))+part(Zp+"naked_hand_l.fmdl",(0,),SK)+part(Zp+"naked_hand_r.fmdl",(0,),SK)+part("med/vivo/pants_out_sub.fmdl",(0,),(0.2,0.25,0.5))
vistas=[(0,"frente"),(35,"3/4 frente"),(90,"costado"),(145,"3/4 espalda"),(180,"espalda")]; tam=(620,860); fil=[]
for ms in ([liso(d["Pw"],d["Fw"])]+ref,[liso(d["Kw"],d["Fw"])]+ref):
    fil.append(np.concatenate([RS.dibujar(ms,y,centro=(0,1.30,0.05),alto=0.86,tam=tam) for y,_ in vistas],1))
img=Image.fromarray((np.concatenate(fil,0)*255).astype(np.uint8)); dr=ImageDraw.Draw(img); f=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",22)
for i,nm in enumerate(("FORMA BASE NUEVA (pasada 1)","KONAMI (solo forma)")):
    for j,(y,vn) in enumerate(vistas): dr.text((j*tam[0]+12,i*tam[1]+10),nm if j==0 else vn,font=f,fill=(255,255,255))
img.save(out)
