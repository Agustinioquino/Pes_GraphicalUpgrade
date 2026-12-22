# (21/12 v36 mg7osx, Agustin 19:53 local: "mas mejoras") VISTA PREVIA: la textura de la cara trae pintado el pelo de la nuca terminado en una
# punta en V de ~2 cm; aunque se saquen las hebras, la V seguia ahi. Este paso rellena esa parte de la textura con la piel del cuello.
# Uso: nuca_tex36.py textura_entrada.png textura_salida.png   (despues FACETEX=textura_salida.png)
import sys,os; H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H)
import numpy as np, cv2, prev4, pelo_hijos as PH
ent,sal=sys.argv[1:3]; sc=prev4.Scene([os.environ['FILL']],ent); T=cv2.imread(ent,-1); n=T.shape[0]
F=sc.F[(sc.M==0)&(sc.K==0)]; c=sc.V[F].mean(1); F=F[(c[:,1]>1.56)&(c[:,1]<1.80)]
Y=np.zeros((n,n),np.float32); X=np.zeros((n,n),np.float32); Zm=np.zeros((n,n),np.float32); m=np.zeros((n,n),np.uint8)
for f in F:                                                             # altura (y) y costado (x) de cada texel de la nuca, interpolados dentro de cada triangulo
    p=sc.UV[f].astype(np.float64)*n; x0,y0=np.floor(p.min(0)).astype(int); x1,y1=np.ceil(p.max(0)).astype(int)+1; x0,y0=max(x0,0),max(y0,0); x1,y1=min(x1,n),min(y1,n)
    if x1<=x0 or y1<=y0: continue
    gx,gy=np.meshgrid(np.arange(x0,x1)+0.5,np.arange(y0,y1)+0.5); A=np.array([[p[1,0]-p[0,0],p[2,0]-p[0,0]],[p[1,1]-p[0,1],p[2,1]-p[0,1]]]); d=np.linalg.det(A)
    if abs(d)<1e-9: continue
    b1=((gx-p[0,0])*A[1,1]-(gy-p[0,1])*A[0,1])/d; b2=((gy-p[0,1])*A[0,0]-(gx-p[0,0])*A[1,0])/d; b0=1-b1-b2; q=(b0>=-0.02)&(b1>=-0.02)&(b2>=-0.02); v=sc.V[f]
    Y[y0:y1,x0:x1][q]=(b0*v[0,1]+b1*v[1,1]+b2*v[2,1])[q]; X[y0:y1,x0:x1][q]=(b0*v[0,0]+b1*v[1,0]+b2*v[2,0])[q]; Zm[y0:y1,x0:x1][q]=(b0*v[0,2]+b1*v[1,2]+b2*v[2,2])[q]; m[y0:y1,x0:x1][q]=1
sh=n//2; Zm=np.roll(Zm,sh,1); T=np.roll(T,sh,1); Y=np.roll(Y,sh,1); X=np.roll(X,sh,1); m=np.roll(m,sh,1)        # la costura de atras queda en el medio de la imagen
u=np.clip((PH.NUCA_Y+0.011-Y)/0.016,0,1)*m*(np.abs(X)<0.05)*(Y>PH.NUCA_Y-0.035)*(Zm<0.03); u=u*u*(3-2*u)                # por altura: 1 = sin pelo pintado, 0 = queda como estaba
L=T[...,:3].astype(np.float32); G=lambda a,r: cv2.GaussianBlur(a,(0,0),r); lum=G(L@np.array([.114,.587,.299],np.float32),2.5); O=T.copy(); L0=L; kt=np.zeros((n,n),np.float32)
# patillas (fotos 2026): delante de la oreja el pelo se va perdiendo y la barba recien arranca a la altura del lobulo; aca estaba pintada maciza
up=np.clip((PH.PATILLA_Y+0.040-Y)/0.040,0,1)*np.clip((Y-PH.PATILLA_Y+0.045)/0.020,0,1)*m*np.clip((np.abs(X)-0.045)/0.012,0,1)*np.clip((Zm-0.045)/0.015,0,1); up=0.45*up*up*(3-2*up)
# cejas: debajo de los pelos la textura trae la ceja pintada casi negra y se veia una mancha maciza; se aclara a la mitad para que se lean los pelos
uc=0.5*m*np.clip((Y-1.703)/0.004,0,1)*np.clip((1.727-Y)/0.004,0,1)*np.clip((Zm-0.130)/0.008,0,1)*np.clip((np.abs(X)-0.004)/0.004,0,1)*np.clip((0.060-np.abs(X))/0.004,0,1)
for uz,ref in ((uc,(Zm>0.14)&(Y>1.735)&(Y<1.750)&(np.abs(X)<0.04)),(u,(Y<PH.NUCA_Y-0.012)&(Y>PH.NUCA_Y-0.035)&(Zm<0.03)),(up*(X<0),(Zm>0.105)&(np.abs(Y-PH.PATILLA_Y)<0.01)&(X<0)),(up*(X>0),(Zm>0.105)&(np.abs(Y-PH.PATILLA_Y)<0.01)&(X>0))):
    ys,xs=np.nonzero(uz>0.02)
    if not len(ys): continue
    x0,x1,y0,y1=max(xs.min()-150,0),min(xs.max()+150,n),max(ys.min()-150,0),min(ys.max()+150,n); c=(slice(y0,y1),slice(x0,x1)); Lc=O[c][...,:3].astype(np.float32)
    piel=(m[c]>0)&ref[c]; lp=np.median(lum[c][piel]); osc=np.clip((0.97*lp-lum[c])/(0.10*lp),0,1)      # 1 = pelo pintado (mas oscuro que la piel de al lado)
    w=((osc<0.05)&(m[c]>0)).astype(np.float32); base=np.zeros_like(Lc); conf=np.zeros(w.shape,np.float32)
    for r_ in (25,60,140):                                              # (v36b) lejos de la piel sana el promedio de radio 25 quedaba sin datos y daba NEGRO (una barra oscura en medio de la ceja): se completa con radios mas grandes
        gw=G(w,r_); k_=np.clip(gw/0.05,0,1)*(1-conf); base+=(G(Lc*w[...,None],r_)/np.maximum(gw,1e-4)[...,None])*k_[...,None]; conf+=k_
    base=base/np.maximum(conf,1e-3)[...,None]
    dy=int(np.ptp(ys)*1.1); grano=np.roll(Lc-G(Lc,3),-dy,0)*(0.8 if uz is u else 0.0)                                         # el grano de la piel de mas abajo (nuca)
    k=uz[c]*G(osc,1.5); k=np.where(m[c]>0,k,cv2.dilate(k,np.ones((1,9),np.uint8)))[...,None]                # la columna de la costura no la cubre ningun triangulo
    O[c][...,:3]=np.clip(Lc*(1-k)+(base+grano)*k,0,255).astype(np.uint8); kt[c]=np.maximum(kt[c],k[...,0]); print('zona: piel de al lado (luz) %.1f, texeles cambiados %d'%(lp,int((k>0.4).sum())))
cv2.imwrite(sal.replace('.png','_ver.png'),np.hstack([T[...,:3],O[...,:3]])[::2,::2]); cv2.imwrite(sal,np.roll(O,-sh,1)); u=np.maximum(u,up)       # las cejas no van a la mascara: su sombra horneada queda
# la sombra horneada del pelo sobre el cuero (canal azul de 'own') tambien tenia la V: fisica35_video.py la apaga con esta mascara
cv2.imwrite(sal.replace('.png','_mascara.png'),np.roll((cv2.GaussianBlur(u,(0,0),4)*255).astype(np.uint8),-sh,1))
