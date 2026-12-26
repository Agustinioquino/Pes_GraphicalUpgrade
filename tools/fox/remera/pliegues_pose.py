"""Pliegues segun la pose para la remera de Argentina (ShirtPattern 2): textures\\pes_pliegues_remera.dds
Texture2DArray BC5 de 256 x 512 x 5 rebanadas sobre la isla de shirt_out en la UV2 (u 0..0.5, v 0..0.5; ~4 mm por texel).
Cada rebanada = relieve (x = -dh/du, y = +dh/dv, igual que shirts_normal) de UN gesto, ya con su zona; el shader las suma con
la pose de cada jugador que manda la DLL (pliegues.cpp, filas 723..756):
  0 brazo IZQUIERDO arriba (+X): lineas de tension que salen de la axila hacia la cintura, adelante y atras
  1 brazo DERECHO arriba (-X): igual, del otro lado
  2 torso doblado hacia adelante: pliegues horizontales de compresion en la panza (ondulados, no rectos)
  3 torso girado a la izquierda: pliegues en diagonal (pecho y espalda)
  4 torso girado a la derecha: la otra diagonal
Referencias: fotos de juego (axila / costado con brazo levantado, panza al doblarse, torsion al patear)."""
import sys,numpy as np; sys.path.insert(0,'/home/user/ropa')
from rast import rasterize
from scipy import ndimage
W,H=512,1024; CW,CH=256,512
ID,POS,NRM=rasterize([('shirt_out',1)],W,H)
ID=ID[:CH,:CW]; P=POS[:CH,:CW].astype(np.float64); M=ID==1
x,y,z=P[...,0],P[...,1],P[...,2]
cz=0.035; a=np.arctan2(x,z-cz); R=0.15; arc=a*R          # arco alrededor del torso (m), 0 = frente, +pi/2 = costado izq
def ss(e0,e1,v): t=np.clip((v-e0)/(e1-e0),0,1); return t*t*(3-2*t)
def drag(side):
    # axila en el costado: arco = side*pi/2*R, y = 1.36. Lineas radiales hacia abajo (adelante y atras)
    aA=side*np.pi/2*R; yA=1.36
    da=(arc-aA); dy=y-yA
    r=np.hypot(da,dy); phi=np.arctan2(da,-dy)             # 0 = derecho hacia abajo
    sector=ss(1.25,0.75,np.abs(phi))*(dy<0.01)
    w=ss(0.02,0.06,r)*(1-ss(0.17,0.30,r))*sector*ss(0.02,0.08,side*x)
    k=2*np.pi/0.30                                        # una linea cada ~0.30 rad (3.5 cm a 12 cm de la axila)
    prof=1-np.abs(np.sin(0.5*k*phi))                      # cresta fina, valle ancho (tela tirante)
    return 0.0035*w*(prof-0.5)
def flex():
    yy=y+0.006*np.sin(arc/0.07)+0.004*np.sin(arc/0.031+1.3)
    w=ss(0.94,1.02,y)*(1-ss(1.18,1.28,y))*ss(-0.2,0.35,np.cos(a))
    prof=np.abs(np.sin(np.pi*(yy-1.0)/0.032))             # compresion: valles finos, lomos redondos
    return 0.0030*w*(prof-0.6)
def twist(sg):
    s=x*np.sign(np.cos(a))+sg*0.8*(y-1.15)                  # diagonal (se espeja atras para que de la vuelta; x sigue continua en el centro de la espalda)
    s=s+0.004*np.sin(y/0.05)
    w=ss(0.98,1.06,y)*(1-ss(1.30,1.40,y))*(1-ss(0.75,0.95,np.abs(np.sin(a))))
    prof=np.cos(2*np.pi*s/0.055)
    return 0.0028*w*prof
