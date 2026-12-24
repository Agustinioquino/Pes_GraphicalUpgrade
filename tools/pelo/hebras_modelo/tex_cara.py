# Textura de la cara de Messi: borra la barba y el bigote PINTADOS (queda piel con un 12 % de sombra) y lleva las cejas pintadas
# al color de la barba. Entrada orig/face_bsm_alp.png (del ftex del juego). Salida out/tex/face_bsm_alp.png (+ vista).
import numpy as np, cv2, os
from PIL import Image
os.makedirs('/tmp/mr/out/tex',exist_ok=True)
im=np.array(Image.open('/tmp/mr/orig/face_bsm_alp.png')); rgb=im[...,:3].astype(np.float32); TS=rgb.shape[0]
L=rgb@np.array([0.299,0.587,0.114],np.float32)
skin=cv2.GaussianBlur(np.where(L>110,L,np.median(L[L>110])).astype(np.float32),(0,0),60); dens=np.clip((skin-L)/(0.42*skin),0,1)
U,Vv=np.meshgrid((np.arange(TS)+0.5)/TS,(np.arange(TS)+0.5)/TS); box=lambda u0,u1,v0,v1:((U>u0)&(U<u1)&(Vv>v0)&(Vv<v1))
excl=box(.42,.58,.455,.535)|box(.425,.58,.592,.650)
reg=box(.17,.83,.40,.87)&~excl; reg=cv2.GaussianBlur(reg.astype(np.float32),(0,0),10)
m=np.clip((cv2.GaussianBlur(dens,(0,0),3)-0.05)/0.12,0,1); m=cv2.dilate(m,np.ones((9,9),np.uint8)); m=cv2.GaussianBlur(m,(0,0),4)*reg
# piel de relleno: promedio pesado por "no es pelo", de fino a grueso
w0=(1-np.clip(cv2.dilate(dens,np.ones((7,7),np.uint8))/0.10,0,1))**2*(L>95); fill=np.zeros_like(rgb); got=np.zeros(L.shape,np.float32)
for sg in (12,30,70,160,360):
    ws=cv2.GaussianBlur(w0.astype(np.float32),(0,0),sg); cs=cv2.GaussianBlur(rgb*w0[...,None],(0,0),sg)/np.maximum(ws[...,None],1e-6)
    k=np.clip(ws/0.12,0,1)*(1-got); fill+=cs*k[...,None]; got+=k
fill+=rgb*(1-got)[...,None]*0  # por si quedara algo sin cubrir
fill=np.where(got[...,None]>0.99,fill,fill/np.maximum(got[...,None],1e-6))
# grano de piel: detalle fino de una mejilla limpia, repetido
hp=rgb-cv2.GaussianBlur(rgb,(0,0),3); y0,x0=int(.36*TS),int(.27*TS); patch=hp[y0:y0+160,x0:x0+160]
til=np.tile(np.concatenate([np.concatenate([patch,patch[:,::-1]],1),np.concatenate([patch[::-1],patch[::-1,::-1]],1)],0),(TS//320+1,TS//320+1,1))[:TS,:TS]
clean=fill+til*0.5
shade=1-0.12*np.clip(cv2.GaussianBlur(dens,(0,0),14)*reg,0,1)[...,None]            # 12 % de sombra donde habia barba
new=rgb*(1-m[...,None])+clean*shade*m[...,None]
# cejas al color de la barba
S_=np.load('/tmp/mr/strands_full.npz'); sv=S_['V']; bn=(sv[:,1]<1.655)&(sv[:,2]>0.09); h2=np.array(Image.open('/tmp/mr/orig/hair_parts_bsm.png'))[...,:3].astype(np.float32); u2=S_['UV2'][bn]; cbc=h2[np.clip((u2[:,1]*h2.shape[0]).astype(int),0,h2.shape[0]-1),np.clip((u2[:,0]*h2.shape[1]).astype(int),0,h2.shape[1]-1)].mean(0)
bm=(dens>0.5)&box(.2,.8,.5,.82); cb=0.35*rgb[bm].mean(0)+0.65*cbc; print('color de las tarjetas de barba',cbc.round(0)); br=box(.30,.70,.272,.340); cm=(dens>0.5)&br; cc=rgb[cm].mean(0)
kb=np.clip(dens/0.6,0,1)*cv2.GaussianBlur(br.astype(np.float32),(0,0),8); gain=(cb/cc)[None,None,:]
new=new*(1-kb[...,None])+np.clip(new*gain,0,255)*kb[...,None]
print('color barba',cb.round(0),'cejas antes',cc.round(0),'ganancia',(cb/cc).round(2))
out=im.copy(); out[...,:3]=np.clip(new+0.5,0,255).astype(np.uint8); Image.fromarray(out).save('/tmp/mr/out/tex/face_bsm_alp.png')
print('alfa en la zona de barba: media',im[...,3][m>0.5].mean(),'| pixeles cambiados %.1f %%'%(100*(np.abs(out[...,:3].astype(int)-im[...,:3]).max(-1)>2).mean()))
v=np.hstack([im[int(.22*TS):int(.9*TS),int(.12*TS):int(.88*TS),:3],out[int(.22*TS):int(.9*TS),int(.12*TS):int(.88*TS),:3]]); Image.fromarray(v).resize((v.shape[1]//2,v.shape[0]//2),Image.LANCZOS).save('/tmp/mr/out/tex/antes_despues.png')
