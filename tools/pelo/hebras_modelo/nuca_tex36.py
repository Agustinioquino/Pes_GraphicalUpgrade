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
# (v36c, Agustin 22:52 local: "a las cejas dale un poco mas del estilo que tenia con la textura ... pero manten la forma") debajo de los pelos vuelve una base pintada marron
# oscura, pero sale de los pelos mismos (densidad de cada zona, con la cola que se pierde igual que en fisica35_video.py): da cuerpo sin cambiar la forma ni dejar borde.
CEJA_BASE=float(os.environ.get('CEJA_BASE','0.38'))
if CEJA_BASE>0:
    from scipy.spatial import cKDTree
    D_=np.load(os.environ['FILL']); fs=D_['sid']; st=np.flatnonzero(np.r_[True,np.diff(fs)!=0]); nf=(np.r_[st[1:],len(fs)]-st)//2; hs=np.repeat(np.arange(len(st)),nf); V_=sc.V[len(sc.V)-len(fs):]; c_=(V_[0::2]+V_[1::2])/2; q=D_['kind'][st][hs]==2
    pt=c_[q]; rx=np.abs(c_[st//2,0])[hs][q]; x0,x1=np.percentile(rx,[50,97]); co=np.clip((rx-x0)/(x1-x0),0,1); pe=1-0.30*co*co*(3-2*co); u_=1-0.45*np.clip((rx-0.040)/0.014,0,1); pt=np.r_[pt,pt+np.c_[u_*0,u_*1.0e-3,u_*0],pt-np.c_[u_*0,u_*1.3e-3,u_*0]]; pe=np.r_[pe,0.7*pe,0.8*pe];      # (v36d) igual de ancha que las cejas dibujadas (CEJA_ANCHO)
    if 'ceja36' in D_.files: pt=c_[q]; pe=np.ones(len(pt))     # ceja sembrada por ceja_forma36.py: ya tiene su contorno
    ys,xs=np.nonzero((m>0)&(Y>1.695)&(Y<1.740)&(Zm>0.10)&(np.abs(X)<0.075)); P_=np.c_[X[ys,xs],Y[ys,xs],Zm[ys,xs]]; t_=cKDTree(pt)
    dd,ii=t_.query(P_,k=60,distance_upper_bound=4e-3,workers=-1); w_=np.where(np.isfinite(dd),np.exp(-0.5*(np.minimum(dd,1)/0.7e-3)**2)*np.r_[pe,0][np.minimum(ii,len(pe))],0).sum(1); w_=1-np.exp(-1.1*w_/np.percentile(w_[w_>0.5],70)); w_=np.clip((w_-0.30)/0.45,0,1); w_=w_*w_*(3-2*w_)*0.75;      # solo donde los pelos son tupidos: en el borde no hay base, asi no agranda la ceja
    De=np.zeros((n,n),np.float32); De[ys,xs]=w_; De=G(De,2.0)
    lo=np.where(np.isfinite(dd[:,0]),np.exp(-0.5*(np.minimum(dd[:,0],1)/0.16e-3)**2),0); Pe=np.zeros((n,n),np.float32); Pe[ys,xs]=lo; De=De*(0.62+0.38*np.clip(Pe/max(np.percentile(lo[w_>0.4],85),1e-3),0,1))      # con las vetas de los pelos, no una mancha pareja
    O[...,:3]=np.clip(O[...,:3]*(1-CEJA_BASE*De[...,None]*np.array([1.10,1.05,0.88],np.float32)),0,255).astype(np.uint8); print('base de las cejas: %d texeles, oscurece hasta %.2f'%(int((De>0.3).sum()),CEJA_BASE))
# (v36e, Agustin 23:49 local: "la barba esta muy negra"; en las fotos es una sombra marron continua, no palitos sueltos) base marron debajo de la barba, segun cuantos pelos hay
BARBA_BASE=float(os.environ.get('BARBA_BASE','0.28'))
if BARBA_BASE>0:
    from scipy.spatial import cKDTree
    D_=np.load(os.environ['FILL']); fs=D_['sid']; st=np.flatnonzero(np.r_[True,np.diff(fs)!=0]); nf=(np.r_[st[1:],len(fs)]-st)//2; hs=np.repeat(np.arange(len(st)),nf); V_=sc.V[len(sc.V)-len(fs):]; c_=(V_[0::2]+V_[1::2])/2; kh=D_['kind'][st]; pt=c_[(kh[hs]==0)|((kh[hs]==1)&(c_[:,2]>0.075)&(c_[:,1]<1.722))]
    F2=sc.F[(sc.M==0)&(sc.K==0)]; cc=sc.V[F2].mean(1); F2=F2[(cc[:,1]>1.51)&(cc[:,1]<1.73)&(cc[:,2]>0.02)]; X2,Y2,Z2=[np.full((n,n),9.,np.float32) for _ in range(3)]
    for f in F2:                                                        # lugar en la cabeza de cada texel de la mitad de abajo de la cara (la de arriba empieza en y 1.56)
        p=sc.UV[f].astype(np.float64)*n; x0,y0=np.maximum(np.floor(p.min(0)).astype(int),0); x1,y1=np.minimum(np.ceil(p.max(0)).astype(int)+1,n)
        if x1<=x0 or y1<=y0: continue
        gx,gy=np.meshgrid(np.arange(x0,x1)+0.5,np.arange(y0,y1)+0.5); A=np.array([p[1]-p[0],p[2]-p[0]]).T; d=np.linalg.det(A)
        if abs(d)<1e-9: continue
        b1=((gx-p[0,0])*A[1,1]-(gy-p[0,1])*A[0,1])/d; b2=((gy-p[0,1])*A[0,0]-(gx-p[0,0])*A[1,0])/d; b0=1-b1-b2; q=(b0>=-.02)&(b1>=-.02)&(b2>=-.02); v=sc.V[f]
        for M_,k_ in ((X2,0),(Y2,1),(Z2,2)): M_[y0:y1,x0:x1][q]=(b0*v[0,k_]+b1*v[1,k_]+b2*v[2,k_])[q]
    ys,xs=np.nonzero(Y2<8); P_=np.c_[X2[ys,xs],Y2[ys,xs],Z2[ys,xs]]; dd,_=cKDTree(pt).query(P_,k=48,distance_upper_bound=5e-3,workers=-1); w_=np.where(np.isfinite(dd),np.exp(-0.5*(np.minimum(dd,1)/1.3e-3)**2),0).sum(1); w_=1-np.exp(-w_/np.percentile(w_[w_>1],72))
    De=np.zeros((n,n),np.float32); De[ys,xs]=w_; De=G(De,9.0); lo=np.where(np.isfinite(dd[:,0]),np.exp(-0.5*(np.minimum(dd[:,0],1)/0.12e-3)**2),0); Pe=np.zeros((n,n),np.float32); Pe[ys,xs]=lo; De=De*(0.80+0.20*np.clip(G(Pe,0.7)/0.6,0,1))      # borde suave y un poco de grano de los pelos
    De=np.roll(De,sh,1); L_=O[...,:3].astype(np.float32); ro=(L_[...,2]-L_[...,1])/np.maximum(L_[...,1],1); De*=1-np.clip((G(ro.astype(np.float32),4)-0.62)/0.15,0,1)             # los labios no
    O[...,:3]=np.clip(O[...,:3]*(1-BARBA_BASE*De[...,None]*np.array([1.18,1.05,0.80],np.float32)),0,255).astype(np.uint8); print('base de la barba: %d texeles, oscurece hasta %.2f'%(int((De>0.3).sum()),BARBA_BASE))
cv2.imwrite(sal.replace('.png','_ver.png'),np.hstack([T[...,:3],O[...,:3]])[::2,::2]); cv2.imwrite(sal,np.roll(O,-sh,1)); u=np.maximum(u,up)       # las cejas no van a la mascara: su sombra horneada queda
# la sombra horneada del pelo sobre el cuero (canal azul de 'own') tambien tenia la V: fisica35_video.py la apaga con esta mascara
cv2.imwrite(sal.replace('.png','_mascara.png'),np.roll((cv2.GaussianBlur(u,(0,0),4)*255).astype(np.uint8),-sh,1))
