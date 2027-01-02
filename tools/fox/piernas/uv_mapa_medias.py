# uso: python3 uv_mapa_medias.py  ->  uv_medias.jpg en la carpeta actual
# mapa de calor: tamano en alto de la estampa contra la media normal de Konami, por triangulo, vista de frente
import sys, numpy as np; import os; D=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[D, os.path.dirname(D)]
from fmdl import Fmdl, meshes
from PIL import Image, ImageDraw, ImageFont
K='/home/user/w/piernas/fpk/socks_'; O='/home/user/w/piernas/modelo/out_B/socks_'
F=lambda n: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',n)
def tri(f):
    m=meshes(Fmdl(f))[0]; P=m['pos'].astype(float); U=m['uv'].astype(float); T=m['faces']; T=T[P[T].mean(1)[:,0]>0]
    e1=P[T[:,1]]-P[T[:,0]]; e2=P[T[:,2]]-P[T[:,0]]; d1=U[T[:,1]]-U[T[:,0]]; d2=U[T[:,2]]-U[T[:,0]]; det=d1[:,0]*d2[:,1]-d2[:,0]*d1[:,1]; ok=abs(det)>1e-12; det=np.where(ok,det,1)
    sv=np.linalg.norm((e2*d1[:,:1]-e1*d2[:,:1])/det[:,None],axis=1); A=np.linalg.norm(np.cross(e1,e2),axis=1); return P,T[ok],U[T].mean(1)[ok,1],sv[ok],A[ok]
P,T,v,s,a=tri(K+'middle.fmdl'); lo,hi=v.min(),v.max(); N=14; t=np.clip(((v-lo)/(hi-lo)*N).astype(int),0,N-1); R=np.array([np.exp(np.average(np.log(s[t==k]),weights=a[t==k])) for k in range(N)])
cen=lo+(np.arange(N)+.5)/N*(hi-lo)
def col(r):
    x=np.clip(np.log2(r)/1.5,-1,1); c=np.where(x[:,None]<0,(1+x)[:,None]*np.array([225,225,225])+(-x)[:,None]*np.array([30,90,230]),(1-x)[:,None]*np.array([225,225,225])+x[:,None]*np.array([230,60,40])); return c
L=[('K','short','Konami corta'),('K','middle','Konami normal'),('K','long','Konami larga'),('O','short','Corta'),('O','middle','Normal'),('O','long','Larga'),('O','middle_cuatro','Cuatro agujeros'),('O','middle_doblada','Puño doblado'),('O','middle_pantorrilla','Media pantorrilla'),('O','middle_caida','Caída'),('O','short_enrollada','Enrollada'),('O','short_baja','Baja'),('O','short_tobillera','Tobillera')]
W=230; HH=520; o=Image.new('RGB',(W*7+20,HH*2+150),(24,24,26)); d=ImageDraw.Draw(o)
d.text((16,14),'Tamaño de la estampa de la camiseta en cada media, contra la normal de Konami',font=F(24),fill='white')
for i,(w,n,tx) in enumerate(L):
    P,T,v,s,a=tri((K if w=='K' else O)+n+'.fmdl'); r=s/np.interp(v,cen,R); t=np.clip(((v-lo)/(hi-lo)*40).astype(int),0,39)
    m=np.array([np.exp(np.average(np.log(r[t==k]),weights=a[t==k])) if (t==k).any() else 1 for k in range(40)]); c=col(m[t])
    n_=np.cross(P[T[:,1]]-P[T[:,0]],P[T[:,2]]-P[T[:,0]]); n_/=np.linalg.norm(n_,axis=1)[:,None]+1e-12; z=P[T].mean(1)[:,2]; sh=.62+.38*np.abs(n_[:,2]); c=c*sh[:,None]
    row=0 if i<7 else 1; cx=(i%7)*W+10+W/2; x0=P[T].reshape(-1,3)[:,0].mean(); by=70+HH*(row+1)-50; S=690
    im=Image.new('RGB',(W*2,HH*2),(24,24,26)); q=ImageDraw.Draw(im); X=(P[:,0]-x0)*S*2+W; Y=(HH-50)*2-(P[:,1]-.05)*S*2
    for k in np.argsort(z): q.polygon([(X[j],Y[j]) for j in T[k]],fill=tuple(int(g) for g in c[k]))
    o.paste(im.resize((W,HH),Image.LANCZOS),((i%7)*W+10,66+row*HH)); body=np.exp(np.average(np.log(r),weights=(v>0)*1.0))
    d.text(((i%7)*W+16,66+row*HH+HH-44),tx,font=F(18),fill='white'); mid=np.median(m[6:30]); d.text(((i%7)*W+16,66+row*HH+HH-22),'alto en el medio: %d %%'%round(mid*100),font=F(14),fill=(200,200,200)); print(tx,round(mid*100))
y=HH*2+90
for k in range(600):
    x=(k/599*2-1); d.line((20+k,y,20+k,y+22),fill=tuple(int(g) for g in col(np.array([2**(x*1.5)]))[0]))
d.text((20,y+28),'aplastada',font=F(16),fill='white'); d.text((300,y+28),'igual',font=F(16),fill='white'); d.text((540,y+28),'estirada',font=F(16),fill='white')
o2=Image.new('RGB',(o.width,o.height-150),(24,24,26)); o2.paste(o.crop((0,0,o.width,596)),(0,0)); o2.paste(o.crop((0,746,o.width,o.height)),(0,596)); o=o2
o.save('uv_medias.jpg',quality=90)
