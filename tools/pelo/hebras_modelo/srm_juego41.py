"""(22/12 q6o44g) Mapa de brillo (R) y aspereza (G) de la cara para el juego = el de la vista previa v41 (zonas de piel_detalle.py: RZONA y ZBRILLO,
labios v35) + el detalle fino del mapa que Agustin pidio el 15/12 (456E1733), que no se pisa: se le toma lo que cambia en menos de 1 mm.
  srm_juego41.py face_srm_original.ftex face_srm_v35.png face_srm_15dic.ftex carpeta_texturas_mod salida.ftex
Donde el mapa del 15/12 no toco nada (pelo, cejas y barba pintados) va solo la zona, sin detalle fino (con otra mezcla quedaba un escalon de aspereza
debajo del menton). B y A no cambian."""
import sys,os,numpy as np,cv2; AQ=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,AQ+'/../../ojos'); import ftexio; from PIL import Image
f0,b0=ftexio.load(sys.argv[1]); a=np.asarray(Image.open(sys.argv[2]).convert('RGBA')).astype(np.float32); d=ftexio.load(sys.argv[3])[1].astype(np.float32); H,W=a.shape[:2]
z=lambda n:cv2.resize(np.asarray(Image.open(os.path.join(sys.argv[4],n)).convert('RGBA')).astype(np.float32)/255,(W,H),interpolation=cv2.INTER_LINEAR)
g1,g2=z('pes_face_pores.dds'),z('pes_face_pores2.dds'); rem=np.ones((H,W),np.float32); w={}      # mismo reparto de zonas que piel_detalle.detalle
for k,m in(('L',1-g2[...,3]),('N',g2[...,2]),('C',g1[...,3]),('F',g2[...,0]+0.5*g2[...,1]),('G',g1[...,1]+0.5*g2[...,1])): w[k]=np.clip(m,0,1)*rem; rem=rem-w[k]
w['R']=np.maximum(rem,0); O='RGFCLN'; mez=lambda v:sum(w[k]*x for k,x in zip(O,v)); rz=mez((1.12,0.86,1.02,0.96,0.70,1.15)); zb=mez((0.86,1.24,1.02,1.12,1.25,0.90))
R=np.maximum(a[...,0]/127.5,0.9*w['L'])*(1+0.25*np.clip(1-rz,0,0.4))*zb*127.5; G=a[...,1]*rz*(1+0.22*(0.5-g1[...,0]))
piel=cv2.GaussianBlur((np.abs(d[...,:2]-b0[...,:2]).max(-1)>0.5).astype(np.float32),(0,0),4); piel=np.clip((piel-0.3)/0.5,0,1)
fino=lambda c:np.clip((c+8)/(cv2.GaussianBlur(c,(0,0),6)+8),0.75,1.3); out=a.copy()
for i,X in((0,R),(1,G)): out[...,i]=X*(1+(fino(d[...,i])-1)*piel)
im=np.round(np.clip(out,0,255)).astype(np.uint8); im[...,2:]=b0[...,2:]
ftexio.save(f0,im,sys.argv[5],fmt=11,mipcount=len(f0.mips),gama=1.0); f,b=ftexio.load(sys.argv[5]); print(f.w,f.h,len(f.mips),'piel %.2f, error de guardado %.2f'%(piel.mean(),np.abs(b[...,:2].astype(int)-im[...,:2]).mean()))
for k in O:
    m=(w[k]>0.6)&(piel>0.8); print(k,'n %7d | brillo: original %3.0f, 15/12 %3.0f, vista previa %3.0f, nuevo %3.0f | aspereza: %3.0f %3.0f %3.0f %3.0f'%(m.sum(),*[x[m].mean() if m.any() else 0 for x in(b0[...,0].astype(float),d[...,0],R,out[...,0],b0[...,1].astype(float),d[...,1],G,out[...,1])]))
v=lambda c:cv2.applyColorMap(np.clip(c,0,255).astype(np.uint8),cv2.COLORMAP_VIRIDIS); s=lambda i:cv2.resize(i,(700,700),interpolation=cv2.INTER_AREA)
cv2.imwrite(sys.argv[5][:-5]+'_ver.png',np.vstack([np.hstack([s(v(x[...,i])) for x in(b0.astype(np.float32),d,out)]) for i in(0,1)]))
