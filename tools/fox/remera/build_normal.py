"""Pliegues comunes de la remera (shirts_normal) con costuras, dobladillos y pliegues mas definidos.
Trabaja a 2x (2048x4096) y entrega al tamano original (1024x2048).
uso: build_normal.py <entrada_png 1024x2048 RGBA (x=A,y=G)> <variante: normal|tight> <salida_png>"""
import sys,numpy as np
from PIL import Image
from scipy import ndimage as nd
from scipy.spatial import cKDTree
sys.path.insert(0,'/home/user/ropa'); from rast import rasterize
src,var,dst=sys.argv[1:4]
W,H=2048,4096
if var=='tight':
    items=[('shirt_out_tight',1),('shirt_in_tight',2),('sleeve_short_tight_001',3),('sleeve_long_tight_001',4),('sleeve_glove_tight',7)]
else:
    items=[('shirt_out',1),('shirt_in',2),('sleeve_short_001',3),('sleeve_long_001',4),('sleeve_glove',7)]
ID,P,NR=rasterize(items,W,H)
# ---- escala local mm por texel (u y v por separado)
def scale(axis):
    d=np.linalg.norm(np.diff(P,axis=axis,append=0),axis=2)*1000
    ok=(ID>=0)&(np.roll(ID,-1,axis)==ID)
    d=np.where(ok&(d<5),d,0); w=ok.astype(np.float32)
    s=nd.gaussian_filter(d,8)/np.maximum(nd.gaussian_filter(w,8),1e-3)
    return s
su,sv=scale(1),scale(0)
med=np.median(su[ID>0]); su=np.where(su>0.05,su,med); med=np.median(sv[ID>0]); sv=np.where(sv>0.05,sv,med)
print('mm/px med',np.median(su[ID>0]),np.median(sv[ID>0]))
# ---- bordes de cada isla, clasificados por su pareja en 3D
lab,nl=nd.label(ID>0,structure=np.ones((3,3)))
# el cuello (5) se separa de la remera
lab=np.where(ID==5,nl+1,lab); lab,nl=nd.label(lab>0)  # placeholder, recalculado abajo
isl=np.zeros_like(ID,dtype=np.int32); k=0
for i in [1,2,3,4,5,7]:
    l,n=nd.label(ID==i,structure=np.ones((3,3)))
    for j in range(1,n+1):
        m=l==j
        if m.sum()<2000: continue
        k+=1; isl[m]=k
B=np.zeros_like(isl,bool)
for s in [(0,1),(0,-1),(1,0),(-1,0)]:
    B|=(isl>0)&(np.roll(isl,s,(0,1))!=isl)
by,bx=np.nonzero(B); bp=P[by,bx]; bi=isl[by,bx]; bid=ID[by,bx]
tree=cKDTree(bp)
cls=np.zeros(len(by),np.int8)  # 1 costura, 2 sisa, 3 dobladillo, 4 cuello lado remera, 5 borde del cuello
pairs=tree.query_ball_point(bp,0.006)
for n,(q) in enumerate(pairs):
    q=np.array(q)
    far=q[(np.abs(by[q]-by[n])+np.abs(bx[q]-bx[n]))>60] if len(q) else q
    ids=set(bid[far].tolist())
    me=bid[n]
    if me==5:
        cls[n]=5 if not (ids&{1,2}) else 6   # 6 = costura del cuello lado cuello
    elif me in (1,2):
        if not (ids&{3,4,7}) and P[by[n],bx[n],1]>1.3 and abs(P[by[n],bx[n],0])<0.14: cls[n]=4
        elif ids&{3,4,7}: cls[n]=2
        elif me in ids: cls[n]=1
        else: cls[n]=3
    else:
        if ids&{1,2}: cls[n]=2
        elif me in ids: cls[n]=1
        else: cls[n]=3
for c in range(1,7): print('borde',c,(cls==c).sum())
def dist(c):
    seed=np.zeros_like(B)
    sel=np.isin(cls,c); seed[by[sel],bx[sel]]=True
    if not seed.any(): return np.full(B.shape,1e3,np.float32),None,None
    d,(iy,ix)=nd.distance_transform_edt(~seed,return_indices=True)
    # distancia en mm (aprox. con la escala del texel mas cercano a la direccion)
    dy=(np.arange(H)[:,None]-iy)*sv; dx=(np.arange(W)[None,:]-ix)*su
    dm=np.sqrt(dx*dx+dy*dy).astype(np.float32)
    # solo vale dentro de la misma isla del borde
    same=isl==isl[iy,ix]
    return np.where(same,dm,1e3),iy,ix
g=lambda d,c,w: np.exp(-((d-c)/w)**2)
ss=lambda a,b,x: np.clip((x-a)/(b-a),0,1)**2*(3-2*np.clip((x-a)/(b-a),0,1))
h=np.zeros((H,W),np.float32)
rng=np.random.default_rng(7); LAT=rng.standard_normal((200,200,200)).astype(np.float32)
def noise3(p,cell):   # ruido suave en 3D (mm): los dos lados de la costura leen el mismo punto
    q=(p*1000/cell)+100
    return nd.map_coordinates(LAT,[q[...,0].ravel(),q[...,1].ravel(),q[...,2].ravel()],order=3,mode='wrap').reshape(q.shape[:-1])
