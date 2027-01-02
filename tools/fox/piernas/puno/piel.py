# piel de la pierna con las texturas del juego: hoy / venas segun esfuerzo / grano suave (cuenta propia de luz, NO es el juego)
import numpy as np, sys
H='/home/user/Pes_GraphicalUpgrade/tools/fox/piernas'; sys.path[:0]=[H,H+'/..',H+'/../..',H+'/../../torsobody']
from ftex import Ftex; import make_texture_pack as MTP
from PIL import Image, ImageDraw, ImageFont
D='/home/user/w/piernas/modelo/'
N=np.load('nrm_vivo.npy').astype(np.float32)/255*2-1
b=open(D+'tex_juego/pes_veins_thigh.dds','rb').read(); V=np.frombuffer(b,np.uint8,2048*2048*4,148).reshape(2048,2048,4).astype(np.float32)/255
C=MTP.decode(Ftex(open(D+'tex_juego/thigh_3_bsm.ftex','rb').read())).astype(np.float32); C=C/255 if C.max()>1.5 else C
den=V[...,2]; k=256; m=den.reshape(8,k,8,k).mean((1,3)); print(np.round(m,3))
def mip(x,n):
    for _ in range(n): x=x.reshape(x.shape[0]//2,2,x.shape[1]//2,2,-1).mean((1,3))
    return x
r,c=np.unravel_index(m.argmax(),m.shape); r0,c0=r*512,c*512; print(r0,c0)
r0,c0=1024,1536; W=slice(1024,1664),slice(1536,1920)
n=N[W]; col=C[W][...,:3]; v=V[r0//2:r0//2+n.shape[0]//2,c0//2:c0//2+n.shape[1]//2]
up=lambda x,s:np.asarray(np.repeat(np.repeat(x,s,0),s,1))
def suave(x,q):
    y=[np.asarray(Image.fromarray(q[...,i]).resize((x.shape[1],x.shape[0]),Image.BICUBIC)) for i in range(q.shape[-1])]; return np.stack(y,-1)
n1=mip(n,1); c1=mip(col,1); g=suave(n1,mip(n,3))
def luz(vk,gk):
    xy=n1*(1-gk)+g*gk+vk*(v[...,:2]*2-1); z=np.sqrt(np.clip(1-(xy**2).sum(-1),.02,1)); L=np.array([.72,.35,.60]);L/=np.linalg.norm(L)
    d=np.clip(xy[...,0]*L[0]+xy[...,1]*L[1]+z*L[2],0,1); h=L+np.array([0,0,1]);h/=np.linalg.norm(h); s=np.clip(xy[...,0]*h[0]+xy[...,1]*h[1]+z*h[2],0,1)**28
    a=c1**2.2*(1.5*d+.35)[...,None]+.09*s[...,None]; return (np.clip(a,0,1)**(1/2.2)*255).astype(np.uint8)
f=lambda s:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',s)
P=[('HOY: venas a fondo siempre',1,0),('VENAS EN REPOSO',.15,0),('VENAS, ESFUERZO MÁXIMO',.75,0),('REPOSO + PIEL MÁS SUAVE',.15,.5)]
S=n1.shape[0]; T=1000; o=Image.new('RGB',(4*(T*3//5)+50,T+90),(24,25,28)); d=ImageDraw.Draw(o)
d.text((10,8),'Piel de la pierna: texturas del juego con una luz de prueba, no es una captura del juego',font=f(18),fill=(235,235,235))
for i,(t,a,q) in enumerate(P): o.paste(Image.fromarray(luz(a,q)).resize((T*3//5,T),Image.LANCZOS),(10+i*(T*3//5+10),80)); d.text((14+i*(T*3//5+10),48),t,font=f(15),fill=(255,190,90) if i==0 else (140,225,140))
o.save('piel_venas.png'); print(o.size)
