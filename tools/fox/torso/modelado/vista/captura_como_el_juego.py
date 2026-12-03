# captura 'como el juego': malla de juego + normal map (nuevo arriba, Konami abajo), con brazos reales, cuello y cabeza generica
import sys, time, numpy as np
R="/home/user/Pes_GraphicalUpgrade/tools/fox"; sys.path[:0]=[R+"/torso/modelado",R+"/torso/escultura",R]
import torso_modelado as TM, torso_hornear as TH, render_soft as RS
from fmdl import Fmdl, meshes
from PIL import Image, ImageDraw, ImageFont
out=sys.argv[1]; niv=int(sys.argv[2]) if len(sys.argv)>2 else 3
src="orig/pants_out_sub.fmdl"; t=time.time(); nk=np.load("tex/nrm.npy").astype(np.float32)
O=TM.modelar(src,0); T=O["T"]; nn,mS,h=TH.hornear(src,nk); nb,_,_=TH.hornear(src,nk,konami_macro=0.55,propio=0.0); print("horneado %.1f s | altura fina: %.2f .. %.2f mm"%(time.time()-t,h.min()*1000,h.max()*1000))
M=meshes(Fmdl(src)); Na=np.concatenate([M[k]["nrm"][:,:3] for k in (1,2,3)]).astype(float); Ta=np.concatenate([M[k]["tan"][:,:3] for k in (1,2,3)]).astype(float)
N1,T1=TH.tangentes_nuevas(T,O["P1"],Na,Ta)
red=lambda a:a.reshape(2048,2,2048,2,2).mean((1,3))
SK=(0.80,0.60,0.50)
nue=[TH.como_el_juego(O["P1"],T["F"],T["UV"],N1,T1,red(nn),niv)]; nub=[TH.como_el_juego(O["P1"],T["F"],T["UV"],N1,T1,red(nb),niv)]; kon=[TH.como_el_juego(T["P"],T["F"],T["UV"],Na,Ta,red(nk),niv)]
nue=[(p,f,SK,n) for p,f,n in nue]; nub=[(p,f,SK,n) for p,f,n in nub]; kon=[(p,f,SK,n) for p,f,n in kon]
def part(f,ks,col):
    Mm=meshes(Fmdl(f)); o=[]
    for k in ks:
        m=Mm[k]
        if m["pos"] is None: continue
        o.append((m["pos"].astype(float),m["faces"].reshape(-1,3),col,None))
    return o
Zp="full/zip/"
ref=part("med/vivo/arm.fmdl",(0,),SK)+part("med/vivo/neck.fmdl",(0,),SK)+part(Zp+"face_high.fmdl",(0,2,4),SK)+part(Zp+"hair_high.fmdl",(0,4),(0.25,0.2,0.17))+part(Zp+"naked_hand_l.fmdl",(0,),SK)+part(Zp+"naked_hand_r.fmdl",(0,),SK)+part("med/vivo/pants_out_sub.fmdl",(0,),(0.2,0.25,0.5))
vistas=[(0,"frente"),(35,"3/4 frente"),(90,"costado"),(145,"3/4 espalda"),(180,"espalda")]
tam=(620,860); fil=[]
for ms in (nue+ref,nub+ref,kon+ref):
    fil.append(np.concatenate([RS.dibujar(ms,y,centro=(0,1.30,0.05),alto=0.86,tam=tam) for y,_ in vistas],1))
img=Image.fromarray((np.concatenate(fil,0)*255).astype(np.uint8)); dr=ImageDraw.Draw(img); f=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",22)
for i,nm in enumerate(("1) NUEVA + DETALLE PROPIO","2) NUEVA + KONAMI SUAVE","3) KONAMI ACTUAL")):
    for j,(y,vn) in enumerate(vistas): dr.text((j*tam[0]+12,i*tam[1]+10),nm if j==0 else vn,font=f,fill=(255,255,255))
img.save(out); print("ok %.1f s"%(time.time()-t))
