"""Remera nueva sobre la malla de Konami: misma topologia, UV, pesos; cambia la caida (puentea huecos, cae recta del pecho,
apoya en hombros). Devuelve posiciones nuevas para shirt_out / shirt_in y un campo de desplazamiento para las mangas."""
import sys,numpy as np; sys.path.insert(0,'/home/user/ropa')
from fm import meshes_all
from scipy.spatial import cKDTree, ConvexHull
from scipy import ndimage as nd
O='/home/user/ropa/base/orig/Asset/model/character/uniform/nocloth/#Win/'
f,bm=meshes_all('/home/user/ropa/base/body/cuerpo_u_1.fmdl')
BP=np.concatenate([m['attrs'][0] for m in bm[1:4]]); BP=BP[np.abs(BP[:,0])<0.165]      # solo torso (las mallas 1-2 traen hombro y brazo alto)
BPa=np.concatenate([m['attrs'][0] for m in bm[1:]])
BNa=np.concatenate([m['attrs'][2][:,:3] for m in bm[1:]]); BNa/=np.linalg.norm(BNa,axis=1,keepdims=True)
YS=np.arange(0.98,1.56,0.01); NA=144; ANG=np.linspace(-np.pi,np.pi,NA,endpoint=False)
def ss(a,b,x): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
# ---- casco convexo por rebanada (en x z) alrededor de un eje
CEN=np.zeros((len(YS),2)); R=np.zeros((len(YS),NA))
for i,y in enumerate(YS):
    s=np.abs(BP[:,1]-y)<0.008; q=BP[s][:,[0,2]]
    if len(q)<10: R[i]=np.nan; continue
    c=np.array([0.0,(q[:,1].min()+q[:,1].max())/2]); CEN[i]=c
    h=q[ConvexHull(q).vertices]; v=h-c
    # radio del casco en cada direccion (interseccion rayo-poligono)
    for j,a in enumerate(ANG):
        d=np.array([np.sin(a),np.cos(a)])   # a=0 -> +z (frente), a=pi/2 -> +x
        best=0
        for k in range(len(v)):
            p0=v[k]; p1=v[(k+1)%len(v)]; e=p1-p0
            M=np.array([d,-e]).T
            if abs(np.linalg.det(M))<1e-12: continue
            t,u=np.linalg.solve(M,p0)
            if t>0 and -1e-6<=u<=1+1e-6: best=max(best,t)
        R[i,j]=best
# rellenar arriba/abajo
ok=~np.isnan(R[:,0]); R=R[ok]; CEN=CEN[ok]; YS=YS[ok]
CEN[:,1]=nd.gaussian_filter1d(CEN[:,1],3,mode='nearest')
# ---- caida vertical: debajo del pico del pecho / omoplatos la tela no se mete (pendiente maxima k por lado)
Rd=R.copy()
fr=np.cos(ANG)   # 1 frente, -1 espalda, 0 costados
kmax=0.10+0.45*(1-np.abs(fr))      # metros por metro: frente/espalda casi recto, costados entallan
for i in range(len(YS)-2,-1,-1):
    Rd[i]=np.maximum(Rd[i],Rd[i+1]-kmax*0.01)
Rd=nd.gaussian_filter(Rd,(1.0,1.5),mode=('nearest','wrap'))
def ease_mm(y,a):
    e=np.interp(y,[0.90,0.98,1.10,1.25,1.33,1.42,1.60],[24,20,15,9,6,4,4])
    return e
def interp_r(y,a):
    i=np.clip(np.interp(y,YS,np.arange(len(YS))),0,len(YS)-1)
    j=(a+np.pi)/(2*np.pi)*NA
    from scipy.ndimage import map_coordinates
    r=map_coordinates(Rd,[i,j],order=1,mode='wrap')
    cz=np.interp(y,YS,CEN[:,1])
    return r,cz
