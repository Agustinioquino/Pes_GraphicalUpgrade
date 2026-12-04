# arma el cuerpo de referencia de MakeHuman (CC0): base + macros de hombre joven, musculo y peso a eleccion -> npz en metros
import sys, numpy as np
R="/home/user/Pes_GraphicalUpgrade/tools/fox"; sys.path[:0]=[R+"/pelvis",R+"/torso/escultura",R]
from mh_fetch import load_obj, load_target
D=sys.argv[1]; tm=float(sys.argv[2]); tw=float(sys.argv[3]); out=sys.argv[4]
V,F,G=load_obj(D+"/base.obj"); n=len(V); T=lambda nm:load_target(D+"/"+nm+".target",n)
u="universal-male-young-%smuscle-%sweight"
V=V+T("caucasian-male-young")+(1-tm)*(1-tw)*T(u%("average","average"))+tm*(1-tw)*T(u%("max","average"))+(1-tm)*tw*T(u%("average","min"))+tm*tw*T(u%("max","min"))
Q=np.array([f for f,g in zip(F,G) if g=="body" and len(f)==4]); Tr=np.concatenate([Q[:,[0,1,2]],Q[:,[0,2,3]]])
used=np.unique(Tr.ravel()); rm=-np.ones(n,int); rm[used]=np.arange(len(used)); P=V[used]*0.1; P[:,1]-=P[:,1].min()
J={}
for f,g in zip(F,G):
    if g and g.startswith("joint-"): J[g[6:]]=(V[np.array(f).ravel()].mean(0)*0.1)
y0=(V[used]*0.1)[:,1].min(); J={k:v-[0,y0,0] for k,v in J.items()}
np.savez(out,P=P,T=rm[Tr],Q=rm[Q],jn=np.array(sorted(J)),jp=np.array([J[k] for k in sorted(J)]))
print("vertices",len(P),"triangulos",len(Tr),"altura %.3f m"%P[:,1].max(),"| x",P[:,0].min().round(3),P[:,0].max().round(3),"z",P[:,2].min().round(3),P[:,2].max().round(3))
for k in ("l-shoulder","r-shoulder","l-elbow","l-hand","neck","spine-1","spine-3","pelvis","l-clavicle","head","l-upper-leg"):
    if k in J: print(k,np.round(J[k],3))
