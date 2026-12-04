# captura: torso modelado sobre la malla (alto detalle) + brazos reales de Konami + cuello + cabeza generica; abajo Konami
import sys, time, numpy as np
R="/home/user/Pes_GraphicalUpgrade/tools/fox"; sys.path[:0]=[R+"/torso/modelado",R+"/torso/escultura",R]
import torso_modelado as TM, render_soft as RS
from fmdl import Fmdl, meshes
from PIL import Image, ImageDraw, ImageFont
out=sys.argv[1]; niv=int(sys.argv[2]) if len(sys.argv)>2 else 2; defi=float(sys.argv[3]) if len(sys.argv)>3 else 1.0
t=time.time(); O=TM.modelar("orig/pants_out_sub.fmdl",niv,defi); print("modelado %.1f s"%(time.time()-t), len(O["Ph"]), len(O["Fh"]))
d=np.linalg.norm(O["P1w"]-O["Pw"],axis=1); print("movimiento de la malla de juego: medio %.1f mm, max %.1f mm"%(d.mean()*1000,d.max()*1000))
np.savez("full/modelado.npz",P1=O["P1"],P1w=O["P1w"],Pw=O["Pw"],Fw=O["Fw"])
SK=(0.80,0.60,0.50)
def part(f,ks,col):
    M=meshes(Fmdl(f)); o=[]
    for k in ks:
        m=M[k]
        if m["pos"] is None: continue
        o.append((m["pos"].astype(float),m["faces"].reshape(-1,3),col,None))
    return o
Zp="full/zip/"
ref=part("med/vivo/arm.fmdl",(0,),SK)+part("med/vivo/neck.fmdl",(0,),SK)+part(Zp+"face_high.fmdl",(0,2,4),SK)+part(Zp+"hair_high.fmdl",(0,4),(0.25,0.2,0.17))+part(Zp+"naked_hand_l.fmdl",(0,),SK)+part(Zp+"naked_hand_r.fmdl",(0,),SK)+part("med/vivo/pants_out_sub.fmdl",(0,),(0.2,0.25,0.5))
# Konami con el mismo trato (subdividido, normales lisas) para comparar parejo
Pk,Fk,(Nk,)=O["Pw"],O["Fw"],(TM.normales(O["Pw"],O["Fw"]),)
for _ in range(niv): Pk,Fk,(Nk,)=TM.subdividir(Pk,Fk,(Nk,))
kon=[(Pk,Fk,SK,Nk/np.linalg.norm(Nk,axis=1,keepdims=True))]
nue=[(O["Ph"],O["Fh"],SK,O["Nh"])]
vistas=[(0,"frente"),(35,"3/4 frente"),(90,"costado"),(145,"3/4 espalda"),(180,"espalda")]
tam=(620,860); fil=[]
for ms in (nue+ref,kon+ref):
    fil.append(np.concatenate([RS.dibujar(ms,y,centro=(0,1.30,0.05),alto=0.86,tam=tam) for y,_ in vistas],1))
img=Image.fromarray((np.concatenate(fil,0)*255).astype(np.uint8)); dr=ImageDraw.Draw(img); f=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",22)
for i,nm in enumerate(("TORSO NUEVO (malla de juego + detalle)","Konami (sin su normal map)")):
    for j,(y,vn) in enumerate(vistas): dr.text((j*tam[0]+12,i*tam[1]+10),nm+" - "+vn if j==0 else vn,font=f,fill=(255,255,255))
img.save(out); print("ok %.1f s"%(time.time()-t))