def pucker(qy,qx,d,amp):   # fruncido de la costura: ondas a lo largo, se apaga a ~8 mm
    ps=P[qy,qx]; n=0.6*noise3(ps,7)+0.4*noise3(ps,3.5)
    return np.where(d<20,amp*n*np.exp(-d/5.0),0).astype(np.float32)
dseam=np.full((H,W),1e3,np.float32)
d,qy,qx=dist([1]); dseam=np.minimum(dseam,d)   # costura lateral / bajo el brazo: surco + margen doblado debajo (overlock)
h+=-0.6*g(d,0,1.0)+0.45*(1-ss(5,8,d))
h+=pucker(qy,qx,d,0.30)
d2,qy2,qx2=dist([2]); dseam=np.minimum(dseam,d2)   # sisa: surco + margen + pespunte a 6 mm
d=d2; h+=-0.6*g(d,0,1.0)+0.45*(1-ss(6,9,d))-0.3*g(d,7,0.7)
h+=pucker(qy2,qx2,d,0.30)
d,_,_=dist([3])   # dobladillo: canto redondeado, doble tela 22 mm, collareta doble aguja a 15 y 21 mm
h+=-0.55*(1-ss(0,2.5,d))+0.35*(1-ss(20,24,d))-0.24*g(d,15,0.6)-0.24*g(d,21,0.6)
# escote (4): la union con el cuello de Konami es la T del parche del pecho, no la costura real -> no se dibuja (el kit pinta su pespunte)
d,_,_=dist([6])   # cuello lado costura
h+=-0.4*g(d,0,0.9)
d,_,_=dist([5])   # cuello: canto doblado y redondeado (r 2.5 mm)
r=2.5; h+=np.where(d<r,np.sqrt(np.clip(1-(1-d/r)**2,0,1))*r-r,0)*0.6
# costura del hombro: linea donde la espalda se une al frente (z de la cresta del hombro)
for i in ():
    m=(ID==i)&(P[...,1]>1.40)&(np.abs(P[...,0])>0.075)
    if not m.any(): continue
    zr=np.median(P[...,2][m&(P[...,1]>1.47)])
    f=P[...,2]-zr; gy_,gx_=np.gradient(f); gm=np.hypot(gx_/su,gy_/sv)+1e-6  # m por mm
    dsh=np.abs(f)/gm*1.0
    msk=m&(dsh<12); print('hombro',i,'z',round(float(zr),3),msk.sum())
    hs=-0.45*g(dsh,0,0.9)+0.28*(1-ss(4,7,dsh))
    fade=ss(1.40,1.43,P[...,1])
    h+=np.where(msk,hs*fade,0)
    dseam=np.where(msk&(fade>0.5),np.minimum(dseam,dsh),dseam)
h=np.where(isl>0,h,0).astype(np.float32)
# ---- normal original a 2x, pliegues mas definidos
a=np.asarray(Image.open(src).convert('RGBA')).astype(np.float32)/255
ox=a[...,3]*2-1; oy=a[...,1]*2-1
ox=np.asarray(Image.fromarray(ox).resize((W,H),Image.BICUBIC)); oy=np.asarray(Image.fromarray(oy).resize((W,H),Image.BICUBIC))
ins=nd.binary_dilation(isl>0,iterations=6)
def sharpen(c):
    w=ins.astype(np.float32); bl=nd.gaussian_filter(c*w,7)/np.maximum(nd.gaussian_filter(w,7),1e-3)
    return np.where(ins,c+0.7*(c-bl),c)
sx,sy=sharpen(ox),sharpen(oy)
fw=0.15+0.85*ss(2,12,dseam); sx*=fw; sy*=fw
sx=np.clip(sx,-0.9,0.9); sy=np.clip(sy,-0.9,0.9)
sz=np.sqrt(np.clip(1-sx*sx-sy*sy,0.05,1))
# ---- normal de detalle desde la altura (x=-dh/du, y=+dh/dv)
hb=nd.gaussian_filter(h,0.6)
dhx=(np.roll(hb,-1,1)-np.roll(hb,1,1))/2/su; dhy=(np.roll(hb,-1,0)-np.roll(hb,1,0))/2/sv
dx_,dy_=-dhx,dhy; dz=np.ones_like(dx_)
dl=np.sqrt(dx_**2+dy_**2+1); dx_/=dl; dy_/=dl; dz/=dl
# RNM
t=np.stack([sx,sy,sz+1],-1); u=np.stack([-dx_,-dy_,dz],-1)
n=t*(np.sum(t*u,-1,keepdims=True))/t[...,2:3]-u
n/=np.linalg.norm(n,axis=-1,keepdims=True)
# ---- a tamano original
n=n.reshape(H//2,2,W//2,2,3).mean((1,3)); n/=np.linalg.norm(n,axis=-1,keepdims=True)
a0=np.asarray(Image.open(src).convert('RGBA')).copy()
insm=ins.reshape(H//2,2,W//2,2).any((1,3))
out=a0.copy()
out[...,3]=np.where(insm,np.clip(np.round((n[...,0]*0.5+0.5)*255),0,255),a0[...,3])
out[...,1]=np.where(insm,np.clip(np.round((n[...,1]*0.5+0.5)*255),0,255),a0[...,1])
Image.fromarray(out.astype(np.uint8)).save(dst)
np.save(dst.replace('.png','_h.npy'),h.reshape(H//2,2,W//2,2).mean((1,3)))
print('ok',dst)
