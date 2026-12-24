"""(22/12 q6o44g) Caminos del sudor de la vista previa (sudor37.Mojado: cada uno sigue la gravedad sobre la malla de la cara) en una textura para el sudor
del juego (pes_sweat2.hlsli, fila 646 z). La UV de la cara es la misma en todas las caras de PES: sirve para todos los jugadores.
  sudor_juego41.py mojado_messi.npz pes_sweat_paths.dds       (2048, BC7 con mips, 5.6 MB)
R = perfil del camino (0 borde, 1 centro), G = lugar a lo largo (mm / 128), B = con cuanto sudor aparece, A = largo (mm / 128). G, B y A se extienden
fuera del camino (el valor del mas cercano) para que el filtro no mezcle con cero; B y A van
en 32 escalones: el sombreador los redondea y cada camino tiene un solo valor (la gota no tiembla)."""
import sys,os,struct,numpy as np,cv2; from scipy.ndimage import distance_transform_edt; import etcpak
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'../../ojos')); import ftexio
z=np.load(sys.argv[1]); N=2048; mm=float(z['mm']); C=z['c_sudor'].astype(np.float32); n=z['n_sudor']; T=z['t_sudor']
D=np.full((N,N),1e9,np.float32); V=np.zeros((N,N,3),np.float32); yy,xx=np.mgrid[:N,:N].astype(np.float32)
for i in range(len(n)):
    p=C[i,:n[i]]; q31=lambda v:np.round(np.clip(v,0,1)*31)/31; s=np.r_[0,np.cumsum(np.hypot(*(p[1:]-p[:-1]).T))]*mm; L=s[-1]; r0=T[i,3]/2/mm
    for j in range(len(p)-1):
        a,b=p[j],p[j+1]; x0,x1=int(max(min(a[0],b[0])-r0-3,0)),int(min(max(a[0],b[0])+r0+4,N)); y0,y1=int(max(min(a[1],b[1])-r0-3,0)),int(min(max(a[1],b[1])+r0+4,N))
        if x1<=x0 or y1<=y0: continue
        X,Y=xx[y0:y1,x0:x1],yy[y0:y1,x0:x1]; e=b-a; t=np.clip(((X-a[0])*e[0]+(Y-a[1])*e[1])/max(e@e,1e-9),0,1); al=s[j]+t*(s[j+1]-s[j])
        d=np.hypot(X-a[0]-t*e[0],Y-a[1]-t*e[1])/(r0*(0.45+0.55*np.clip(al/12,0,1))); m=d<D[y0:y1,x0:x1]       # arranca fino, como en la vista previa
        D[y0:y1,x0:x1][m]=d[m]; V[y0:y1,x0:x1][m]=np.stack([al/128,np.full_like(al,q31(T[i,0])),np.full_like(al,q31(L/128))],-1)[m]
ix=distance_transform_edt(D>1.4,return_distances=False,return_indices=True); V=V[ix[0],ix[1]]
im=np.empty((N,N,4),np.uint8); im[...,0]=np.round(255*np.clip(1-D**2,0,1)); im[...,1:]=np.round(255*np.clip(V,0,1))
M=ftexio.mips(im,1.0); M=[m for m in M if min(m.shape[:2])>=4]; dat=b''.join(etcpak.compress_bc7(np.ascontiguousarray(m).tobytes(),m.shape[1],m.shape[0]) for m in M)
h=struct.pack('<4sIIIIIII',b'DDS ',124,0xA1007,N,N,N*N,0,len(M))+b'\0'*44+struct.pack('<II4sIIIII',32,4,b'DX10',0,0,0,0,0)+struct.pack('<IIIII',0x401008,0,0,0,0)+struct.pack('<IIIII',98,3,0,1,0)
open(sys.argv[2],'wb').write(h+dat); print(len(n),'caminos, %.1f %% de la UV, largo %.0f a %.0f mm, %d bytes, %d mips'%(100*(im[...,0]>40).mean(),V[...,2].min()*128,V[...,2].max()*128,len(h)+len(dat),len(M)))
from PIL import Image; b=np.asarray(Image.open(sys.argv[2]).convert('RGBA')); k=im[...,0]>40; print('error BC7 por canal',[round(float(np.abs(b[...,c][k].astype(int)-im[...,c][k]).mean()),2) for c in range(4)])
cv2.imwrite(sys.argv[2][:-4]+'_ver.png' if len(sys.argv)<4 else sys.argv[3],cv2.resize((im[...,[3,2,1]]*(im[...,:1]/255.)).astype(np.uint8),(1000,1000),interpolation=cv2.INTER_AREA))
