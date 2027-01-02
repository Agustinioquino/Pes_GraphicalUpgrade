# (02/01/2027 vcc50i) CUELLO DE LA CARA: donde la segunda capa (malla 4, 184 vertices, sin teselar) queda por delante de la piel (malla 0, teselada).
# Solo el redondeo de Phong (y357 0.18, z360 4 cm): no suma el relieve ni la altura HD. Uso: python3 -I cuello_dos_capas.py <face_high.fmdl> <giro> <altura> <salida.png>
import sys,numpy as np
AQUI=__import__('os').path.dirname(__import__('os').path.abspath(__file__)); sys.path[:0]=[AQUI+'/../piernas',AQUI,AQUI+'/..']
from fmdl import Fmdl, meshes
from PIL import Image
from collections import Counter
RING=np.array([[0,1.3854,.0937],[.3194,1.431,.0798],[.7583,1.4715,.0748],[1.1102,1.4866,.0889],[1.241,1.4907,.1015],[1.328,1.4975,.1017],[1.5004,1.5159,.0989],[1.6932,1.5303,.0982],[1.8891,1.5447,.1012],[2.0976,1.55,.106],[2.3377,1.5426,.1033],[2.6673,1.5309,.1015],[3.1416,1.5249,.0934]])
def ringh(p): return p[:,1]-np.interp(np.arctan2(np.abs(p[:,0]),p[:,2]-.0565),RING[:,0],RING[:,1])
f=sys.argv[1]; M=meshes(Fmdl(f)); A=M[0];B=M[4]
print('vertices: piel',A['nvert'],' segunda capa',B['nvert'])
P=A['pos'].astype(float);N=A['nrm'][:,:3].astype(float);N/=np.linalg.norm(N,axis=1,keepdims=True)
t=A['faces'].reshape(-1,3);t=t[(t[:,0]!=t[:,1])&(t[:,1]!=t[:,2])&(t[:,0]!=t[:,2])]
_,w=np.unique(np.round(P,5),axis=0,return_inverse=True); w=w.ravel(); tw=w[t]
e=Counter(tuple(sorted((a,b))) for T in tw for a,b in((T[0],T[1]),(T[1],T[2]),(T[2],T[0])))
bd={v for k,c in e.items() if c==1 for v in k}; W=np.array([0. if w[i] in bd else 1. for i in range(len(P))])
# camara: gira sobre y
yaw=np.radians(float(sys.argv[2])); el=np.radians(float(sys.argv[3]))
fw=np.array([np.sin(yaw)*np.cos(el),np.sin(el),np.cos(yaw)*np.cos(el)]); ri=np.cross([0,1,0],fw); ri/=np.linalg.norm(ri); up=np.cross(fw,ri)
S=6000; W_,H_=1000,900; zb=np.full((H_,W_),-9.); im=np.zeros((H_,W_,3),np.uint8); tot=Counter()
c0=np.array([0,1.47,.1])
n=40; bb=np.array([(i/n,j/n,1-(i+j)/n) for i in range(n+1) for j in range(n+1-i)])
for T in t:
    p=P[T];nn=N[T]; pl=bb@p; pr=sum(bb[:,k:k+1]*(pl-((pl-p[k])@nn[k])[:,None]*nn[k]) for k in range(3))
    s=bb@W[T]*np.clip(ringh(pl)/.04,0,1); s=s*s*(3-2*s) if 0 else bb@W[T]*(lambda x:x*x*(3-2*x))(np.clip(ringh(pl)/.04,0,1))
    d=(pr-pl)*(.18*s)[:,None]; nb=bb@nn; nb/=np.linalg.norm(nb,axis=1,keepdims=True); v=(d*nb).sum(1)*1000
    if (nb@fw).mean()<0: continue
    q=pl-c0; x=(q@ri*S+W_/2).astype(int); y=(H_/2-q@up*S).astype(int); z=q@fw
    for a in range(-5,6):
        for b in range(-5,6):
            X=x+a;Y=y+b; ok=(X>=0)&(X<W_)&(Y>=0)&(Y<H_); ok[ok]&=z[ok]>zb[Y[ok],X[ok]]
            zb[Y[ok],X[ok]]=z[ok]; sh=(nb@np.array([.3,.6,.7])).clip(.25,1)
            col=np.where((v<-0.002)[:,None],np.array([90,50,40]),np.where((v>0.002)[:,None],np.array([235,180,150]),np.array([150,150,190])))*sh[:,None]
            im[Y[ok],X[ok]]=col[ok]
Image.fromarray(im).save(sys.argv[4])