HS=[drag(1),drag(-1),flex(),twist(1),twist(-1)]
# pendiente por metro a lo largo de u y v (dP/du por texel medido en la malla)
def grad(Hh):
    Hh=np.where(M,Hh,0.0)
    du=np.zeros_like(Hh); dv=np.zeros_like(Hh)
    Pu=np.zeros(M.shape); Pv=np.zeros(M.shape)
    ok_u=M[:,2:]&M[:,:-2]; ok_v=M[2:,:]&M[:-2,:]
    lu=np.linalg.norm(P[:,2:]-P[:,:-2],axis=-1); lv=np.linalg.norm(P[2:,:]-P[:-2,:],axis=-1)
    du[:,1:-1]=np.where(ok_u&(lu>1e-5),(Hh[:,2:]-Hh[:,:-2])/np.maximum(lu,1e-5),0)
    dv[1:-1,:]=np.where(ok_v&(lv>1e-5),(Hh[2:,:]-Hh[:-2,:])/np.maximum(lv,1e-5),0)
    return -du, dv
def dilate(v):   # sangrado de 6 texeles hacia afuera de la isla (filtrado / mips), con el valor del vecino mas cercano
    idx=ndimage.distance_transform_edt(~M,return_distances=True,return_indices=True)
    d,(iy,ix)=idx; o=v[iy,ix]; return np.where(d<=6,o,0.0)
slices=[]
for Hh in HS:
    gx,gy=grad(Hh); gx=dilate(np.where(M,gx,0)); gy=dilate(np.where(M,gy,0))
    gx=np.clip(gx,-0.6,0.6); gy=np.clip(gy,-0.6,0.6)
    slices.append(np.stack([gx,gy],-1))
    print('rebanada',len(slices)-1,'pendiente max %.2f media en zona %.3f'%(np.abs(np.stack([gx,gy])).max(), np.abs(gx[np.abs(Hh)>1e-5]).mean() if (np.abs(Hh)>1e-5).any() else 0))
import struct,etcpak,os
def mips_of(s):
    out=[]; v=s.copy()
    while True:
        u=np.zeros(v.shape[:2]+(4,),np.uint8); u[...,0]=np.clip(np.round((v[...,0]*0.5+0.5)*255),0,255); u[...,1]=np.clip(np.round((v[...,1]*0.5+0.5)*255),0,255); u[...,3]=255
        out.append(u)
        if v.shape[0]<=4 or v.shape[1]<=4: break
        v=0.25*(v[0::2,0::2]+v[1::2,0::2]+v[0::2,1::2]+v[1::2,1::2])
    return out
def write_dds_array(path,arr_mips):
    h,w=arr_mips[0][0].shape[:2]; nm=len(arr_mips[0]); body=bytearray()
    for mips in arr_mips:
        for m in mips:
            mh,mw=m.shape[:2]; body+=etcpak.compress_bc5(np.ascontiguousarray(m).tobytes(),mw,mh)
    flags=0x1|0x2|0x4|0x1000|0x20000|0x80000
    hdr=struct.pack('<4sIIIIIII',b'DDS ',124,flags,h,w,(w//4)*(h//4)*16,0,nm)+b'\0'*44
    hdr+=struct.pack('<II4sIIIII',32,0x4,b'DX10',0,0,0,0,0)
    hdr+=struct.pack('<IIIII',0x1000|0x400000|0x8,0,0,0,0)
    hdr+=struct.pack('<IIIII',83,3,0,len(arr_mips),0)        # BC5_UNORM, TEXTURE2D, arraySize
    open(path,'wb').write(hdr+body)
os.makedirs('/home/user/ropa/out/tex',exist_ok=True)
write_dds_array('/home/user/ropa/out/tex/pes_pliegues_remera.dds',[mips_of(s) for s in slices])
# vista: relieve iluminado de cada gesto sobre la isla
from PIL import Image
L=np.array([-0.5,0.6,0.62]); L/=np.linalg.norm(L); row=[]
for s in slices:
    n=np.dstack([s[...,0],s[...,1],np.ones(s.shape[:2])]); n/=np.linalg.norm(n,axis=-1,keepdims=True)
    lit=np.clip(n@L,0,1); img=np.where(M,0.25+0.75*lit,0.08); row.append((img*255).astype(np.uint8)); row.append(np.full((CH,6),30,np.uint8))
Image.fromarray(np.concatenate(row,1)).save('/home/user/ropa/work/pliegues_pose_isla.png')
print('ok', os.path.getsize('/home/user/ropa/out/tex/pes_pliegues_remera.dds'))
