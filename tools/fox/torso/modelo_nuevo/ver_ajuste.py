import sys, numpy as np
R="/home/user/Pes_GraphicalUpgrade/tools/fox"; sys.path[:0]=[R+"/torso/modelado",R+"/torso/escultura",R]
import torso_modelado as TM, render_soft as RS
from fmdl import Fmdl, meshes
from PIL import Image
d=np.load(sys.argv[1]); Q=d["Q"].astype(float); Fh=d["Fh"]; N=RS.normales(Q,Fh)
if (N*(Q-Q.mean(0))).sum(1).mean()<0: Fh=Fh[:,::-1]; N=-N
T=TM.cargar("orig/pants_out_sub.fmdl"); K=T["P"][T["idx"]]; Fw=T["inv"][T["F"]]
A=meshes(Fmdl("med/vivo/arm.fmdl"))[0]; Nk=meshes(Fmdl("med/vivo/neck.fmdl"))[0]
SK=(0.80,0.60,0.50); GR=(0.55,0.62,0.75); tam=(560,800)
jue=[(K,Fw,SK,None),(A["pos"].astype(float),A["faces"].reshape(-1,3),SK,None),(Nk["pos"].astype(float),Nk["faces"].reshape(-1,3),SK,None)]
filas=[]
for ms in ([(Q,Fh,GR,N)],jue,[(Q,Fh,GR,N)]+jue):
    filas.append(np.concatenate([RS.dibujar(ms,y,centro=(0,1.30,0.03),alto=0.78,tam=tam) for y in (0,35,90,145,180)],1))
Image.fromarray((np.concatenate(filas,0)*255).astype(np.uint8)).save(sys.argv[2])
