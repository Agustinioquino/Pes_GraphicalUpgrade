# Referencia MakeHuman (CC0) llevada al marco del torso del juego por PUNTOS DE REFERENCIA (no se usa como malla del juego):
#   escala 1.04 (horquilla del esternon 1.45 -> 1.508), ombligo al del juego (1.124), brazo a 42.5 grados y eje del brazo sobre el
#   eje del brazo del juego (arm.fmdl), profundidad z por minimos cuadrados en el pecho. Salida: nube densa Q + triangulos.
import sys, numpy as np
R="/home/user/Pes_GraphicalUpgrade/tools/fox"; sys.path[:0]=[R+"/torso/modelado",R+"/torso",R]
import torso_modelado as TM
from fmdl import Fmdl, meshes
from scipy.interpolate import PchipInterpolator
from scipy.spatial import cKDTree
ref=sys.argv[1]; out=sys.argv[2]
d=np.load(ref); P=d["P"].astype(float)*1.04; Tr=d["T"]; J={k:v*1.04 for k,v in zip(d["jn"],d["jp"])}
EJE=np.array([0.737,-0.676,0.0]); EJE/=np.linalg.norm(EJE)
A=meshes(Fmdl("med/vivo/arm.fmdl"))[0]["pos"].astype(float); a=A[(A[:,0]>0.25)&(A[:,0]<0.33)&(A[:,1]>1.2)]
t=(a-a.mean(0))@EJE; c0=a.mean(0)                                             # un punto del eje del brazo del juego
# brazo de la referencia: girar a 42.5 grados alrededor del hombro
for s in (1,-1):
    sh=J["l-shoulder" if s>0 else "r-shoulder"]; el=J["l-elbow" if s>0 else "r-elbow"]; v=el-sh
    g=np.radians(np.degrees(np.arctan2(-v[1],abs(v[0])))-42.5)*s
    tt=((P-sh)@(v/np.linalg.norm(v))); w=TM.ss(-0.05,0.07,tt)*(s*P[:,0]>0.05)
    c,sn=np.cos(g),np.sin(g); Q=P-sh; Rz=np.stack([c*Q[:,0]-sn*Q[:,1],sn*Q[:,0]+c*Q[:,1],Q[:,2]],1)+sh; P=P+(Rz-P)*w[:,None]
# eje del brazo de la referencia (centro de los vertices del brazo cerca del hombro) -> corrimiento al eje del juego
sh=J["l-shoulder"]; m=(P[:,0]>0)&(((P-sh)@EJE)>0.08)&(((P-sh)@EJE)<0.16)&(np.linalg.norm((P-sh)-np.outer((P-sh)@EJE,EJE),axis=1)<0.09)
cm=P[m].mean(0); dif=(c0-cm); dif=dif-EJE*(dif@EJE); print("eje del brazo: referencia -> juego, corrimiento (x, y, z) mm:",np.round(dif*1000,1))
# y: ombligo de la referencia (1.054*1.04) -> 1.124; horquilla fija; z despues
ymap=PchipInterpolator([0.5,1.096,1.508,1.9],[0.528,1.124,1.508,1.9]); P[:,1]=ymap(P[:,1])
# hombros: correr la zona del hombro y del brazo para que el eje coincida (suave desde |x| 0.08)
w=TM.ss(0.07,0.19,np.abs(P[:,0])); P[:,0]+=np.sign(P[:,0])*w*dif[0]; P[:,1]+=w*dif[1]*TM.ss(1.25,1.36,P[:,1])
Ph,Fh,_=TM.subdividir(P,Tr); Ph,Fh,_=TM.subdividir(Ph,Fh)
T=TM.cargar("orig/pants_out_sub.fmdl"); K=T["P"][T["idx"]]; Fw=T["inv"][T["F"]]; Fw=Fw[(Fw[:,0]!=Fw[:,1])&(Fw[:,1]!=Fw[:,2])&(Fw[:,0]!=Fw[:,2])]
N=TM.normales(K,Fw)
usa=(np.abs(K[:,0])<0.15)&(K[:,1]>1.22)&(K[:,1]<1.46); sz,tz=1.0,0.03
for it in range(25):
    Q=Ph*[1,1,sz]+[0,0,tz]; dd,ii=cKDTree(Q).query(K[usa]); s=Ph[ii][:,2]; b=K[usa][:,2]
    A_=np.stack([s,np.ones(len(s))],1); sz,tz=np.linalg.lstsq(A_,b,rcond=None)[0]; sz=float(np.clip(sz,0.95,1.15)); tz=float((b-sz*s).mean())
Q=Ph*[1,1,sz]+[0,0,tz]; print("z: escala %.3f corrimiento %.3f | distancia media en el pecho %.1f mm"%(sz,tz,dd.mean()*1000))
tree=cKDTree(Q); dq,ii=tree.query(K); sg=np.sign(((K-Q[ii])*N).sum(1)); h=-sg*dq     # + = la referencia esta mas afuera
np.savez(out,Q=Q.astype(np.float32),Fh=Fh,h=h)
y=K[:,1]; fr=N[:,2]>0.5; es=N[:,2]<-0.5; la=np.abs(N[:,0])>0.7
print("referencia respecto de Konami (mm, + = mas afuera):")
for y0,y1 in ((1.03,1.09),(1.09,1.15),(1.15,1.21),(1.21,1.27),(1.27,1.33),(1.33,1.39),(1.39,1.45),(1.45,1.52)):
    m=(y>y0)&(y<y1)&(np.abs(K[:,0])<0.19); f=lambda q:("%+5.1f"%(h[m&q].mean()*1000)) if (m&q).any() else "  -  "
    print("  y %.2f-%.2f  frente %s  costado %s  espalda %s"%(y0,y1,f(fr),f(la),f(es)))