def reshape(P,N):
    y=P[:,1]
    cz=np.interp(y,YS,CEN[:,1])
    a=np.arctan2(P[:,0],P[:,2]-cz)
    r,_=interp_r(np.clip(y,YS[0],YS[-1]),a)
    flare=np.clip(YS[0]-y,0,None)*0.12
    rt=r+ease_mm(y,a)/1000+flare
    d=np.stack([np.sin(a),np.zeros_like(a),np.cos(a)],1)
    Q=P.copy(); Q[:,0]=np.sin(a)*rt; Q[:,2]=cz+np.cos(a)*rt
    # arriba (hombros / sisa / escote): en vez de radial, acercar por la normal a la holgura objetivo
    tree=cKDTree(BPa); dd,k=tree.query(P,k=4)
    sgn=np.einsum('nkj,nkj->nk',P[:,None,:]-BPa[k],BNa[k]); w=1/(dd+1e-4); cur=(sgn*w).sum(1)/w.sum(1)
    Nn=N/np.linalg.norm(N,axis=1,keepdims=True)
    Qn=P-Nn*np.clip(cur-ease_mm(y,a)/1000,-0.002,0.02)[:,None]
    wr=1-ss(1.30,1.38,y)            # radial abajo, normal arriba
    Q=Q*wr[:,None]+Qn*(1-wr)[:,None]
    # abajo del cuerpo (cadera, short debajo): no achicar mas de 12 mm respecto de Konami
    rk=np.hypot(P[:,0],P[:,2]-cz); rq=np.hypot(Q[:,0],Q[:,2]-cz)
    lim=np.where(y<1.08,np.clip(rq,rk-0.012,rk),rq)
    lim=np.where(y<1.30,lim,rq)
    sc=np.where(rq>1e-6,lim/np.maximum(rq,1e-6),1)
    Q[:,0]*=sc; Q[:,2]=cz+(Q[:,2]-cz)*sc
    # el borde del escote (donde se sueldan los 130 cuellos, incluida la T del pecho) no se mueve
    if NECK is not None:
        dn,_=cKDTree(NECK).query(P); keep=1-ss(0.0,0.045,dn)
        Q=Q*(1-keep)[:,None]+P*keep[:,None]
    # nunca menos de 3 mm sobre la piel (axila)
    for it in range(3):
        dd,k=tree.query(Q,k=4); sg=np.einsum('nkj,nkj->nk',Q[:,None,:]-BPa[k],BNa[k]); w=1/(dd+1e-4); e=(sg*w).sum(1)/w.sum(1)
        nb=(BNa[k]*w[...,None]).sum(1); nb/=np.linalg.norm(nb,axis=1,keepdims=True)
        Q=Q+nb*np.clip(0.003-e,0,0.01)[:,None]
    # remera afuera: siempre 5 mm por fuera de la cintura del short (pants_out_sub del common_package vivo)
    if PANTS is not None:
        SP,SN=PANTS; ts=cKDTree(SP)
        for it in range(4):
            dd,k=ts.query(Q,k=4); sg=np.einsum('nkj,nkj->nk',Q[:,None,:]-SP[k],SN[k]); w=1/(dd+1e-4); e=(sg*w).sum(1)/w.sum(1)
            nb=(SN[k]*w[...,None]).sum(1); nb/=np.linalg.norm(nb,axis=1,keepdims=True)
            g=(dd[:,0]<0.06)*(1-ss(1.06,1.12,Q[:,1]))
            Q=Q+nb*(np.clip(0.005-e,0,0.03)*g)[:,None]
    return Q
PANTS=None
NECK=None
def neck_border(ms):
    from collections import Counter
    pts=[]
    for m in ms:
        e=Counter()
        for t in m['faces']:
            for a,b in ((t[0],t[1]),(t[1],t[2]),(t[2],t[0])): e[(min(a,b),max(a,b))]+=1
        v=sorted({x for k,c in e.items() if c==1 for x in k}); P=m['attrs'][0][v]
        pts.append(P[(P[:,1]>1.30)&(np.abs(P[:,0])<0.14)])
    return np.concatenate(pts)
def load(nm):
    f,ms=meshes_all(O+nm+'.fmdl'); return ms
if __name__=='__main__':
    import pickle
    res={}
    for nm in ['shirt_out','shirt_in']:
        if nm=='shirt_out':
            pm=meshes_all('/home/user/ropa/base/cpkg/pants_out_sub.fmdl')[1][0]; pn=pm['attrs'][2][:,:3]
            PANTS=(pm['attrs'][0],pn/np.linalg.norm(pn,axis=1,keepdims=True))
        else: PANTS=None
        ms=load(nm); NECK=neck_border(ms); print(nm,'borde escote',len(NECK),NECK[:,1].min().round(3)); res[nm]=[reshape(m['attrs'][0],m['attrs'][2][:,:3]) for m in ms]
    pickle.dump(res,open('/home/user/ropa/work/drape.pkl','wb'))
    sys.path.insert(0,'/home/user/ropa'); from fit import ease
    for nm in res:
        for i,Q in enumerate(res[nm]):
            e=ease(Q)*1000; print(nm,i,'holgura p5/50/95',np.percentile(e,[5,50,95]).round(1),'dentro',(e<0).sum())
