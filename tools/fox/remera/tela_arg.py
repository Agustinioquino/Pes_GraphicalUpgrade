"""Tela de la remera de Argentina (ShirtPattern 2): rebanadas 4 (color + relieve) y 5 (material) de un uni_pattern propio
(uni_pat_arg.ftex, 256x256 x 18, BC7). Escala medida: la trama se repite 80 veces por unidad de UV2 -> 1 tile = 25.4 mm, 0.1 mm por pixel.
Referencia: camiseta authentic de seleccion (poliester reciclado, punto jersey fino de ~0.9 mm + micro perforaciones de ventilacion
en grilla alternada cada ~3.2 mm). Codificacion igual a la del juego (medida en el shader 7e64):
  par (2p):   R = B = factor de color (o0 = color * lerp(R, 0.85, mascara del estampado)), normal x = 2*R*A-1 (Konami guarda A = (x+1)/2 y el producto deja un sesgo de ~-0.12, se respeta), normal y = 2*G-1
  impar (2p+1): R -> brillo especular (o2.y), G -> rugosidad (o2.x), A -> o2.z (se deja como Konami)"""
import sys,numpy as np; sys.path.insert(0,'/home/user/ropa'); import arr
from PIL import Image
N=256; y,x=np.mgrid[0:N,0:N].astype(np.float64)+0.5
WALES,COURSES=28,36                      # columnas y pasadas del punto por tile (0.91 mm x 0.71 mm)
u=x/N*WALES; v=y/N*COURSES
# punto jersey: cada columna son dos patas inclinadas (V); el centro de cada pata sube en el medio de la pasada
fu=u-np.floor(u); fv=v-np.floor(v)
leg=np.where(fu<0.5,fu*2,(1-fu)*2)                      # 0 borde de columna, 1 centro
tilt=(fv-0.5)*0.35*np.where(fu<0.5,1,-1)               # V
h_leg=np.exp(-((np.where(fu<0.5,fu,1-fu)-0.25+tilt*0.5)/0.12)**2)   # cada pata como un cordon
h_course=0.55+0.45*np.sin(np.pi*fv)**0.8               # se hunde entre pasadas
h=h_leg*h_course
# micro perforaciones: grilla alternada cada 32 px (3.2 mm), radio ~2.6 px
P=32; cy=np.floor(y/P); ox=np.where(cy%2==0,0,P/2)
dx=((x-ox)%P)-P/2; dy=(y%P)-P/2; rr=np.hypot(dx,dy)
hole=np.exp(-(rr/2.6)**4)
rim=np.exp(-((rr-3.6)/1.2)**2)*0.25
rng=np.random.default_rng(50)
fib=np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal((N,N)))*np.exp(-(np.add.outer(np.fft.fftfreq(N)**2,np.fft.fftfreq(N)**2))/(2*0.12**2))))
fib=fib/fib.std()
H=h*(1-hole)-0.6*hole+rim+0.06*fib
H=(H-H.mean())
# normal (pendiente en pixeles; fuerza elegida para quedar ~1.5x la trama 2 de Konami)
gx=(np.roll(H,-1,1)-np.roll(H,1,1))/2; gy=(np.roll(H,-1,0)-np.roll(H,1,0))/2
k=0.30
nx=-gx*k; ny=gy*k; nz=np.ones_like(nx); L=np.sqrt(nx*nx+ny*ny+nz*nz); nx/=L; ny/=L; nz/=L
alb=0.885+0.035*np.clip(H/np.abs(H).max(),-1,1)-0.10*hole
spec=np.clip(150+28*np.clip(h-0.5,-1,1)-60*hole+6*fib,0,255)
rough=np.full((N,N),180.0)+10*hole                     # 0.71 (Konami trama 2 = 0.76): poliester un poco mas satinado
def pack_color(nx,ny,alb):
    A=np.clip((nx+1)/2,0,1)   # como Konami: A = x sin dividir por R (el shader multiplica R*A; mismo sesgo que la trama original)
    o=np.zeros(nx.shape+(4,),np.uint8); o[...,0]=o[...,2]=np.round(alb*255); o[...,1]=np.round((ny+1)/2*255); o[...,3]=np.round(A*255); return o
def mips_color():
    n=np.stack([nx,ny,nz],-1); a=alb.copy(); out=[]
    for i in range(7):
        if i>0:
            n=0.25*(n[0::2,0::2]+n[1::2,0::2]+n[0::2,1::2]+n[1::2,1::2]); n/=np.linalg.norm(n,axis=-1,keepdims=True)
            a=0.25*(a[0::2,0::2]+a[1::2,0::2]+a[0::2,1::2]+a[1::2,1::2])
        out.append(pack_color(n[...,0],n[...,1],a))
    return out
def mips_mat(A_const):
    m=np.zeros((N,N,4),np.float64); m[...,0]=spec; m[...,1]=rough; m[...,2]=spec; m[...,3]=A_const; out=[]
    for i in range(7):
        if i>0: m=0.25*(m[0::2,0::2]+m[1::2,0::2]+m[0::2,1::2]+m[1::2,1::2])
        out.append(np.clip(np.round(m),0,255).astype(np.uint8))
    return out
if __name__=='__main__':
    src,dst=sys.argv[1:3]
    t=arr.read(open(src,'rb').read())
    a5=arr.dec(t,5)
    print('konami/global rebanada 5 A media',a5[...,3].mean())
    arr.enc_slice(t,4,mips_color()); arr.enc_slice(t,5,mips_mat(float(np.round(a5[...,3].mean()))))
    open(dst,'wb').write(arr.write(t))
    t2=arr.read(open(dst,'rb').read())
    for s in (4,5):
        b=arr.dec(t2,s); print('rebanada',s,'media',b.reshape(-1,4).mean(0).round(1),'desvio',b.reshape(-1,4).std(0).round(1))
    # vista previa: antes / despues, iluminado de costado, 4 tiles (10 cm)
    def lit(s,tt):
        c=arr.dec(tt,s).astype(np.float64)/255; R=c[...,0]; X=2*R*c[...,3]-1; Y=2*c[...,1]-1; Z=np.sqrt(np.clip(1-X*X-Y*Y,0,1))
        Ld=np.array([-0.6,0.5,0.62]); Ld/=np.linalg.norm(Ld); d=np.clip(X*Ld[0]+Y*Ld[1]+Z*Ld[2],0,1)
        img=R*(0.25+0.85*d); img=np.tile(img,(2,2)); return (np.clip(img,0,1)**(1/2.2)*255).astype(np.uint8)
    t0=arr.read(open(src,'rb').read())
    prev=np.concatenate([lit(4,t0),np.full((512,8),20,np.uint8),lit(4,t2)],1)
    Image.fromarray(prev).resize((prev.shape[1]*2,prev.shape[0]*2),Image.NEAREST).save(sys.argv[3])
    print('ok',dst)
