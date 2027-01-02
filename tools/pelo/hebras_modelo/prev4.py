"""Vista previa "lo mas real posible" del Messi del juego (pedido de Agustin 14/12 20:19): luz global trazada con rayos (cielo + rebote verde
del pasto + rebote de la propia cara), oclusion real, sol con su tamano real (sombra dura en el contacto y penumbra que crece con la
distancia), piel con dispersion antes / despues de la textura y luz que la cruza (cuenta de pes_skintsm corregida), pelo de hebras con
brillo doble y contraluz, ojos del mod. Render propio en CPU con el modelo y las texturas del juego: es el OBJETIVO, no una captura."""
import sys, os, numpy as np, cv2, trimesh
sys.path.insert(0,'/tmp/mr/scr'); sys.path.insert(0,'/home/user/Pes_GraphicalUpgrade/tools/pelo/hebras_modelo')
from prev3 import Scene, sun_scatter, mblur, EYE, ER
from prev2 import rast, nz, bil, rotm
GP=None
if os.environ.get('GPU','0')!='0': import gpu_wp as GP                    # (21/12) sombras, rebotes y luz en la piel en la placa (NVIDIA Warp)
SUNANG=0.00465*float(os.environ.get('SOLBLANDO','2.2')) if 'os' in globals() else 0.00465                                           # radio angular del sol (0.2665 grados), en radianes
SKYZ=np.array([0.13,0.23,0.46],np.float32); SKYH=np.array([0.40,0.45,0.52],np.float32); GRASS=np.array([0.055,0.10,0.04],np.float32); STANDS=np.array([0.34,0.32,0.30],np.float32)
def sky_rad(d):
    h=(np.clip(1-d[...,1],0,1)**3)[...,None]; k=np.clip((d[...,1:2]-0.10)/0.18,0,1); k=k*k*(3-2*k); return (SKYZ*(1-h)+SKYH*h)*k+STANDS*(1-k)      # tribuna hasta ~15 grados sobre el horizonte
def env_rad(d,Lg):                                    # entorno para reflejos asperos: el horizonte no es un corte
    k=np.clip((d[...,1:2]+0.22)/0.44,0,1); k=k*k*(3-2*k); return sky_rad(np.concatenate([d[...,:1],np.maximum(d[...,1:2],0.0),d[...,2:]],-1))*k+Lg*(1-k)
def sin_moreton(T,k):
    """(21/12, 8 luces: "mancha gris tipo moreton bajo un ojo") la textura de la cara trae pintada una mancha gris violeta debajo de cada ojo: ahi toma el tono de
    la piel de al lado (pomulo de arriba) y parte de su claridad. Conserva el detalle fino. UV de la cara de Messi."""
    h,w=T.shape[:2]; a=cv2.cvtColor(T[...,:3].astype(np.float32)/255,cv2.COLOR_RGB2LAB); lo=cv2.resize(cv2.GaussianBlur(cv2.resize(a,(512,512),interpolation=cv2.INTER_AREA),(0,0),5),(w,h),interpolation=cv2.INTER_LINEAR); yy,xx=np.mgrid[0:h,0:w].astype(np.float32); xx=xx/w; yy=yy/h; m=np.zeros((h,w),np.float32)
    ref=np.median(np.concatenate([lo[int(.435*h):int(.455*h),int(x*w):int((x+.05)*w)].reshape(-1,3) for x in (.29,.655)]),0)
    for cx,cy in ((.385,.402),(.605,.404)): m=np.maximum(m,np.exp(-(np.maximum(np.hypot((xx-cx)/.075,(yy-cy)/.030)-.55,0)/.40)**2))
    m*=np.clip((yy-.380)/.012,0,1); d=ref-lo; d[...,0]=np.maximum(d[...,0],0)*0.55; d[...,1]=np.maximum(d[...,1],0)*0.8; d[...,2]=np.maximum(d[...,2],0)*0.9; b=np.clip(cv2.cvtColor(a+d*(k*m)[...,None],cv2.COLOR_LAB2RGB),0,1)*255
    T=T.copy(); T[...,:3]=np.round(b).astype(T.dtype); return T
def prep(sc):
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    km=float(os.environ.get('MORETON','1'))
    if km>0 and not getattr(sc,'_sinm',False): sc._sinm=True; sc.face=np.ascontiguousarray(sin_moreton(sc.face,km))
    keep=np.nonzero(sc.K!=2)[0]; F=sc.F[keep]; sc.gm=trimesh.Trimesh(sc.V,F,process=False); sc.gr=RayMeshIntersector(sc.gm)
    cu=sc.UV[F].mean(1).astype(np.float32); cu2=sc.UV2[F].mean(1).astype(np.float32); M=sc.M[keep]
    px=lambda T,u:T[np.clip((u[:,1]*T.shape[0]).astype(int),0,T.shape[0]-1),np.clip((u[:,0]*T.shape[1]).astype(int),0,T.shape[1]-1),:3]; a0=px(sc.face,cu); a1=px(sc.hair2,cu2)
    alb=(np.where((M==1)[:,None],a1,a0).astype(np.float32)/255)**2.2; alb[M==2]=(0.55,0.50,0.46)
    sc.gAlb=alb; sc.gN=nz(sc.N[F].mean(1)).astype(np.float32); sc.gC=sc.V[F].mean(1); sc.gH=(M==1)
def vogel(i,n): return np.float32(np.sqrt((i+0.5)/n)), np.float32(i*2.3999632)
def rmn(zl,x,y): return cv2.remap(zl,x.astype(np.float32),y.astype(np.float32),cv2.INTER_NEAREST,borderMode=cv2.BORDER_CONSTANT,borderValue=-1e9)
def pcf(zl,x,y,zr):                                       # (21/12) PCF bilineal: compara 4 texeles y mezcla (borde limpio, sin escalones)
    x=x-0.5; y=y-0.5; x0=np.floor(x); y0=np.floor(y); fx=(x-x0).astype(np.float32); fy=(y-y0).astype(np.float32); H_,W_=zl.shape
    def z(ix,iy):
        ok=(ix>=0)&(ix<W_)&(iy>=0)&(iy<H_); return np.where(ok,zl[np.clip(iy,0,H_-1).astype(np.int32),np.clip(ix,0,W_-1).astype(np.int32)],-1e9)
    a=(z(x0,y0)<=zr); b=(z(x0+1,y0)<=zr); c=(z(x0,y0+1)<=zr); d=(z(x0+1,y0+1)<=zr)
    return (a*(1-fx)+b*fx)*(1-fy)+(c*(1-fx)+d*fx)*fy
def pcss(zl,lx,ly,lz,nl,sfp,rot):
    if GP is not None and os.environ.get('PCF','1')=='1': return GP.pcss2(zl,lx,ly,lz,nl,sfp,rot,SUNANG)
    if os.environ.get('PCF','1')=='1': return pcss2(zl,lx,ly,lz,nl,sfp,rot)
    bias=(0.0009+0.0016*(1-np.clip(nl,0,1))).astype(np.float32); zs=np.zeros(lz.shape,np.float32); cn=np.zeros(lz.shape,np.float32)
    for i in range(12):                                   # 1: a que distancia esta lo que tapa el sol
        r,a=vogel(i,12); zz=rmn(zl,lx+np.cos(rot+a)*r*10,ly+np.sin(rot+a)*r*10); b=zz>lz+bias; zs+=np.where(b,zz,0); cn+=b
    d=np.where(cn>0,zs/np.maximum(cn,1)-lz,0); w=np.clip(d*SUNANG*sfp,0.75,18).astype(np.float32); sh=np.zeros(lz.shape,np.float32)
    for i in range(20):                                   # 2: penumbra = distancia x tamano del sol
        r,a=vogel(i,20); zz=rmn(zl,lx+np.cos(rot+a+1.3)*r*w,ly+np.sin(rot+a+1.3)*r*w); sh+=(zz<=lz+bias)
    return sh/20
SHIRT=None if os.environ.get('SHIRT','0.62,0.68,0.74')=='0' else np.array([float(x) for x in os.environ.get('SHIRT','0.78,0.82,0.86').split(',')],np.float32); SHIRTR=float(os.environ.get('SHIRTR','0.26'))
def pcss2(zl,lx,ly,lz,nl,sfp,rot):
    bias=(0.0009+0.0016*(1-np.clip(nl,0,1))).astype(np.float32); zs=np.zeros(lz.shape,np.float32); cn=np.zeros(lz.shape,np.float32)
    for i in range(16):
        r,a=vogel(i,16); zz=rmn(zl,lx+np.cos(rot+a)*r*12,ly+np.sin(rot+a)*r*12); b=zz>lz+bias; zs+=np.where(b,zz,0); cn+=b
    d=np.where(cn>0,zs/np.maximum(cn,1)-lz,0); w=np.clip(d*SUNANG*sfp,1.0,18).astype(np.float32); sh=np.zeros(lz.shape,np.float32); N_=32
    for i in range(N_):
        r,a=vogel(i,N_); sh+=pcf(zl,lx+np.cos(rot+a+1.3)*r*w,ly+np.sin(rot+a+1.3)*r*w,lz+bias)
    return sh/N_
def gi(sc,P,N,msk,L,sunc,sunEl,litf,nray=int(os.environ.get('NRAY','48')),luz=None):
    if GP is not None and luz is not None: return GP.gi(sc,P,N,msk,L,sunc,sunEl,luz,nray,dict(SKYZ=SKYZ,SKYH=SKYH,GRASS=GRASS,STANDS=STANDS,SHIRT=SHIRT,SHIRTR=SHIRTR))
    idx=np.nonzero(msk.ravel())[0]; p=P.reshape(-1,3)[idx]; n=N.reshape(-1,3)[idx]; K=len(idx); E=np.zeros((K,3),np.float32); rng=np.random.default_rng(3)
    a=np.where(np.abs(n[:,1:2])<0.9,np.array([[0,1.0,0]]),np.array([[1.0,0,0]])); t=nz(np.cross(a,n)); b=np.cross(n,t)
    eup=0.5*(SKYZ+SKYH)*0.8; Lg=GRASS*(sunc*np.sin(np.deg2rad(sunEl))+eup); ambh=eup*0.5; o=p+n*0.0008; ph0=rng.random(K)
    for r in range(nray):
        u1=(r+rng.random(K))/nray; ph=2*np.pi*(ph0+r*0.6180339887); rr=np.sqrt(u1); d=t*(rr*np.cos(ph))[:,None]+b*(rr*np.sin(ph))[:,None]+n*np.sqrt(1-u1)[:,None]
        tri=sc.gr.intersects_first(o,d); hit=tri>=0
        Lr=np.where(d[:,1:2]>=0,sky_rad(d),Lg).astype(np.float32)
        if SHIRT is not None:
            # (21/12, comparado con Lumen / juegos AAA y fotos: la sombra salia 3-4 veces mas oscura) debajo de la cara estan los hombros y el
            # pecho con la camiseta (blanca / celeste de Argentina): rebota el sol hacia la papada, la nariz por debajo y el lado en sombra.
            # Hombros = disco en y = 1.47 m, radio SHIRTR alrededor del cuello; el sol le llega casi siempre (salvo la sombra de la cabeza).
            dn=d[:,1]<-0.05; tt_=np.where(dn,(1.47-p[:,1])/np.minimum(d[:,1],-0.05),1e9); hx=p[:,0]+d[:,0]*tt_; hz=p[:,2]+d[:,2]*tt_-0.0
            onS=dn&(hx*hx+hz*hz<SHIRTR*SHIRTR)&(tt_<0.6)
            Ls=SHIRT*(sunc*max(np.sin(np.deg2rad(sunEl)),0.0)*0.85+eup*0.9)      # misma convencion que el pasto y gi(): radiancia = albedo x (sol x cos + cielo); antes /pi = 3 veces menos
            Lr=np.where(onS[:,None],Ls[None,:],Lr).astype(np.float32)
        if hit.any():
            h=tri[hit]; c=sc.gC[h]; nh=sc.gN[h]@L; nh=np.where(sc.gH[h],np.abs(nh)*0.6,np.clip(nh,0,1)); Lr[hit]=sc.gAlb[h]*(sunc*(nh*litf(c))[:,None]+ambh)
        E+=Lr
    out=np.zeros(msk.shape+(3,),np.float32); out.reshape(-1,3)[idx]=E/nray; return out
def hair_light(T,N,V,L,pig,jit,shadowAll,atThk,real,trans=0.3,roughG=0.35,HTx=1.0,densK=1.0):
    """Copia de PesHairLight (pes_hair_bsdf.hlsli): R, TT, TRT, difusa entre fibras y sombra en volumen; real = bloque de w645."""
    G=lambda B,th:np.exp(-0.5*th*th/(B*B))/(2.5066283*B)
    def Fr(c): m_=1-np.clip(c,0,1); return 0.04652+(1-0.04652)*m_**5
    lum=np.maximum(pig*pig,0.004); thin=min(trans*1.6,1.0); dark=0.6+0.8*(1-pig)
    T=nz(T-N*(T*N).sum(-1,keepdims=True)*0.5)
    tk=np.maximum(atThk-0.002,0); visS=np.maximum(shadowAll,np.exp(-tk*420*dark*densK)); od=tk*300*(1.2-0.5*thin)*dark*densK
    odK=1-np.clip((atThk-0.03)/0.03,0,1)**2*(3-2*np.clip((atThk-0.03)/0.03,0,1)); visTT=np.exp(-od)*odK
    rough=np.clip(roughG,0.24,0.6)+(jit-0.5)*0.08; shift=0.035+(jit-0.5)*0.05; a0=-2*shift; a1=shift; a2=4*shift; r2=rough*rough; B0=r2; B1=r2*0.5; B2=r2*2
    VoL=(V*L).sum(-1); sL=np.clip((T*L).sum(-1),-1,1); sV=np.clip((T*V).sum(-1),-1,1); cD=np.maximum(np.cos(0.5*np.abs(np.arcsin(sV)-np.arcsin(sL))),0.05)
    Lp=L-sL[...,None]*T; Vp=V-sV[...,None]*T; cPhi=(Lp*Vp).sum(-1)/np.sqrt((Lp*Lp).sum(-1)*(Vp*Vp).sum(-1)+1e-4); cHalf=np.sqrt(np.clip(0.5+0.5*cPhi,0,1))
    R=G(B0*1.41421356*np.maximum(cHalf,0.05),sL+sV-a0)*0.25*cHalf*Fr(np.sqrt(np.clip(0.5+0.5*VoL,0,1)))
    npp=1.19/cD+0.36*cD; hh=cHalf*(1+(1/npp)*(0.6-0.8*cPhi)); f=Fr(cD*np.sqrt(np.clip(1-hh*hh,0,1))); TT=G(B1,sL+sV-a1)*np.exp(-3.65*cPhi-3.98)*(1-f)**2
    f=Fr(cD*0.5); TRT=G(B2,sL+sV-a2)*np.exp(17*cPhi-16.78)*(1-f)**2*f
    relTT=1.4*lum**0.25; relTRT=np.clip(lum**(0.8/cD-1),0.5,2.5)
    Nd=N
    if real==2 and os.environ.get('NFIB','1')=='1':      # normal de fibra (Karis): mitad normal de la cinta, mitad la que mira a la camara alrededor de la hebra
        Nf=nz(V-T*(V*T).sum(-1,keepdims=True)); Nd=nz(0.5*N+0.5*Nf)
    w=0.10+0.20*pig; wrapN=np.clip(((Nd*L).sum(-1)+w)/(1+w),0,1); Dms=wrapN*(1+0.45*(np.sqrt(np.clip(1-sL*sL,0,1))-1))*(0.8+0.4*jit)
    tt=np.pi*TT*relTT*visTT*HTx; ttC=np.ones(T.shape[:-1]+(3,),np.float32)
    if real:
        T19=os.environ.get('TT19','0')=='1' and real==2      # (19/12) mas luz dispersada hacia adelante y resplandor mas abierto, como el shader nuevo
        nf=np.minimum(od,3.0); af=(0.36+0.46*pig*pig) if T19 else 0.22+0.55*pig*pig; visMS=(np.exp(-od*(1-af))-np.exp(-od))*odK; Bm=np.sqrt(B1*B1+0.05*nf); Nm=np.clip(0.5-0.5*cPhi,0,1)
        k19=np.clip(nf*0.6,0,1); NmW=(Nm*Nm*(1-k19)+Nm*k19)*1.5 if T19 else Nm*Nm
        relR=np.maximum(relTT,np.minimum(0.8/np.sqrt(lum),4.5)); tt=tt*(relR/relTT)+np.pi*0.35*G(Bm,sL+sV-a1)*NmW*relR*visMS*HTx
        sig=np.array([-0.42,0.0,0.95],np.float32)*(1-pig[...,None])+np.array([-0.30,0.0,0.62],np.float32)*pig[...,None]; ttC=np.exp(-sig*(0.18+0.24*nf)[...,None])
    sheen=0.0
    if real==2:                                          # halo de contorno + banda de brillo ancha (estilo pelo de hebras de los juegos actuales)
        fr=(1-np.clip(np.abs((N*V).sum(-1)),0,1))**3; back=np.clip(0.5-0.5*VoL,0,1); visR=1+(np.exp(-od*0.5)-1)*odK
        tt=tt+(float(os.environ.get('HALO','0.40')) if os.environ.get('TT19','0')=='1' else 0.28)*fr*(0.25+0.75*back)*visR*np.minimum(0.8/np.sqrt(lum),4.5)*shadowAll*HTx
    tt=tt/(1+0.35*tt); msC=1.0; visD=visS
    if real==2:                                          # (15/12) modelo con hebras: sombra propia gradual por hebra + color segun el pelo cruzado (msC)
        afS=0.22+0.55*pig*pig; odJ=od*(0.35+1.30*jit); visD=visS; visS=np.maximum(visS,odK*np.exp(-odJ*(1-afS))*0.85); nfD=np.minimum(odJ,3.0)
        sigD=np.array([-0.42,0.0,0.95],np.float32)*(1-pig[...,None])+np.array([-0.30,0.0,0.62],np.float32)*pig[...,None]
        k=np.clip(nfD/2.0,0,1); msC=np.exp(-sigD*0.21*nfD[...,None])*((1+0.15*thin)*(1-k)+0.94*k)[...,None]; msC=1+(msC-1)*odK[...,None]
        mj=(jit-0.5)*0.55; msC=msC*np.exp(-sigD*mj[...,None])*(1-0.35*mj)[...,None]            # melanina distinta en cada hebra
    trtC=1.0; glR=1.0
    if real==2:                                          # reflejos por hebra: segundo reflejo tenido por la melanina y con destellos
        g=np.mod(jit*7.31+0.37,1.0); trtC=np.exp(-sigD*0.45)*(0.55+1.5*g*g)[...,None]*float(os.environ.get('TRTK','1.5')); glR=(0.80+0.40*jit)*float(os.environ.get('RK','0.45'))*((1-float(os.environ.get('RBACK','0.6'))*np.clip(0.5-0.5*VoL,0,1)**2) if os.environ.get('TT19','0')=='1' else 1.0)
        nw=float(os.environ.get('RN','0.6'))                # reflejo blanco mas angosto (x nw el ancho) con la misma altura
        if nw!=1.0: R=G(B0*nw*1.41421356*np.maximum(cHalf,0.05),sL+sV-a0)*nw*0.25*cHalf*Fr(np.sqrt(np.clip(0.5+0.5*VoL,0,1)))
    return (Dms*visS)[...,None]*msC+(np.pi*TRT*relTRT*visD)[...,None]*trtC+tt[...,None]*ttC, (np.pi*(R*glR+sheen)*visD*1.6)[...,None]
def hair_light2(T,N,V,L,C,jit,visSk,thick,rough=0.30,KN=None,single_only=False):
    """(20/12 noche, Agustin: "sigue sin convencerme el brillo de la luz. las sombras. la luz absorbida") LUZ DEL PELO FISICA, sin los
    agregados a ojo de hair_light (halo de contorno, destellos al azar, difusa de Kajiya):
    - ABSORCION de la melanina sacada del color como lo hace PBRT (Chiang 2016): sigma_a tal que la dispersion multiple de un pelo denso
      de el color de la textura; cada paso por adentro de un pelo absorbe exp(-sigma_a 2 cos gt / cos tt) (TT) y el doble (TRT).
    - R / TT / TRT de Marschner con la forma de Karis (Unreal): R blanco con Fresnel (eta 1.55), lobulos corridos por las escamas.
    - SOMBRA EN VOLUMEN (dispersion doble simplificada, Zinke 2008): n = pelos cruzados hacia el sol. Por los huecos llega exp(-n) sin
      desviarse; cruzando pelos llega exp(-n (1 - Tf)) por canal (Poisson), Tf = lo que un pelo deja pasar hacia adelante: lo de adentro
      queda mas oscuro y mas saturado (la luz absorbida), y esa luz llega abierta (lobulos mas anchos, azimut parejo).
    - Dispersion multiple de vuelta (el color de la textura) con esa transmitancia, y HACIA ADELANTE a contraluz: la luz que cruza la capa
      de pelo hacia la camara (mas capa de canto), abierta segun los pelos cruzados.
    Devuelve (sol RGB, factor de ambiente RGB)."""
    KN=float(os.environ.get('KN','260')) if KN is None else KN
    G=lambda B,th:np.exp(-0.5*th*th/(B*B))/(2.5066283*B)
    def Fr(c): m_=1-np.clip(c,0,1); return 0.04652+(1-0.04652)*m_**5
    C=np.clip(C,0.02,0.98).astype(np.float32)
    bn=0.30; fC=5.969-0.215*bn+2.532*bn**2-10.73*bn**3+5.574*bn**4+0.245*bn**5
    sa=(np.log(C)/fC)**2                                                 # sigma_a por radio de fibra (Chiang 2016, SigmaAFromReflectance de PBRT)
    sL=np.clip((T*L).sum(-1),-1,1); sV=np.clip((T*V).sum(-1),-1,1); VoL=(V*L).sum(-1)
    cD=np.maximum(np.cos(0.5*np.abs(np.arcsin(sV)-np.arcsin(sL))),0.05); cTt=np.sqrt(np.clip(1-(sV/1.55)**2,0.05,1))
    Lp=L-sL[...,None]*T; Vp=V-sV[...,None]*T; cPhi=np.clip((Lp*Vp).sum(-1)/np.sqrt((Lp*Lp).sum(-1)*(Vp*Vp).sum(-1)+1e-8),-1,1); cHalf=np.sqrt(np.clip(0.5+0.5*cPhi,0,1))
    r=rough+(jit-0.5)*0.05; shf=0.035+(jit-0.5)*0.02; aR,aT,aTR=-2*shf,shf,4*shf; BR,BT,BTR=r*r,0.5*r*r,2*r*r
    npp=1.19/cD+0.36*cD; ia=1/npp; hh=np.clip(cHalf*(1+ia*(0.6-0.8*cPhi)),0,1)
    cGt=np.sqrt(np.clip(1-(hh*ia)**2,0,1)); cGt2=np.sqrt(1-(0.5*ia)**2)
    absT=np.exp(-sa*(2*cGt/cTt)[...,None]); absTR=np.exp(-sa*(4*cGt2/cTt)[...,None])
    Tf=0.92*np.exp(-sa*1.7)+0.03                                          # un pelo hacia adelante (TT promedio + algo de R / TRT)
    n=np.clip(thick-0.0012,0,0.05)*KN                                     # pelos cruzados hacia el sol
    Tg=(np.exp(-n)*visSk)[...,None]; Tall=np.exp(-n[...,None]*(1-Tf))*visSk[...,None]
    chT=float(os.environ.get('CHT','0.45')); lT_=(Tall*np.array([0.30,0.59,0.11],np.float32)).sum(-1,keepdims=True); Tall=lT_+chT*(Tall-lT_)   # (21/12) castano, no rojo
    Tsc=np.maximum(Tall-Tg,0)
    sf2=n*0.04; kAz=1-np.exp(-n)
    fT=Fr(cD*np.sqrt(np.clip(1-hh*hh,0,1))); fTR=Fr(cD*0.5); fR=Fr(np.sqrt(np.clip(0.5+0.5*VoL,0,1)))
    NR=0.25*cHalf; NT=np.exp(-3.65*cPhi-3.98); NTR=np.exp(17*cPhi-16.78)
    def lob(ex,mixA):
        bR=np.sqrt((BR*1.41421356*np.maximum(cHalf,0.05))**2+ex); bT=np.sqrt(BT*BT+ex); bTR=np.sqrt(BTR*BTR+ex)
        R=G(bR,sL+sV-aR)*(NR*(1-mixA)+0.159*mixA)*fR
        TT=G(bT,sL+sV-aT)*(NT*(1-mixA)+0.131*mixA)*(1-fT)**2
        TRT=G(bTR,sL+sV-aTR)*(NTR*(1-mixA)+0.120*mixA)*(1-fTR)**2*fTR
        return R[...,None]+TT[...,None]*absT+TRT[...,None]*absTR
    single=np.pi*(lob(0.0,0.0)*Tg+lob(sf2,kAz)*Tsc)
    if single_only: return single, None
    ams=np.clip(C*float(os.environ.get('MSK','1.0'))-0.05,0,1)           # dispersion multiple de vuelta: el color de la textura
    w=0.5; wrap=np.clip(((N*L).sum(-1)+w)/(1+w),0,1)*(0.85+0.3*jit)
    # el color de la textura YA es el de la dispersion multiple: la luz que llega adentro se tine poco mas (si no, color al cuadrado = naranja)
    chB=float(os.environ.get('CHB','0.3')); lumT=(Tall*np.array([0.30,0.59,0.11],np.float32)).sum(-1,keepdims=True)
    back=ams*(lumT+chB*(Tall-lumT))*wrap[...,None]
    edge=1-np.clip(np.abs((N*V).sum(-1)),0,1); nV=0.6+2.5*edge*edge                  # pelos que cruza la luz hacia la camara (mas de canto)
    bF=np.sqrt(BT*BT+0.05+0.04*nV); psi=np.arccos(np.clip(-VoL,-1,1))
    fwd=float(os.environ.get('FWK','0.5'))*np.exp(-0.5*(psi/bF)**2)/(2*np.pi*bF*bF)*(1-np.exp(-nV))
    fwdC=Tf**nV[...,None]*np.exp(-n[...,None]*(1-Tf))*visSk[...,None]*np.pi*fwd[...,None]*ams/np.maximum(ams.mean(-1,keepdims=True),1e-3)*0.5
    nA=np.minimum(n,1.5)[...,None]; ambC=np.exp(-0.5*nA*(1-Tf)); lA=(ambC*np.array([0.30,0.59,0.11],np.float32)).sum(-1,keepdims=True); ambC=lA+chB*(ambC-lA)
    return single+back+fwdC, ambC
# ---------------------------------------------------------------------------------------------------------------------------------
# (21/12 q6o44g, Agustin: "no me gusta como la sombra afecta al pelo ni la luz", "luz pasando entre mechones", "basate en la tecnologia
# strand hair de fc27", "y con otros colores de pelo?") LUZ DEL PELO COMO FROSTBITE / UNREAL:
#  1. MAPA DE OPACIDAD EN CAPAS (deep opacity map) desde el sol: cuantos pelos cruza la luz hasta cada punto, sacado de las hebras
#     reales (no de un grosor parejo): entre mechones queda hueco y pasa el sol.
#  2. DISPERSION DOBLE (Zinke 2008): lo que llega por los huecos (exp(-n)) con los lobulos finos; lo que cruzo pelos (Poisson:
#     exp(-n (1 - a_f)) - exp(-n)) tenido y abierto; y la parte LOCAL de vuelta (A_b, el color del peinado), todo con las tablas de la
#     MISMA fibra (doble_disp.py).
#  3. COLOR POR MELANINA (Chiang 2016, d'Eon 2011): eumelanina (castano / negro) + feomelanina (rojizo). Messi: la cantidad sale del
#     brillo de su textura (las diferencias entre hebras) y el tono de la mezcla; otros colores = otras cantidades.
EDG_DOM=np.array([0,0.5,1.5,3,6,12,25,400],np.float32)*1e-3          # capas: metros bajo el primer pelo visto desde la luz
EUM=np.array([0.419,0.697,1.37],np.float32); PHM=np.array([0.187,0.4,1.05],np.float32)   # absorcion por radio (PBRT, Chiang 2016)
FC_CH=5.969-0.215*0.3+2.532*0.3**2-10.73*0.3**3+5.574*0.3**4+0.245*0.3**5
COLORES={'negro':(8.0,0.0),'castano_oscuro':(2.2,0.15),'castano':(1.3,0.10),'castano_claro':(0.65,0.10),'rubio':(0.22,0.06),
         'pelirrojo':(0.20,1.15),'canoso':(1.6,0.10)}                  # (eumelanina, feomelanina); canoso = 45 % de hebras sin pigmento
_DOMC=[]
def hair_dom(sc,Ld,C,px=0.35e-3,half=0.21,mask=None,bias=None):
    """(21/12 noche) guarda los ultimos mapas: si el pelo no se movio, los 6 del cielo sirven para todos los cuadros y el del sol para las dos vistas"""
    k=(np.asarray(Ld).tobytes(),np.asarray(C).tobytes(),px,half,bias,os.environ.get('DOMB'),len(sc.F),float(np.asarray(sc.V)[::97].sum()),None if mask is None else (int(mask.sum()),int(np.nonzero(mask)[0][::101].sum())))
    for i,(v,kk,f) in enumerate(_DOMC):
        if v is sc.V and kk==k: _DOMC.append(_DOMC.pop(i)); return f
    f=_hair_dom(sc,Ld,C,px,half,mask,bias); _DOMC.append((sc.V,k,f)); del _DOMC[:-9]; return f
def _hair_dom(sc,Ld,C,px=0.35e-3,half=0.21,mask=None,bias=None):
    """mapa de opacidad desde la direccion Ld (unitaria, hacia la luz). Cada triangulo de pelo suma area x seno(hebra, luz) / area del
    texel (= pelos cruzados) en el texel y la capa que le toca; el borde se ablanda 0.7 texel (sin escalones ni azar: no vibra).
    Devuelve n(P): pelos entre la luz y los puntos P."""
    from scipy.ndimage import map_coordinates
    if bias is None: bias=float(os.environ.get('DOMB','1.0'))*1e-3        # el pelo de al lado (mismo mechon, misma altura) no le hace sombra
    up=np.array([0,1.0,0]) if abs(Ld[1])<0.95 else np.array([1.0,0,0]); xx=nz(np.cross(up,Ld)); yy=np.cross(Ld,xx); RL=np.stack([xx,yy,Ld])
    Wd=int(2*half/px); hf=(sc.K==1)&(~sc.PEL if mask is None else mask); F=sc.F[hf]
    q=((sc.V-C)@RL.T).astype(np.float32); p0,p1,p2=q[F[:,0]],q[F[:,1]],q[F[:,2]]
    w0=sc.V[F[:,1]]-sc.V[F[:,0]]; w1=sc.V[F[:,2]]-sc.V[F[:,0]]; area=0.5*np.linalg.norm(np.cross(w0,w1),axis=1)
    sinT=np.sqrt(np.clip(1-(sc.Pv[hf]@Ld)**2,0,1)); wt=(area*sinT/(px*px)).astype(np.float32)
    E=np.stack([np.linalg.norm(p1-p2,axis=1),np.linalg.norm(p2-p0,axis=1),np.linalg.norm(p0-p1,axis=1)],1); sh=E.argmin(1)   # lado corto = ancho de la cinta
    P3=np.stack([p0,p1,p2],1); ar=np.arange(len(F)); o=P3[ar,sh]; m=0.5*(P3[ar,(sh+1)%3]+P3[ar,(sh+2)%3])
    k=np.clip(np.ceil(np.linalg.norm((o-m)[:,:2],axis=1)/px),1,48).astype(np.int64)
    idx=np.repeat(ar,k); st=np.cumsum(k)-k; t=((np.arange(idx.size)-np.repeat(st,k)+0.5)/k[idx]).astype(np.float32)
    pt=m[idx]+t[:,None]*(o[idx]-m[idx]); ws=wt[idx]/k[idx]
    ix=np.floor(pt[:,0]/px+Wd/2).astype(np.int64); iy=np.floor(-pt[:,1]/px+Wd/2).astype(np.int64); ok=(ix>=0)&(ix<Wd)&(iy>=0)&(iy<Wd)
    ix,iy,z,ws=ix[ok],iy[ok],pt[ok,2],ws[ok]; pix=iy*Wd+ix
    z0=np.full(Wd*Wd,-1e3,np.float32); np.maximum.at(z0,pix,z); z0=cv2.dilate(z0.reshape(Wd,Wd),np.ones((3,3),np.uint8))
    d=z0.reshape(-1)[pix]-z; nb=len(EDG_DOM)-1; b=np.clip(np.searchsorted(EDG_DOM[1:-1],d),0,nb-1)
    Cb=np.bincount(pix*nb+b,weights=ws,minlength=Wd*Wd*nb).reshape(Wd,Wd,nb).astype(np.float32)
    Cb=np.stack([cv2.GaussianBlur(Cb[...,j],(0,0),0.7) for j in range(nb)],-1); cum=np.concatenate([np.zeros((Wd,Wd,1),np.float32),np.cumsum(Cb,-1)],-1)
    z0a=cv2.dilate(z0,np.ones((5,5),np.uint8))              # (21/12 noche) para la PIEL: el borde ablandado del mapa pasa el alcance de z0 y se cortaba en escalones
    def look(P,piel=False):
        z0_=z0a if piel else z0; sh_=P.shape[:-1]; qq=((P.reshape(-1,3)-C)@RL.T).astype(np.float32); fx=qq[:,0]/px+Wd/2-0.5; fy=-qq[:,1]/px+Wd/2-0.5
        zz=z0_[np.clip(np.round(fy).astype(int),0,Wd-1),np.clip(np.round(fx).astype(int),0,Wd-1)]; dd=zz-qq[:,2]-bias
        cv=np.stack([map_coordinates(cum[...,j],[fy,fx],order=1,mode='constant') for j in range(nb+1)],-1)
        j=np.clip(np.searchsorted(EDG_DOM,dd)-1,0,nb-1); e0=EDG_DOM[j]; e1=EDG_DOM[j+1]; r=np.arange(len(dd))
        n=cv[r,j]+np.clip((dd-e0)/(e1-e0),0,1)*(cv[r,j+1]-cv[r,j]); n=np.where(dd>0,n,0)
        return n.reshape(sh_).astype(np.float32)
    look.Wd=Wd; look.nsamp=int(ok.sum()); return look
_DS={}
def dual_tab(path=None):
    path=path or os.environ.get('DSTAB','/tmp/ds/doble7.npz')
    if path not in _DS: _DS[path]=dict(np.load(path))
    return _DS[path]
_CAV={}
def cavidad_boca(n=1024):
    """(21/12 noche, Agustin: "mejorar el sombreado en el pliegue de la boca") cuanta luz se pierde en el fondo de los pliegues de la boca, en
    las coordenadas de la textura de la cara (igual en todas las caras): surco de la nariz a la comisura, comisuras y bajo el labio inferior.
    La malla ahi es casi lisa y el mapa de oclusion no los tiene. SURCO / COMISURA = fuerza (0 = sin esto)."""
    k=(n,os.environ.get('SURCO','0.29'),os.environ.get('COMISURA','0.75'),os.environ.get('BOCA_MEZCLA','0.5'))      # BOCA_MEZCLA (21/12 23:56 local, Agustin: "la sombra de los labios no podes mezclarla con la original"): 0 = la original sin esto, 1 = la v37 entera
    if k in _CAV: return _CAV[k]
    yy,xx=(np.mgrid[0:n,0:n].astype(np.float32)+0.5)/n; m=np.zeros((n,n),np.float32)
    pt=np.array([(.417,.478),(.408,.505),(.398,.535),(.391,.565),(.390,.595),(.396,.622)]); t=np.linspace(0,1,60); q=np.linspace(0,1,len(pt)); cu=np.polyfit(q,pt[:,0],3); cv_=np.polyfit(q,pt[:,1],3)
    for s_ in (0,1):
        X=np.where(s_,1.003-xx,xx)
        for ti in t:
            u,v=np.polyval(cu,ti),np.polyval(cv_,ti); w=0.0085+0.0085*ti; f=float(k[1])*np.sin(np.pi*min(1,(ti*0.86+0.14)))**1.1
            x0,x1=int((u-.04)*n),int((u+.04)*n); y0,y1=int((v-.04)*n),int((v+.04)*n); r=(slice(y0,y1),slice(n-x1,n-x0) if s_ else slice(x0,x1))
            dx=X[r]-u; lado=np.where(dx<0,1.0,1.9)                       # del lado de la mejilla la caida es mas corta (el cachete vuelca sobre el surco)
            m[r]=np.maximum(m[r],f*np.exp(-((dx*lado/w)**2+((yy[r]-v)/.010)**2)))
        m=np.maximum(m,float(k[2])*np.exp(-(((X-.424)/.0085)**2+((yy-.6185)/.0075)**2)))
    m=np.maximum(m,0.18*np.exp(-(((xx-.5015)/.050)**2+((yy-.668)/.012)**2))); _CAV[k]=cv2.GaussianBlur(m,(0,0),n/1024*1.5)*float(k[3]); return _CAV[k]
def hair_sigma(hc,jit,ispel=None,isbar=None,isceja=None):
    """absorcion por radio (RGB) de cada pixel de pelo. PCOL = nombre de COLORES (otros colores) o vacio = Messi (textura + tono por
    melanina, PHEO = feomelanina / eumelanina, KCE = escala); MEL=0 = la cuenta vieja (sigma de la textura, gris)"""
    hc=np.clip(hc,0.02,0.98).astype(np.float32); sat=(np.log(hc)/FC_CH)**2
    if os.environ.get('MEL','1')=='0' and not os.environ.get('PCOL'): return sat
    Y=np.clip(hc@np.array([0.2126,0.7152,0.0722],np.float32),0.02,0.98); sY=(np.log(Y)/FC_CH)**2
    msk=np.ones(sY.shape,bool) if ispel is None else ~ispel
    med=np.median(sY[msk]) if msk.any() else 1.0; var=np.clip(sY/max(med,1e-4),0.4,2.5)**0.6
    pc=os.environ.get('PCOL','')
    if pc:
        ce0,cp0=COLORES[pc]; ce=ce0*var; cp=cp0*var
        if pc=='canoso': wh=jit<0.45; ce=np.where(wh,0.035,ce); cp=np.where(wh,0.012,cp)
    else:
        r=float(os.environ.get('PHEO','0.0'))
        if isbar is not None: r=np.where(isbar,float(os.environ.get('PHEO_BAR','0.25')),r)   # la barba de Messi es mas rojiza que el pelo
        ce=float(os.environ.get('KCE','1.3'))*sY/(0.697+r*0.4); cp=r*ce
        if isbar is not None:                            # (21/12 noche) barba dorada y brillante al sol: la textura de la barba es clara = poca melanina. KCE_BAR la oscurece sin tocar el pelo
            kb=float(os.environ.get('KCE_BAR','2.6')); ce=np.where(isbar,ce*kb,ce); cp=np.where(isbar,cp*kb,cp)
        if isceja is not None:                           # (21/12, Agustin: "no me gusta como la luz reacciona a la ceja") las cejas de Messi son castano
            kc=float(os.environ.get('KCE_CEJA','1.8'))   # oscuro (casi negras en las fotos 2026): mas melanina, sin el dorado de la textura aclarada
            ce=np.where(isceja,ce*kc,ce); cp=np.where(isceja,cp*0.5,cp)
        # (21/12, fotos de Agustin) reflejos naranjas en las puntas iluminadas: las hebras con textura clara quedaban con muy poca melanina.
        # CEMIN = piso de melanina como fraccion de la mediana (pelo y barba por separado); las canas van aparte (abajo)
        cm=float(os.environ.get('CEMIN','0'))
        if cm>0:
            for grp in ([np.ones(ce.shape,bool)] if isbar is None else [isbar,~isbar]):
                g_=grp&msk
                if g_.any(): ce=np.where(g_,np.maximum(ce,cm*np.median(ce[g_])),ce)
            cp=r*ce
        # (21/12, foto Messi 2026 f046) canas: la barba tiene pelos grises / blancos mezclados (sobre todo menton) y algunos en el pelo
        gb=float(os.environ.get('GRIS_BAR','0')); gp=float(os.environ.get('GRIS_PELO','0'))
        if (gb>0 and isbar is not None) or gp>0:
            jr=(jit*7919.0)%1.0                           # otro azar por pelo (jit ya se usa para el brillo)
            wh=(jr<gp) if gp>0 else np.zeros(jit.shape,bool)
            if isbar is not None and gb>0: wh=np.where(isbar,jr<gb,wh)
            if ispel is not None: wh&=~ispel
            if isceja is not None: wh&=~isceja
            ce=np.where(wh,0.05+0.10*jr,ce); cp=np.where(wh,0.02,cp)
    return (ce[...,None]*EUM+cp[...,None]*PHM).astype(np.float32)
def hair_light3(T,N,V,L,sa,jit,visSk,n,rough=0.30,db=0.7,kspec=1.0):
    """luz del pelo con dispersion doble (ver arriba). sa = absorcion RGB, n = pelos cruzados hacia el sol (mapa de opacidad), visSk =
    sombra de la piel. Devuelve el sol (RGB, multiplicar por el color del sol)."""
    D=dual_tab(); SA=D['SA']; shf0=float(D.get('SHF',0.05)); it=lambda k:np.interp(sa,SA,D[k]).astype(np.float32)
    af,ab,alf,alb,btf,btb=it('af'),it('ab'),it('alf'),it('alb'),it('btf'),it('btb')
    G=lambda B,th:np.exp(-0.5*th*th/(B*B))/(2.5066283*B)
    def Fr(c): m_=1-np.clip(c,0,1); return 0.04652+(1-0.04652)*m_**5
    sL=np.clip((T*L).sum(-1),-1,1); sV=np.clip((T*V).sum(-1),-1,1); VoL=(V*L).sum(-1)
    tI=np.arcsin(sL); tO=np.arcsin(sV); cD=np.maximum(np.cos(0.5*np.abs(tO-tI)),0.05); cTt=np.sqrt(np.clip(1-(sV/1.55)**2,0.05,1))
    Lp=L-sL[...,None]*T; Vp=V-sV[...,None]*T; cPhi=np.clip((Lp*Vp).sum(-1)/np.sqrt((Lp*Lp).sum(-1)*(Vp*Vp).sum(-1)+1e-8),-1,1); cHalf=np.sqrt(np.clip(0.5+0.5*cPhi,0,1))
    r=rough+(jit-0.5)*0.05; shf=shf0+(jit-0.5)*0.02; aR,aT,aTR=-2*shf,shf,4*shf; BR,BT,BTR=r*r,0.5*r*r,2*r*r
    npp=1.19/cD+0.36*cD; ia=1/npp; hh=np.clip(cHalf*(1+ia*(0.6-0.8*cPhi)),0,1)
    cGt=np.sqrt(np.clip(1-(hh*ia)**2,0,1)); cGt2=np.sqrt(1-(0.5*ia)**2)
    absT=np.exp(-sa*(2*cGt/cTt)[...,None]); absTR=np.exp(-sa*(4*cGt2/cTt)[...,None])
    n3=n[...,None]; Tg=(np.exp(-n)*visSk)[...,None]; Tsc=np.maximum(np.exp(-n3*(1-af))-np.exp(-n3),0)*visSk[...,None]   # Poisson: 1, 2, 3... pelos cruzados
    sf2=(n3*btf*btf).mean(-1); kAz=1-np.exp(-n)
    fT=Fr(cD*np.sqrt(np.clip(1-hh*hh,0,1))); fTR=Fr(cD*0.5); fR=Fr(np.sqrt(np.clip(0.5+0.5*VoL,0,1)))
    NR=0.25*cHalf; NT=np.exp(-3.65*cPhi-3.98); NTR=np.exp(17*cPhi-16.78)
    def lob(ex,mixA):
        bR=np.sqrt((BR*1.41421356*np.maximum(cHalf,0.05))**2+ex); bT=np.sqrt(BT*BT+ex); bTR=np.sqrt(BTR*BTR+ex)
        R=G(bR,sL+sV-aR)*(NR*(1-mixA)+0.159*mixA)*fR
        TT=G(bT,sL+sV-aT)*(NT*(1-mixA)+0.131*mixA)*(1-fT)**2
        TRT=G(bTR,sL+sV-aTR)*(NTR*(1-mixA)+0.120*mixA)*(1-fTR)**2*fTR
        ks=np.asarray(kspec,np.float32); ks=ks[...,None] if ks.ndim else ks
        # (21/12, fotos de Agustin: brillo gris suave, sin reflejos naranjas) HRK = ganancia del brillo blanco R, HTRT = del segundo brillo coloreado
        return R[...,None]*ks*float(os.environ.get('HRK','1'))+TT[...,None]*absT+TRT[...,None]*absTR*ks*float(os.environ.get('HTRT','1'))
    # parte LOCAL de vuelta (Zinke 2008 ec. 11-14): luz que entra al peinado, rebota hacia atras en un pelo y vuelve
    af2=af*af; q1=np.maximum(1-af2,1e-3); A1=ab*af2/q1; A3=ab**3*af2/q1**3; Ab=A1+A3
    Db=alb*(1-2*ab*ab/q1**2)+alf*(2*q1**2+4*af2*ab*ab)/q1**3
    Sb=(1+db*af2)*(ab*np.sqrt(2*btf**2+btb**2)+ab**3*np.sqrt(2*btf**2+3*btb**2))/(ab+ab**3*(2*btf+3*btb))
    xs=(sL+sV)[...,None]; cd2=(cD*cD)[...,None]                       # alfa / beta en las mismas unidades que los lobulos (seno L + seno V)
    fb=2*Ab*G(Sb,xs-Db)/(np.pi*cd2); fbs=2*Ab*G(np.sqrt(Sb*Sb+sf2[...,None]),xs-Db)/(np.pi*cd2)
    return np.pi*(Tg*(lob(0.0,0.0)+db*fb)+Tsc*(lob(sf2,kAz)+np.pi*db*fbs))
def hair_ms_color(sa): return np.exp(-FC_CH*np.sqrt(np.maximum(sa,0)))          # color de la dispersion multiple (Chiang): el del ambiente
def sweat_maps(sc,amount,face_fmdl='/tmp/mr/orig/face_high.fmdl',res=2048,seed=4):
    """Transpiracion como la arma el mod (5ce3 + pes_sweat2): pelicula por zonas (frente, nariz y labio de arriba primero) y perlado de
    gotitas quietas de 0.35 a 0.6 mm, alguna mas grande. Devuelve en la UV de la cara: pelicula 0..1 y altura de las gotas en mm."""
    sys.path.insert(0,'/home/user/Pes_GraphicalUpgrade/tools/sss_mapas'); import brillo_aspereza_cara as bz
    Z=bz.zonas(face_fmdl,1024); sm=bz.sm; lab=sm(Z['labio'],0.45,0.85)
    zone=np.clip(Z['frente']*1.0+sm(Z['entrecejo'],0.2,0.6)*0.9+sm(Z['nariz'],0.25,0.75)*0.9+sm(Z['labio'],0.08,0.3)*(1-lab)*0.8+sm(Z['menton'],0.55,0.9)*0.55+sm(Z['mejilla'],0.3,0.7)*0.45+sm(Z['cuello'],0.3,0.7)*0.5,0.25,1)*Z['piel']*(1-lab)
    zone=zone*(1-np.clip(sm(Z['parpado'],0.15,0.5),0,1)); prog=np.clip(amount*(0.35+1.1*zone),0,1); film=cv2.resize(np.clip(prog*zone,0,1).astype(np.float32),(res,res))
    skin=sc.M==0; F=sc.F[skin&(sc.K==0)]; e1=sc.V[F[:,1]]-sc.V[F[:,0]]; e2=sc.V[F[:,2]]-sc.V[F[:,0]]; d1=sc.UV[F[:,1]]-sc.UV[F[:,0]]; d2=sc.UV[F[:,2]]-sc.UV[F[:,0]]
    mmtx=float(np.sqrt(np.linalg.norm(np.cross(e1,e2),axis=1).sum()/np.abs(d1[:,0]*d2[:,1]-d1[:,1]*d2[:,0]).sum()))*1000/res         # mm por texel
    rng=np.random.default_rng(seed); dA=np.clip((film-0.35)/0.65,0,1); pr=0.22*mmtx*mmtx*dA; ys,xs=np.nonzero(rng.random((res,res))<pr); H=np.zeros((res,res),np.float32)
    for y,x in zip(ys,xs):
        rmm=rng.choice([0.35,0.6,1.1],p=[0.55,0.40,0.05])*rng.uniform(0.8,1.25); R=rmm/mmtx; k=int(R)+2
        y0,y1,x0,x1=max(y-k,0),min(y+k+1,res),max(x-k,0),min(x+k+1,res); yy,xx=np.mgrid[y0:y1,x0:x1]; r2=((yy-y)**2+(xx-x)**2)/(R*R)
        H[y0:y1,x0:x1]=np.maximum(H[y0:y1,x0:x1],0.45*rmm*np.sqrt(np.clip(1-r2,0,1)))
    print('transpiracion %.2f: %.3f mm por texel, %d gotas'%(amount,mmtx,len(ys))); sc.swF=film; sc.swH=H
    ntr=int(os.environ.get('RASTROS','0'))
    if ntr>0:      # CAMINOS MOJADOS (Agustin 15/12: "como si hubiera tenido gotas cayendo hace rato", "mojado en ciertas partes"): cada gota que
        # resbalo deja un camino mojado, mas liso y brilloso que la piel de al lado. El camino sigue la gravedad sobre la superficie de la cara.
        FR=512; fld=np.zeros((FR,FR,2),np.float32); stp=np.zeros((FR,FR),np.float32); p0=sc.V[F[:,0]]; a0=sc.UV[F[:,0]]
        nrm=nz(np.cross(e1,e2)); g=np.array([0,-1.0,0]); gt=g-nrm*(nrm@g)[:,None]                    # gravedad sobre el plano del triangulo
        E11=(e1*e1).sum(1); E12=(e1*e2).sum(1); E22=(e2*e2).sum(1); b1=(gt*e1).sum(1); b2=(gt*e2).sum(1); det=np.maximum(E11*E22-E12*E12,1e-20)
        al=(b1*E22-b2*E12)/det; be=(b2*E11-b1*E12)/det; duv=al[:,None]*d1+be[:,None]*d2; duv=duv/np.maximum(np.linalg.norm(duv,axis=1,keepdims=True),1e-9); stf=np.linalg.norm(gt,axis=1)
        for i in range(len(F)):
            pts=np.round(sc.UV[F[i]]*FR).astype(np.int32); cv2.fillConvexPoly(fld,pts,(float(duv[i,0]),float(duv[i,1]))); cv2.fillConvexPoly(stp,pts,float(stf[i]))
        fld=cv2.GaussianBlur(fld,(0,0),2.0); stop=cv2.resize((np.clip(sm(Z['ceja'],0.25,0.6)+sm(Z['parpado'],0.15,0.5)+lab,0,1)).astype(np.float32),(FR,FR)); cov=cv2.resize(Z['piel'],(FR,FR))
        TR=np.zeros((res,res),np.float32); pz=np.clip(film-0.5,0,1).ravel().astype(np.float64); sd=rng.choice(res*res,ntr,p=pz/pz.sum()); nt=0
        for q in sd:
            x,y=(q%res)/res,(q//res)/res; pts=[]; L=int(rng.uniform(140,520)); lat=0.0; wd=rng.uniform(1.4,3.0)/mmtx
            for k_ in range(L):
                ix,iy=min(int(x*FR),FR-1),min(int(y*FR),FR-1)
                if cov[iy,ix]<0.5 or stop[iy,ix]>0.5 or stp[iy,ix]<0.12: break
                d=fld[iy,ix]; n_=np.hypot(d[0],d[1])
                if n_<1e-3: break
                lat=0.94*lat+rng.normal(0,0.10); x+=(d[0]/n_-d[1]/n_*lat)/res; y+=(d[1]/n_+d[0]/n_*lat)/res; pts.append((x*res,y*res))
            if len(pts)<40: continue
            pa=np.array(pts,np.float32); nt+=1
            for j in range(0,len(pa)-8,8):      # tramos: el rastro arranca fino, se ensancha y se corta de a poco
                f_=j/len(pa); cv2.polylines(TR,[np.round(pa[j:j+9]).astype(np.int32)],False,float(min(1.0,0.35+2.5*f_)*min(1.0,4*(1-f_))),max(1,int(round(wd*(0.6+0.4*min(1,3*f_))))),cv2.LINE_AA)
        # + zonas mojadas en manchas (sienes, entrecejo, bajo la nariz, cuello): ruido suave de ~8 mm recortado, solo donde ya hay pelicula
        nb=cv2.GaussianBlur(rng.standard_normal((res,res)).astype(np.float32),(0,0),8.0/mmtx); nb=nb/nb.std(); patch=np.clip((nb-0.55)/0.5,0,1)*np.clip((film-0.3)/0.4,0,1)
        sc.swT=np.clip(cv2.GaussianBlur(TR,(0,0),1.6)+0.75*patch,0,1); print('caminos mojados: %d, manchas mojadas en %.0f %% de la piel con sudor'%(nt,100*(patch>0.3).sum()/max((film>0.3).sum(),1)))
def aces(x): return np.clip(x*(2.51*x+0.03)/(x*(2.43*x+0.59)+0.14),0,1)
def pel_vis(V,L,sh,mm_eq):
    """(21/12, Agustin: "la pelusa no deberia renderizarse todo el tiempo") igual que pes_hairown: la pelusa solo de cerca (mm por pixel
    de una pantalla de 1920: entera hasta 0.35, nada desde 0.7) y con el sol del otro lado (contraluz o rasante), fuera de la sombra"""
    if os.environ.get('PELSIEMPRE')=='1': return 1.0
    bk=np.clip(0.5-0.5*(V*L).sum(-1),0,1); sh=np.asarray(sh,np.float32)
    if sh.ndim>2: sh=sh.mean(-1)
    return (1-sm_(0.35,0.7,mm_eq))*sm_(0.4,0.8,bk)*sm_(0.05,0.5,sh)
def sm_(a,b,x):
    t=np.clip((np.asarray(x,np.float32)-a)/(b-a),0,1); return t*t*(3-2*t)
_WR={}
def wr_maps():
    if not _WR:
        from PIL import Image as _I
        for k in 'ab':
            T=np.asarray(_I.open('/home/user/Pes_GraphicalUpgrade/package/PES21FX/textures/pes_wrinkle_depth_%s.dds'%k).convert('RGBA')).astype(np.float32)/255
            _WR[k]=T; _WR[k+'B']=cv2.GaussianBlur(T,(0,0),8.0)          # ~3 mips mas arriba (~4 mm): el promedio de los alrededores
    return _WR
def render(sc,yaw,pitch,sunAz,sunEl,W=760,H=760,dist=0.6,fpx=2600,cy=1.70,cz=0.06,ss=3,sun=3.3,expo=0.42,gion=True,cx=0.0):
    W0,H0=W,H;W*=ss;H*=ss;fpx*=ss; C=np.array([cx,cy,cz]); R=rotm(yaw,pitch); F=sc.F; mmpx=dist/fpx*1000
    S=sc.proj(R,C,dist,fpx,W,H); zb,tid,bc=rast(S[F,0],S[F,1],S[F,2],sc.UV[F,0],sc.UV[F,1],sc.K,sc.ah,sc.af,W,H,0.35)
    sc.dbg_tid=tid; Wf,Hf,x0_,y0_=W,H,0,0
    if os.environ.get('RECORTE','1')=='1' and (tid>=0).any():      # (21/12 noche) solo se calcula el rectangulo de la cabeza (el fondo aparte): menos RAM y mas rapido
        yy_=np.nonzero((tid>=0).any(1))[0]; xx_=np.nonzero((tid>=0).any(0))[0]; g_=12*ss
        y0_=max(yy_[0]-g_,0)//ss*ss; x0_=max(xx_[0]-g_,0)//ss*ss; y1_=min((yy_[-1]+g_)//ss*ss+ss,H); x1_=min((xx_[-1]+g_)//ss*ss+ss,W)
        tid=np.ascontiguousarray(tid[y0_:y1_,x0_:x1_]); bc=np.ascontiguousarray(bc[y0_:y1_,x0_:x1_]); zb=zb[y0_:y1_,x0_:x1_]; H,W=tid.shape
    f4=lambda a:np.asarray(a,np.float32); bc=f4(bc)
    b=np.concatenate([bc,1-bc.sum(2,keepdims=True)],2); t=np.maximum(tid,0); f=F[t]
    itp=lambda A:A[f[...,0]]*b[...,0:1]+A[f[...,1]]*b[...,1:2]+A[f[...,2]]*b[...,2:3]
    uv=itp(sc.UV).astype(np.float32); uv2=itp(sc.UV2).astype(np.float32); N=f4(nz(itp(f4(sc.N)))); P=f4(itp(f4(sc.V))); m=tid>=0
    ishair=(sc.K[t]==1)&m; iseye=(sc.M[t]==2)&m; isskin=m&~ishair&~iseye; skf=isskin.astype(np.float32)
    pd=None
    if os.environ.get('PORES','0')=='1':                 # (21/12) normal map de la cara + poros + rugosidad del juego (piel_detalle.py)
        import piel_detalle; pd=piel_detalle.detalle(P,N,uv,isskin,mmpx,fuerza=float(os.environ.get('PORESK','1')))
        Ngeo_=N.copy(); N=np.where(isskin[...,None],pd['N'],N)
    alb=(np.where((sc.M[t]==1)[...,None],bil(sc.hair2,uv2[...,0],uv2[...,1])[...,:3],bil(sc.face,uv[...,0],uv[...,1])[...,:3]).astype(np.float32)/255)**2.2
    if getattr(sc,'ORC',None) is not None and len(sc.ORC)==len(sc.V):   # (21/12) boca por dentro (cara_anim26): color por vertice
        orc=(sc.M[t]==3)&m; alb=np.where(orc[...,None],itp(sc.ORC).astype(np.float32),alb)
    wrkC=None; wrR=None
    if getattr(sc,'wrW',None) is not None:               # (21/12) ARRUGAS DEL MOD (pes_wrdepth.hlsli, x15 = 2): mapas de profundidad por zona
        wa,wb=[np.asarray(x,np.float32) for x in sc.wrW]; WD=wr_maps()
        fr_,ce_,oj_,su_=wa; eG=np.clip(min(ce_,oj_)*max(su_,wb[2])*2,0,1); eS=np.sqrt(np.clip(oj_*su_,0,1))*np.clip(1-1.5*ce_,0,1)*(1-eG)
        eA=ce_*np.clip(1-0.8*fr_,0,1)*(1-eS)*(1-eG); eU=fr_*np.clip(1-1.5*ce_,0,1)*np.clip(1-1.5*su_,0,1)      # PesWrEmotion
        wa=np.clip(wa*np.array([(1-.6*eS)*(1-.5*eA)*(1+.25*eU),(1-.7*eS)*(1+.35*eA)*(1-.8*eU),(1+.3*eS)*(1-.35*eA)*(1-.8*eU),(1+.15*eS)*(1-.3*eU)]),0,1)
        wb=np.clip(wb*np.array([(1-.75*eS)*(1+.3*eA),(1-.55*eS)*(1+.3*eA),1+.4*eG,(1+.45*eS)*(1-.6*eA)*(1-.6*eU)]),0,1)
        emo=np.clip(1-.55*eS+.7*eA+.5*eG-.2*eU,0.4,1.8); ageK=0.5                                             # sin edad: adulto (PesWrAge)
        tA=np.array([.2,.12,.2,.05])*(1-ageK); tB=np.array([.12,.22,.16,.08])*(1-ageK)
        wa=np.clip((wa-tA)/(1-tA),0,1); wb=np.clip((wb-tB)/(1-tB),0,1)
        gA=0.5*np.array([.65,.85,.65,.95])+0.5*np.array([1.4,1.25,1.45,1.2]); gB=0.5*np.array([.8,.6,.7,.9])+0.5*np.array([1.2,1.4,1.4,1.15])
        sh_=(0.08+0.30*ageK)*emo; pa=1+sh_*wa; pb=1+sh_*wb
        ka=np.array([3.44,3.91,3.08,3.64])*wa**0.8*gA; kb=np.array([2.20,3.13,4.32,2.29])*wb**0.8*gB
        def dS(A,B): return (ka*np.maximum(A,1e-4)**pa).sum(-1)+(kb*np.maximum(B,1e-4)**pb).sum(-1)
        sm_=lambda T,du=0,dv=0: bil(T,uv[...,0]+du,uv[...,1]+dv)
        tw=WD['a'].shape[1]; e=1.5/tw; mmT=1.5*0.55*1024/tw
        d=dS(sm_(WD['a']),sm_(WD['b'])); gx=(dS(sm_(WD['a'],e),sm_(WD['b'],e))-dS(sm_(WD['a'],-e),sm_(WD['b'],-e)))/(2*mmT)
        gy=(dS(sm_(WD['a'],0,e),sm_(WD['b'],0,e))-dS(sm_(WD['a'],0,-e),sm_(WD['b'],0,-e)))/(2*mmT)
        dB=dS(sm_(WD['aB']),sm_(WD['bB']))
        zE_=np.clip((0.352-uv[...,1])/0.022,0,1)*np.clip((0.085-np.abs(uv[...,0]-0.502))/0.03,0,1) if os.environ.get('ARRUZONA','1')=='1' else np.ones_like(d); gx=gx*zE_; gy=gy*zE_; d=dB+(d-dB)*zE_      # (22/12, Agustin marco el costado de la nariz) el mapa del entrecejo sigue hasta el lagrimal y la nariz: aca solo entre las cejas
        sur=np.clip((d-dB)/0.45,0,1)*isskin; cre=0.7*np.clip((dB-d)/0.45,0,1)*isskin                          # surco / piel juntada
        Px,Py=np.gradient(P,axis=1),np.gradient(P,axis=0); ux,uy=np.gradient(uv[...,0],axis=1),np.gradient(uv[...,0],axis=0); vx,vy=np.gradient(uv[...,1],axis=1),np.gradient(uv[...,1],axis=0)
        det=ux*vy-uy*vx; det=np.where(np.abs(det)<1e-12,1e-12,det)
        dPu=nz((Px*vy[...,None]-Py*vx[...,None])/det[...,None]); dPv=nz((Py*ux[...,None]-Px*uy[...,None])/det[...,None])   # dP/du, dP/dv (v hacia abajo)
        N=np.where(isskin[...,None],nz(N+(dPu*gx[...,None]+dPv*gy[...,None])*float(os.environ.get('WRN','1.0'))),N)   # la normal se inclina hacia el fondo del surco
        wrkC=1-0.55*sur; wrR=(sur,cre); sc.dbg_wr=dict(wa=wa,wb=wb,d=d)
    if getattr(sc,'wrk',None) is not None:                # (21/12) sangre por tension de la piel (cara_anim26.strain): comprimida mas roja, estirada palida
        wk=itp(sc.wrk); comp=np.clip(wk[...,0]*3.0,0,1)*isskin; strc=np.clip(wk[...,1]*3.0,0,1)*isskin
        blood=np.stack([1+0.10*comp-0.04*strc,1-0.10*comp+0.02*strc,1-0.08*comp+0.03*strc],-1)
        alb=np.where(isskin[...,None],alb*blood,alb).astype(np.float32)
    az=float(np.deg2rad(sunAz));el=float(np.deg2rad(sunEl)); L=np.array([np.sin(az)*np.cos(el),np.sin(el),np.cos(az)*np.cos(el)])
    up=np.array([0,1.0,0]); xx=nz(np.cross(up,L)); yy=np.cross(L,xx); RL=np.stack([xx,yy,L]); SW=3000; sfp=SW/0.36
    SL=sc.proj(RL,C,1.0,sfp,SW,SW,ortho=True); ksun_=(L.tobytes(),C.tobytes(),len(F),float(np.asarray(sc.V)[::97].sum())); g0_=getattr(sc,'_sol',None)
    if g0_ is not None and g0_[0] is sc.V and g0_[1]==ksun_: zl,ltid=g0_[2],g0_[3]          # (21/12 noche) mismo sol y misma cabeza: el mapa sirve para la otra vista
    else: zl,ltid,_=rast(SL[F,0],SL[F,1],SL[F,2],sc.UV[F,0],sc.UV[F,1],sc.K,sc.ah,sc.af,SW,SW,0.35); sc._sol=[sc.V,ksun_,zl,ltid,None]
    zsk=np.where((ltid>=0)&(sc.K[np.maximum(ltid,0)]!=1),zl,-1e9).astype(np.float32)      # para la luz que cruza la piel solo cuenta piel que ve el sol (el pelo iluminado no es entrada)
    L_=L; L=f4(L); q=(P-f4(C))@f4(RL.T); lx=(sfp*q[...,0]+SW/2).astype(np.float32); ly=(-sfp*q[...,1]+SW/2).astype(np.float32); lz=(-(1.0-q[...,2])).astype(np.float32)
    eye=C+R.T@np.array([0,0,dist]); Vw=f4(nz(f4(eye)-P)); nl=(N*L).sum(-1).astype(np.float32); nv=np.clip((N*Vw).sum(-1),0,1); Hh=nz(Vw+L); nh=np.clip((N*Hh).sum(-1),0,1)
    rot=np.random.default_rng(11).uniform(0,2*np.pi,m.shape).astype(np.float32); sh=pcss(zl,lx,ly,lz,nl,sfp,rot)
    zc=cv2.remap(cv2.GaussianBlur(np.where(zl>-1e8,zl,0).astype(np.float32),(0,0),2),lx,ly,cv2.INTER_LINEAR); thick=np.clip(zc-lz,0,0.2)
    # (21/12) color del sol segun la altura (comparado con la foto de Messi 2026 a pleno sol: el render salia 10 grados mas amarillo):
    # bajo (5 grados) calido, alto (60) casi blanco. SUNC=viejo deja el color fijo de antes.
    if os.environ.get('SUNC')=='viejo': sunc=np.array([1.0,0.95,0.86],np.float32)*sun
    else: _k=float(np.clip((sunEl-5)/55,0,1)); sunc=(np.array([1.0,0.86,0.70])*(1-_k)+np.array([1.0,0.97,0.93])*_k).astype(np.float32)*sun
    if os.environ.get('SOLBLANCO','0')=='1': sunc=np.array([1.0,0.97,0.93],np.float32)*sun                    # luz de estudio
    h5=getattr(sc,'hmod',0)==5
    if h5:                                               # (21/12) mapa de opacidad del pelo desde el sol + sombra del sol solo por la piel
        if sc._sol[4] is None: Fs_=F[sc.K!=1]; sc._sol[4]=rast(SL[Fs_,0],SL[Fs_,1],SL[Fs_,2],sc.UV[Fs_,0],sc.UV[Fs_,1],sc.K[sc.K!=1],sc.ah,sc.af,SW,SW,0.35)[0]
        zls=sc._sol[4]
        domS=hair_dom(sc,L_,C); nS=np.zeros(m.shape,np.float32); mh_=m&ishair; ms_=m&~ishair; nS[mh_]=domS(P[mh_]); nS[ms_]=domS(P[ms_],True); sc.dbg_n=nS
        ispelA=ishair&sc.PEL[t]; hcA=np.clip(alb*2.2,0,1); jitA=sc.jit[t]
        isbarA=ishair&(sc.KND[t]==0) if getattr(sc,'KND',None) is not None else None
        iscjA=ishair&(sc.KND[t]==2) if getattr(sc,'KND',None) is not None else None
        saH=hair_sigma(hcA[ishair],jitA[ishair],ispelA[ishair],None if isbarA is None else isbarA[ishair],None if iscjA is None else iscjA[ishair]); _np=~ispelA[ishair]; sc.dbg_sa=np.median(saH[_np],0) if _np.any() else getattr(sc,'sa_ref',np.ones(3))      # sin pelos en la escena (los dibuja fisica35_video.py): color de sa_ref
        afA=np.array([np.interp(sc.dbg_sa[i],dual_tab()['SA'],dual_tab()['af']) for i in range(3)],np.float32)
        Tsk=np.exp(-nS[...,None]*(1-afA))                # lo que el pelo deja pasar hacia la piel: huecos + luz tenida que cruzo pelos
        if os.environ.get('RAYITAS','1')=='1':           # (21/12 noche: rayitas rojas en la frente, bajo el pelo) eran la sombra de pelos sueltos: salia roja porque la
            # luz tenida que cruza el pelo se sumaba en el mismo punto, y encima el SSS vuelve a enrojecer. Esa luz sale en abanico: cae repartida en
            # ~3 mm. Los huecos (exp(-n)) no tienen color; su borde mide lo que un mechon fino (SOMFLQ 1.1 mm; con 0.5 el SSS lo volvia una linea roja), sin escalones del mapa.
            pf_=(m&~ishair).astype(np.float32); T0=np.exp(-nS)[...,None]; T1=np.maximum(Tsk-T0,0)
            T0=mblur(T0[...,0],pf_,float(os.environ.get('SOMFLQ','1.1'))/mmpx)[...,None]; T1=np.stack([mblur(T1[...,i].astype(np.float32),pf_,3.0/mmpx) for i in range(3)],-1); Tsk=np.where(ishair[...,None],Tsk,np.clip(T0+T1,0,1)).astype(np.float32)
    # ---- luz global: rayos desde cada punto (a 1/ss de resolucion), por clase (pelo / resto) para no mezclar al agrandar
    def litf(c):
        qq=(c-C)@RL.T; ix=np.clip((sfp*qq[:,0]+SW/2).astype(int),0,SW-1); iy=np.clip((-sfp*qq[:,1]+SW/2).astype(int),0,SW-1); return (zl[iy,ix]<=-(1.0-qq[:,2])+0.002).astype(np.float32)
    o=ss//2; Pl=P[o::ss,o::ss]; Nl=N[o::ss,o::ss]; ml=m[o::ss,o::ss]; hl=ishair[o::ss,o::ss]
    if gion:
        El=gi(sc,Pl,Nl,ml,L,sunc,sunEl,litf,luz=(zl,C,RL,sfp,SW)); Ea=np.zeros(m.shape+(3,),np.float32)
        for cls,full in ((hl,ishair),(ml&~hl,m&~ishair)):
            wq=cv2.GaussianBlur(cls.astype(np.float32),(0,0),1.2); e=np.stack([cv2.GaussianBlur(El[...,i]*cls,(0,0),1.2)/np.maximum(wq,1e-3) for i in range(3)],-1)
            Ea=np.where(full[...,None],cv2.resize(e,(W,H),interpolation=cv2.INTER_LINEAR),Ea)
    else: Ea=(np.array([0.55,0.68,0.95],np.float32)*0.34*(0.6+0.4*N[...,1:2])).astype(np.float32)
    # ---- piel
    if pd is not None and os.environ.get('NCOLOR','1')=='1':
        # (21/12) NORMAL POR COLOR (UE5 / Activision, Jimenez 2015): la luz roja entra mas hondo en la piel y "no ve" el relieve fino: para el
        # rojo la normal es casi la de la malla, el verde a medias y el azul la entera (poros, arrugas finas). El poro y la arruga se ven en el
        # brillo y en los tonos frios, no quedan grabados en rojo.
        mixc=[float(x) for x in os.environ.get('MIXC','0.45,0.38,0.30').split(',')]; nlC=np.stack([((Ngeo_*mc+N*(1-mc))*L).sum(-1)/np.maximum(np.linalg.norm(Ngeo_*mc+N*(1-mc),axis=-1),1e-6) for mc in mixc],-1)
        nlC=np.where(isskin[...,None],nlC,nl[...,None]).astype(np.float32)
    else: nlC=nl[...,None]
    s1=sh if not h5 else pcss(zls,lx,ly,lz,nl,sfp,rot)
    # (21/12, Agustin: "la sombra con penumbra") PENUMBRA CON COLOR en la piel (Jimenez 2015 / Activision): la luz del sol entra por el lado
    # iluminado y sale 1-2 mm adentro de la sombra, mas el rojo que el azul: el borde de la sombra es ancho y rojizo, no un corte (la sombra
    # de la mandibula sobre el cuello salia casi dura). PEN = ancho en mm por canal (R,G,B); PEN=0 = sin esto.
    _pen=[float(x) for x in os.environ.get('PEN','1.6,1.4,1.3').split(',')]
    if max(_pen)>0: s1=np.stack([np.where(isskin,mblur(s1,skf,pw_/mmpx),s1) if pw_>0 else s1 for pw_ in _pen],-1)
    else: s1=s1[...,None]
    E=np.clip(nlC,0,1)*s1*sunc if not h5 else np.clip(nlC,0,1)*s1*Tsk*sunc
    if pd is not None:
        hzE=np.clip(((Ngeo_*L).sum(-1)+0.15)/0.30,0,1); E=E*np.where(isskin,hzE*hzE*(3-2*hzE),1.0)[...,None]
    if pd is not None: E=E*np.clip(np.abs(nl)+2*pd['ao']**2-1,0,1)[...,None]            # micro sombra del poro (Chan 2018, la del mod)
    if wrkC is not None: E=E*wrkC[...,None]
    if getattr(sc,'occ',None) is not None: E=E*(1-sc.occk*cv2.remap(sc.occ,uv[...,0]*sc.occ.shape[1]-0.5,uv[...,1]*sc.occ.shape[0]-0.5,cv2.INTER_LINEAR))[...,None]
    cav=None
    if os.environ.get('PLIEGUE','1')=='1' and getattr(sc,'own',None) is not None:   # fondo del pliegue: menos luz, y la que queda mas roja (rebota piel contra piel)
        cm_=cavidad_boca(); cav=np.where(isskin,cv2.remap(cm_,uv[...,0]*cm_.shape[1]-0.5,uv[...,1]*cm_.shape[0]-0.5,cv2.INTER_LINEAR),0).astype(np.float32)
        tc=1-cav[...,None]*np.array([0.90,1.0,1.02],np.float32); E=E*tc; Ea=Ea*tc
    # (21/12, Agustin: "le falta paso de la luz ... al sss") mas luz que cruza (kS 1.4 -> TRK 1.9) y menos roja pura en el cartilago: lo que
    # cruza 2-4 mm de oreja / aleta de la nariz sale naranja rojizo (G/R ~0.4 en fotos a contraluz), no rojo (G/R 0.28 medido en el timelapse)
    orj=np.clip((np.abs(P[...,0])-0.060)/0.006,0,1)*isskin*np.clip((P[...,1]-1.60)/0.01,0,1)*np.clip((1.77-P[...,1])/0.01,0,1)
    trans=sun_scatter(zsk,lx,ly,lz,nl,-(L*Vw).sum(-1),sfp,fix=True,kS=float(os.environ.get('TRK','1.9')))*sunc*np.array([float(x) for x in os.environ.get('TRT','1,1.45,1.25').split(',')],np.float32)
    if getattr(sc,'own',None) is not None and os.environ.get('TRGROSOR','1')=='1':
        # (21/12, mancha roja en el entrecejo) la luz que cruza solo donde la piel es FINA de verdad (grosor horneado del mapa propio, R = raiz(grosor
        # / 30 mm), como PesV5ThinT del juego: < 5-14 mm): en un pliegue de la frente el atlas veia "entra por un lado y sale por el otro"
        thT=cv2.remap(sc.own[...,0],uv[...,0]*sc.own.shape[1]-0.5,uv[...,1]*sc.own.shape[0]-0.5,cv2.INTER_LINEAR)**2*30.0
        trans=trans*np.maximum(1-np.clip((thT-12.0)/12.0,0,1),orj)[...,None]        # (22/12: la oreja no pasa por este corte, el mapa la marca de 21 a 30 mm y apagaba 9 / 10 de su luz) 12 mm o menos entera (oreja 8, aletas 4-7, parpados 12), 24 mm o mas nada (entrecejo 26, frente 30)
    ala=np.clip(1-np.maximum(np.abs(P[...,0])-0.022,0)/0.006,0,1)*isskin*(np.abs(P[...,1]-1.683)<0.022)*(P[...,2]>0.06); trans=trans*(1-float(os.environ.get('ALA','0.55'))*ala)[...,None]   # base de la aleta de la nariz: salia rojo encendido
    dp_=np.minimum(*[np.linalg.norm((P-c_)*np.array([0.8,1.1,0.6]),axis=-1) for c_ in EYE]); trans=trans*(1-float(os.environ.get('PARPLUZ','0.6'))*np.exp(-(np.maximum(dp_-0.012,0)/0.007)**2)*isskin)[...,None]      # parpado de abajo: mancha naranja en el borde de la sombra
    if os.environ.get('LAGROSA','1')!='0': trans=trans*(1-0.92*np.exp(-((np.abs(P[...,0])-0.0195)*1000/2.6)**2-((P[...,1]-1.7035)*1000/3.5)**2)*(P[...,2]>0.10))[...,None]      # rincon del ojo en sombra: la lamina de la malla dejaba una rayita roja encendida
    trans=trans*np.clip((P[...,1:2]-1.640)/0.015,0,1)      # el cuello mide mas de 100 mm: no lo cruza la luz (el corte abierto de la malla se veia como un borde rojo)
    # (21/12, informe) lo que cruza la oreja salia rojo puro (verde / rojo 0.07-0.2; en fotos a contraluz ~0.4): parte de esa luz cruza 1-2 mm de
    # borde y sale naranja. Se lleva el color, con la MISMA luminancia, a uno que despues de pasar por el color
    # de la piel (que se multiplica abajo) da verde / rojo ~0.4, como la oreja de la foto de la medalla (0.36-0.45). OREJAN = cuanto.
    oN=float(os.environ.get('OREJAN','0.9')); tcN=np.array([1.0,0.68,0.44],np.float32); lw_=np.array([0.2126,0.7152,0.0722],np.float32)
    trans=trans*(1-oN)+oN*((trans@lw_)/float(tcN@lw_))[...,None]*tcN
    # (22/12, foto con el sol a 21 grados de atras: la oreja encendida) en la malla del juego la oreja es maciza, pegada a la cabeza, y la luz "cruzaba" 2 a 3 cm: no salia nada.
    # Aca se usa el grosor de una oreja de verdad (2.5 mm en el borde, 6 mm contra la cabeza) si el sol le llega por atras (rayo que sale 2 cm hacia el sol y no choca con nada)
    kO=float(os.environ.get('OREJAK','1.8')); mO=orj>0.02
    if kO>0 and mO.any():
        vO=(~sc.gr.intersects_any(np.asarray(P[mO],np.float64)+np.asarray(L,np.float64)*0.020,np.repeat(np.asarray(L,np.float64)[None],int(mO.sum()),0))).astype(np.float32); eO=np.zeros(nl.shape,np.float32); gO=2.5+3.5*np.clip((0.088-np.abs(P[...,0][mO]))/0.022,0,1)
        eO[mO]=vO*np.clip((0.30-nl[mO])/0.45,0,1)*orj[mO]; eO=mblur(eO,skf,2.0/mmpx)
        if os.environ.get('OREJAUE','1')=='1':           # (22/12, video de Unreal a contraluz) la oreja no se enciende pareja: el borde fino sale naranja, el cartilago grueso rojo profundo. Cada color se apaga segun los mm que cruza
            cO=(cv2.remap(sc.own[...,1],uv[...,0]*sc.own.shape[1]-0.5,uv[...,1]*sc.own.shape[0]-0.5,cv2.INTER_LINEAR)*2-1)*100 if getattr(sc,'own',None) is not None else np.zeros_like(eO); cO=mblur(cO.astype(np.float32),skf,0.9/mmpx)
            gT=np.zeros_like(eO); gT[mO]=2.2+4.6*np.clip((0.088-np.abs(P[...,0][mO]))/0.022,0,1)**0.8; gT=np.clip(gT+float(os.environ.get('OREJAREL','2.4'))*np.clip(cO/55,-0.8,1.4),1.3,11)
            lO=np.array([float(x) for x in os.environ.get('OREJALIB','3.6,1.55,1.15').split(',')],np.float32); trans=trans*(1-0.7*np.clip(eO*3,0,1))[...,None]+eO[...,None]*np.exp(-gT[...,None]/lO)*np.array([1.0,0.72,0.50],np.float32)*sunc*float(os.environ.get('OREJAF','0.8'))*kO
        else: trans=trans+(eO*np.exp(-(2.5+3.5*np.clip((0.088-np.abs(P[...,0]))/0.022,0,1))/3.0))[...,None]*np.array([1.0,0.42,0.24],np.float32)*sunc*0.95*kO
    trans=np.stack([mblur(trans[...,i],skf,0.8/mmpx) for i in range(3)],-1)
    if os.environ.get('MULTIREB','1')=='1':
        # (21/12, comparado con juegos AAA: COD / GTAO multi rebote, Jimenez 2016) la luz que entra en la sombra rebota VARIAS veces piel contra
        # piel (gi() calcula un solo rebote): donde la piel se tapa a si misma (v baja: debajo de la nariz, cuencas, papada) vuelve mas luz y mas
        # roja, porque la piel refleja mas rojo que azul. v = luz ambiente / la que veria sin nada alrededor; v' = curva con el albedo por canal.
        eup_=(0.5*(SKYZ+SKYH)*0.8).astype(np.float32); Lgr_=(GRASS*(sunc*max(np.sin(np.deg2rad(sunEl)),0.0)+eup_)).astype(np.float32)
        Eop=np.where((N[...,1:2]>0),eup_*(0.5+0.5*N[...,1:2]),eup_*0.5+(Lgr_-eup_*0.5)*np.clip(-N[...,1:2],0,1)).astype(np.float32)
        vv=np.clip((Ea@np.array([0.3,0.59,0.11],np.float32))/np.maximum(Eop@np.array([0.3,0.59,0.11],np.float32),1e-4),0.02,1)[...,None]
        rho=np.clip(alb,0,0.95); a_=2.0404*rho-0.3324; b_=-4.7951*rho+0.6417; c_=2.7552*rho+0.6903; v2=np.maximum(vv,((a_*vv+b_)*vv+c_)*vv)
        Ea=np.where(isskin[...,None],Ea*np.clip(v2/vv,1,3),Ea).astype(np.float32)
    if float(os.environ.get('OJERA','0.2'))>0:         # (21/12, 8 luces) ojera gris: el hueco del ojo ya tiene la sombra pintada en la textura y encima la calculada
        do_=np.minimum(*[np.linalg.norm((P-c_-np.array([0,-0.010,0]))*np.array([1.0,1.35,0.6]),axis=-1) for c_ in EYE]); wo_=(float(os.environ.get('OJERA','0.2'))*np.exp(-(np.maximum(do_-0.008,0)/0.011)**2)*isskin)[...,None]; Ea=(Ea*(1+wo_*np.array([1.05,1.0,0.95],np.float32))).astype(np.float32)
    # AMBTIN: el cielo azul dejaba las sombras de la cara gris violeta; la luz que entra en la piel en sombra vuelve mas calida (balance de blancos de la camara)
    a2=np.sqrt(alb); X=(E+Ea*float(os.environ.get('AMBK','2.5'))*np.array([float(x) for x in os.environ.get('AMBTIN','1.05,1.0,1.0').split(',')],np.float32)+trans)*a2                                                         # mitad de la textura antes de dispersar, mitad despues (fila 643)
    prof=(((0.5,1.2),(0.5,4.0)),((0.6,0.7),(0.4,1.8)),((0.7,0.45),(0.3,1.0))); kD_=0.35
    if os.environ.get('SSSUE','1')=='1':                 # (22/12, Agustin: "me referia a la luz y sombras, y al sss", video de Unreal) medido en ese video, del sol a la sombra: el rojo tiene una cola larga y el azul
        # llega tan lejos como el verde (el borde vira al rojo rosado, no al naranja). Tres gaussianas por canal: (peso, mm)
        rd_=lambda k,d: tuple(tuple(float(v) for v in q.split(':')) for q in os.environ.get(k,d).split(',')); prof=(rd_('SSSR','0.45:1.2,0.35:3.6,0.20:8.0'),rd_('SSSG','0.55:0.8,0.35:2.4,0.10:5.0'),rd_('SSSB','0.57:0.7,0.34:2.3,0.09:5.0')); kD_=float(os.environ.get('SSSD','0.22'))
    if os.environ.get('SSSJ','0')=='1' and getattr(sc,'own',None) is not None:
        # (21/12, Agustin: "acomodar el sss para que sea preciso en el rostro de messi") EL PERFIL DEL JUEGO (pes_sss_real.hlsli): 6 capas de
        # d'Eon (kSkS / kSkW, la de 0.08 mm queda en el pixel) con el ALCANCE POR ZONA de la fila 643 sacado del mapa propio de Messi
        # (R = raiz(grosor / 30 mm), G = curvatura 0.5 +- 100 1/m): cartilago fino (oreja, aleta de la nariz) x1.35, pegado al hueso x0.78.
        # El ancho cambia por pixel: se difunde a 3 anchos (0.78 / 1 / 1.35) y se mezcla segun el de cada pixel.
        kS=[0.08,0.22,0.43243,0.75299,1.41067,2.72213]; kW=np.array([(0.233,0.455,0.649),(0.100,0.336,0.344),(0.118,0.198,0.0),(0.113,0.007,0.007),(0.358,0.004,0.0),(0.078,0.0,0.0)],np.float32)
        if os.environ.get('SSSUE','1')=='1':             # el mismo perfil con la cola del rojo mas larga y el azul tan lejos como el verde (medido en el video de Unreal: ver arriba)
            rw_=lambda k,d: [float(v) for v in os.environ.get(k,d).split(',')]
            kS=kS+[float(os.environ.get('SSSCOLA','6.0'))]; kW=np.array([rw_('SWR','.21,.11,.12,.14,.18,.11,.13'),rw_('SWG','.27,.19,.18,.17,.13,.06,.0'),rw_('SWB','.27,.19,.18,.17,.13,.06,.0')],np.float32).T
        ow=cv2.remap(sc.own,uv[...,0]*sc.own.shape[1]-0.5,uv[...,1]*sc.own.shape[0]-0.5,cv2.INTER_LINEAR)
        thB=ow[...,0]**2*0.030; cvB=(ow[...,1]*2-1)*100; sm_=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
        thinB=1-sm_(0.004,0.018,thB); boneB=np.clip((cvB-20)/60,0,1); wS=np.where(skf>0,(1+0.35*thinB)*(1-0.22*boneB),1.0).astype(np.float32)
        if os.environ.get('SSSJ_ZONA','1')=='0': wS=np.ones_like(wS)
        sc.dbg_wS=wS; lv=[0.78,1.0,1.35]; Xs=np.zeros_like(X)
        for i in range(3):
            acc=[X[...,i]*kW[0,i]+sum(kW[g,i]*mblur(X[...,i],skf,kS[g]*l/mmpx) for g in range(1,len(kS)) if kW[g,i]>0) for l in lv]
            t1=np.clip((wS-0.78)/0.22,0,1); t2=np.clip((wS-1.0)/0.35,0,1)
            Xs[...,i]=np.where(wS<1.0,acc[0]*(1-t1)+acc[1]*t1,acc[1]*(1-t2)+acc[2]*t2)
        dif=a2*Xs
    else:
        Xs=np.stack([sum(w*mblur(X[...,i],skf,sg/mmpx) for w,sg in prof[i]) for i in range(3)],-1); dif=a2*(kD_*X+(1-kD_)*Xs)
    if getattr(sc,'own',None) is not None and float(os.environ.get('ROJOPL','0.24'))>0:   # rincon de la aleta de la nariz y bajo el labio: el rojo que se difunde hacia el hueco oscuro quedaba encendido
        cvN=(cv2.remap(sc.own[...,1],uv[...,0]*sc.own.shape[1]-0.5,uv[...,1]*sc.own.shape[0]-0.5,cv2.INTER_LINEAR)*2-1)*100
        cR=np.clip((-cvN-6)/26,0,1)*isskin*np.clip((0.036-np.abs(P[...,0]))/0.006,0,1)*np.clip((0.036-np.abs(P[...,1]-1.660))/0.006,0,1); cR=mblur(cR.astype(np.float32),skf,1.0/mmpx)
        rj=np.maximum(dif[...,0]-dif[...,1]*1.75,0); dif=dif.copy(); dif[...,0]-=rj*cR*float(os.environ.get('ROJOPL','0.24'))*2
    if float(os.environ.get('ROJOMAX','1'))>0:            # (21/12, informe) al borde de la sombra el rojo que se difunde quedaba encendido (rojo / verde muy por
        # encima del de la propia piel): tope suave respecto del color de la piel, con la misma luz. No toca lo que cruza la oreja. Y en la sombra el
        # azul del cielo igualaba al verde (tono violaceo): azul / verde no pasa del de la piel x 1.05.
        lw=np.array([0.2126,0.7152,0.0722],np.float32); Y0=(dif@lw)[...,None]; q0=np.maximum(alb[...,0],1e-4)/np.maximum(alb[...,1],1e-4); q=np.maximum(dif[...,0],1e-6)/np.maximum(dif[...,1],1e-6)/q0
        # (22/12, medido contra la foto de julio con sol bajo, cachete / barba / oreja en sombra: verde / rojo 0.55 / 0.43 / 0.40; aca daba 0.31 / 0.26 / 0.29: sombra y
        # barba anaranjadas) en la sombra manda el cielo, mas frio que el sol: los topes de rojo y azul se aflojan solo ahi (wo_); al sol quedan los de antes
        wo_=(Ea@lw)*float(os.environ.get('AMBK','2.5')); wo_=wo_/np.maximum(wo_+E@lw,1e-6); wo_=np.clip((wo_-0.45)/0.45,0,1)*1.0; wsh_=mblur((wo_*wo_*(3-2*wo_)).astype(np.float32),(skf>0).astype(np.float32),2.5/mmpx); bajo_=float(np.clip((48-sunEl)/22,0,1)); wo_=wsh_*float(os.environ.get('SOMBRAFRIA','1'))*bajo_      # sin manchas en el borde de la sombra
        RS_=float(os.environ.get('ROJOSUAVE','1.1' if os.environ.get('SSSUE','1')=='1' else '0.42'))
        q=q*(1-float(os.environ.get('SOMROJO','0.10'))*wo_)
        rmx=float(os.environ.get('ROJOTOPE','1.18'))+(1.0-1.18)*wo_; q2=np.where(q>rmx,rmx+RS_*(1-np.exp(-(q-rmx)/RS_)),q); rmn=float(os.environ.get('ROJOPISO','1.02'))+(float(os.environ.get('SOMPISO','0.72'))-1.02)*wo_; q2=np.where(q2<rmn,rmn-0.25*(rmn-q2),q2)   # piso: el rebote del pasto dejaba verdosas las cuencas de los ojos
        wT=np.clip(1-1.6*(trans@lw)/np.maximum(X@lw/np.maximum(a2@lw,1e-4),1e-5),0,1)*skf
        aT_=0.0
        if os.environ.get('SSSUE','1')=='1':             # el borde rosado va solo donde manda una luz dura y no hay cielo que lo rellene (estudio, foco, noche); en la cancha de dia queda el tono medido en las fotos
            fa_=(Ea@lw)*float(os.environ.get('AMBK','2.5')); fa_=fa_/np.maximum(fa_+float(sunc@lw)*0.8,1e-6); bd_=np.clip(1-(E@lw)/max(float(sunc@lw)*0.45,1e-6),0,1); aT_=float(os.environ.get('AZULBORDE','0.11'))*bd_*np.clip(1-fa_/0.10,0,1)
        qb=np.maximum(dif[...,2],1e-6)/np.maximum(dif[...,1],1e-6); qbm=np.maximum(alb[...,2],1e-4)/np.maximum(alb[...,1],1e-4)*(float(os.environ.get('AZULTOPE','0.95'))+aT_+(float(os.environ.get('SOMAZUL','1.14'))-0.95)*wo_); sB=np.where(qb>qbm,qbm+0.22*(qb-qbm),qb)
        d2=np.stack([dif[...,1]*q2*q0,dif[...,1],dif[...,1]*sB],-1); d2=d2*(Y0/np.maximum((d2@lw)[...,None],1e-6))
        # (22/12, Agustin: "veo algunas sombras raras") dentro de una misma sombra la parte que ve el cielo salia violeta y la que ve la piel de al lado, amarilla:
        # quedaba una franja bajo el ojo. En las fotos la sombra tiene un solo tono: a mediodia verde / rojo 0.33-0.36 y azul / verde 0.65-0.76; con sol bajo, 0.40-0.55 y 0.7-1.0
        ku_=float(os.environ.get('SOMTONO','0.7'))*wsh_
        if ku_.max()>0:
            aGR=alb[...,1]/np.maximum(alb[...,0],1e-4); aBG=alb[...,2]/np.maximum(alb[...,1],1e-4); ok_=isskin&(alb@lw>0.10); m1,m2=(float(np.median(aGR[ok_])),float(np.median(aBG[ok_]))) if ok_.any() else (1.0,1.0)
            tG=(0.37+0.10*bajo_)*np.clip(aGR/m1,0.7,1.3)**0.6; tB=(0.72+0.08*bajo_)*np.clip(aBG/m2,0.7,1.3)**0.6
            gr_=d2[...,1]/np.maximum(d2[...,0],1e-6); bg_=d2[...,2]/np.maximum(d2[...,1],1e-6); gr_=gr_**(1-ku_)*tG**ku_; bg_=bg_**(1-ku_)*tB**ku_
            d3=np.stack([d2[...,1]/np.maximum(gr_,1e-3),d2[...,1],d2[...,1]*bg_],-1); d2=d3*(Y0/np.maximum((d3@lw)[...,None],1e-6))
        dif=np.where(isskin[...,None],dif+(d2-dif)*(wT*float(os.environ.get('ROJOMAX','1')))[...,None],dif).astype(np.float32)
    if float(os.environ.get('EARSAT','1'))!=1:           # (21/12, Agustin: "la oreja que solo cambie el tono, lo demas mantenlo"): solo saturacion
        ear=(np.abs(P[...,0])>0.058)&isskin&(P[...,1]>1.60)&(P[...,1]<1.77)   # de la oreja (foto 2026: 0.46, render 0.50), misma luz y brillo
        eM=(cv2.GaussianBlur(ear.astype(np.float32),(0,0),1.5/mmpx)*skf)[...,None]; Yd=(dif*np.array([0.2126,0.7152,0.0722],np.float32)).sum(-1,keepdims=True)
        dif=dif+((Yd+(dif-Yd)*float(os.environ.get('EARSAT','1')))-dif)*eM
    fr=0.028+(1-0.028)*(1-np.clip((Vw*Hh).sum(-1),0,1))**5; D=lambda a:a*a/(np.pi*(nh*nh*(a*a-1)+1)**2)
    if getattr(sc,'srm',None) is not None:               # mapa de brillo (R) y aspereza (G) de la cara, como los lee el sombreador de cara del juego (solo .xy)
        sm_=cv2.remap(sc.srm,uv[...,0]*sc.srm.shape[1]-0.5,uv[...,1]*sc.srm.shape[0]-0.5,cv2.INTER_LINEAR); kR=sm_[...,0]/0.50; kG=np.clip(sm_[...,1]/0.68,0.45,1.6)
    else: kR=1.0; kG=1.0
    kCav=1 if cav is None else 1-0.75*np.clip(cav*1.3,0,1)
    if float(os.environ.get('CUEROB','1'))>0 and pd is not None:   # (22/12) nacimiento del pelo: ahi la textura trae pelo pintado oscuro y brillaba como un parche gris blanco; el cuero entre los pelos es mate
        if not hasattr(sc,'_cuero'):
            yl=cv2.resize(sc.face[...,:3].astype(np.float32),(512,512),interpolation=cv2.INTER_AREA)@np.array([.299,.587,.114],np.float32); vv_=np.linspace(0,1,512,dtype=np.float32)[:,None]; q_=np.clip((104-cv2.GaussianBlur(yl,(0,0),2.0))/34,0,1); sc._cuero=np.where(vv_<0.285,q_*q_*(3-2*q_),0).astype(np.float32)
        cu_=1-0.93*float(os.environ.get('CUEROB','1'))*cv2.remap(sc._cuero,uv[...,0]*512-0.5,uv[...,1]*512-0.5,cv2.INTER_LINEAR); kCav=kCav*cu_
    if pd is not None: kR=pd['spec']*kCav; kG=np.clip(pd['rough'],0.35,2.2); sc.dbg_rug=np.where(isskin,0.42*kG,0)[::ss,::ss]; sc.dbg_pd=np.where(isskin,kR,0)[::ss,::ss]
    if iseye.any() and float(os.environ.get('BORDEHUM','1'))>0:   # (21/12, informe) borde del parpado y lagrimal mojados: piel a menos de ~1 mm del ojo, mas lisa y con brillo
        dE=cv2.distanceTransform((~iseye).astype(np.uint8),cv2.DIST_L2,5)*mmpx; bw=np.clip(1-dE/1.3,0,1)*(P[...,1]<1.7032); bL_=bw*isskin
        # rincon real del ojo medido en la malla (22/12): x 18.9 mm, y 1.7025; antes el brillo caia 4 mm hacia la nariz
        cjM_=np.exp(-((np.abs(P[...,0])-0.0189)*1000/1.45)**2-((P[...,1]-1.7025)*1000/1.25)**2)*(P[...,2]>0.10); bw=np.maximum(bw,cjM_)
        bw=(bw*isskin*float(os.environ.get('BORDEHUM','1'))*np.clip((0.9-mmpx)/0.5,0,1)).astype(np.float32); kG=kG*(1-0.60*bw); kR=kR*(1+1.6*bw)
        if float(os.environ.get('LAGROSA','1'))>0:       # (22/12, video de estudio) borde del parpado de abajo rosado y lagrimal de carne mojada: antes el rincon era un hueco violeta y el borde, piel comun
            kl_=float(os.environ.get('LAGROSA','1'))*np.clip((0.9-mmpx)/0.5,0,1); wl_=(np.clip(1-dE/1.1,0,1)**0.7*(bL_>0)*0.75*kl_)[...,None]; wc_=(np.clip(cjM_*isskin*1.15,0,1)*0.85*kl_)[...,None]
            Yl=(dif@np.array([0.2126,0.7152,0.0722],np.float32))[...,None]; ro_=np.array([1.62,0.84,0.76],np.float32); dif=dif*(1-wl_)+Yl*ro_*wl_
            frL_=np.clip((Ngeo_*L).sum(-1)+0.35,0,1)[...,None]; ref_=Ea*1.35+sunc*sh[...,None]*0.32+0.012*sunc*frL_; dif=(dif*(1-wc_)+np.maximum(Yl*ro_*1.05,ref_*np.array([0.42,0.185,0.16],np.float32))*wc_).astype(np.float32)
    drop=None
    if getattr(sc,'swF',None) is not None:               # transpiracion: pelicula (aspereza x 0.45, mas brillo, color 6 % mas oscuro: las cuentas del mod) y gotas casi espejo
        rm=lambda T_:cv2.remap(T_,uv[...,0]*T_.shape[1]-0.5,uv[...,1]*T_.shape[0]-0.5,cv2.INTER_LINEAR)
        if not hasattr(sc,'_sinpelo'):               # (21/12, lluvia) en el nacimiento del pelo y las sienes el agua reflejaba el cielo como un parche celeste: ahi el pelo de arriba tapa el cielo. Mascara = donde la textura ya es piel clara
            yl=cv2.resize(sc.face[...,:3].astype(np.float32),(512,512),interpolation=cv2.INTER_AREA)@np.array([.299,.587,.114],np.float32); vv_=np.linspace(0,1,512,dtype=np.float32)[:,None]; ml_=np.clip((cv2.GaussianBlur(yl,(0,0),2.5)-78)/38,0,1); ml_=ml_*ml_*(3-2*ml_); sc._sinpelo=np.where(vv_<0.30,ml_,1).astype(np.float32)
        film=rm(sc.swF)*rm(sc._sinpelo)*skf; hD=cv2.GaussianBlur(rm(sc.swH)*rm(sc._sinpelo)*skf,(0,0),0.8); kG=kG*(1-0.55*film); kR=np.maximum(kR*(1+0.9*film),1.1*film)
        gy_,gx_=np.gradient(hD); Nd=nz(N-(gx_[...,None]*R[0]-gy_[...,None]*R[1])/mmpx); drop=np.clip(hD/0.08,0,1)
        if getattr(sc,'swT',None) is not None:           # camino de una gota que cayo: queda MOJADO (Agustin: "como si estuviera mojado en ciertas partes"):
            trl=np.clip(rm(sc.swT),0,1)*skf*(1-drop)      # mucho mas liso y brilloso que la pelicula de al lado, y la piel apenas mas oscura
            kG=kG*(1-0.72*trl); kR=np.maximum(kR*(1+0.8*trl),1.5*trl); alb_tr=-trl
        else: alb_tr=None
        nld=np.clip((Nd*L).sum(-1),0,1); nhd=np.clip((Nd*Hh).sum(-1),0,1); Rd=2*(Nd*Vw).sum(-1,keepdims=True)*Nd-Vw; frd=(0.02+0.98*(1-np.clip((Nd*Vw).sum(-1),0,1))**5)[...,None]
        Dd=0.05**2/(np.pi*(nhd*nhd*(0.05**2-1)+1)**2); spD=(Dd*fr*nld*sh)[...,None]*sunc*0.5+frd*env_rad(Rd,GRASS*sunc*np.sin(el))*1.3; rim=drop*(1-np.clip(hD/0.12,0,1))
    nlS=nl; Nsp=N
    if pd is not None and 'Ns' in pd:                    # (21/12 noche) el brillo lee tambien los microporos (segunda capa de piel_detalle), el color y la sombra no
        Nsp=np.where(isskin[...,None],pd['Ns'],N).astype(np.float32); kb_=float(os.environ.get('POROBRI','0.60')); Nsp=np.where(isskin[...,None],nz(Ngeo_+(Nsp-Ngeo_)*kb_),Nsp).astype(np.float32) if kb_!=1 else Nsp   # (22/12, video de estudio) de cerca el relieve del poro hacia brillar la frente como papel de aluminio
        nh=np.clip((Nsp*Hh).sum(-1),0,1); nlS=(Nsp*L).sum(-1); nv=np.clip((Nsp*Vw).sum(-1),0,1)
    spS=((0.7*D(0.42*kG)+0.3*D(0.24*kG))*fr*np.clip(nlS,0,1)*sh*kR)[...,None]*sunc*0.34*float(os.environ.get('BRILLOSOL','1.35'))   # BRILLOSOL: medido contra la foto de la medalla (frente y pomulo al sol: croma 15-19, la vista previa 20-24)
    if float(os.environ.get('VISG','1'))>0:              # (22/12, video de Unreal) luz rasante: faltaba el termino de visibilidad (Smith) y el borde de la mejilla / mandibula a contraluz no se encendia. De frente queda igual que antes (0.34)
        nlv_=np.clip(nlS,0,1); nvv_=np.clip(nv,0.02,1); av_=np.clip(0.42*kG,0.1,0.8); vis_=0.5/np.maximum(nlv_*(nvv_*(1-av_)+av_)+nvv_*(nlv_*(1-av_)+av_),1e-3); vis_=np.clip(vis_/0.36,0.9,float(os.environ.get('VISTOPE','3.5')))
        spS=spS*(1+(vis_-1)*float(os.environ.get('VISG','1')))[...,None].astype(np.float32)
    if float(os.environ.get('GRASA','1.0'))>0 and pd is not None:   # (22/12, foto del 7 de julio) la grasa de la piel no brilla pareja: frente, nariz y pomulos tienen manchas mucho mas lisas, y ahi el sol se corta en puntitos segun el relieve fino
        if not hasattr(sc,'_seb'):
            r_=np.random.default_rng(77); ng=512; y_,x_=np.mgrid[0:ng,0:ng].astype(np.float32)/ng; e_=lambda u,v,a_,b_: np.exp(-(((x_-u)/a_)**2+((y_-v)/b_)**2)); nz_=lambda s_: (lambda q_: q_/q_.std())(cv2.GaussianBlur(r_.standard_normal((ng,ng)).astype(np.float32),(0,0),s_))
            z_=np.clip(1.0*e_(.40,.215,.065,.045)+1.1*e_(.605,.215,.065,.05)+0.5*e_(.5,.24,.10,.05)+0.9*e_(.5,.46,.035,.08)+0.6*e_(.35,.425,.06,.04)+0.6*e_(.65,.425,.06,.04)+0.35*e_(.5,.70,.07,.03),0,1.1)
            sc._seb=(z_*np.clip(0.55+0.38*nz_(7)+0.30*nz_(2.6),0,1.3)).astype(np.float32)
        sb=np.clip(cv2.remap(sc._seb,uv[...,0]*512-0.5,uv[...,1]*512-0.5,cv2.INTER_LINEAR)*float(os.environ.get('GRASA','1.0')),0,1)*skf*(cu_ if float(os.environ.get('CUEROB','1'))>0 else 1)
        Nm=nz(Ngeo_+(Nsp-Ngeo_)*float(os.environ.get('GRASA_REL','3.4'))); nhm=np.clip((Nm*Hh).sum(-1),0,1); ag=float(os.environ.get('GRASA_A','0.33')); Dg=ag*ag/(np.pi*(nhm*nhm*(ag*ag-1)+1)**2)
        spS=spS*(1-0.45*sb)[...,None]+(sb*Dg*fr*np.clip((Nm*L).sum(-1),0,1)*sh*float(os.environ.get('GRASA_F','4.2')))[...,None]*sunc*0.34*float(os.environ.get('BRILLOSOL','1.35'))
    Rf=2*(Nsp*Vw).sum(-1,keepdims=True)*Nsp-Vw; frv=(0.028+0.972*(1-nv)**5)[...,None]; amb_l=Ea.mean(-1,keepdims=True)/0.33
    spE=frv*env_rad(Rf,GRASS*sunc*np.sin(el))*np.clip(amb_l,0,1)*0.55*(kR if np.isscalar(kR) else kR[...,None])          # reflejo del cielo en la piel de canto, tapado por la oclusion
    if pd is not None or os.environ.get('SPECOCC','0')=='1':
        # (21/12, Agustin eligio "Oclusion del brillo") OCLUSION DEL BRILLO como UE5 / Frostbite (Lagarde 2014): el reflejo del cielo se apaga
        # dentro de cuencas, pliegues y orificios segun la oclusion del ambiente (ao = luz de cielo que llega / la de cielo abierto, de los rayos
        # de la luz global) y la aspereza: SO = sat((N.V + ao)^(2^(-16 a - 1)) - 1 + ao); y el horizonte del normal map: si el reflejo apunta
        # por debajo de la superficie real (geometria), no ve cielo (Jimenez 2016).
        open_=(0.34*np.array([0.55,0.68,0.95],np.float32).mean()*(0.6+0.4*np.clip(N[...,1],-1,1))).astype(np.float32)
        aoG=np.clip(Ea.mean(-1)/np.maximum(open_,1e-4),0,1)*(pd['ao'] if pd is not None else 1.0)
        aR=np.clip(0.42*(kG if not np.isscalar(kG) else np.full(nv.shape,kG,np.float32)),0.05,1)
        SO=np.clip((nv+aoG)**(2.0**(-16*aR-1))-1+aoG,0,1)
        Ng0=itp(sc.N); Ng0=Ng0/np.maximum(np.linalg.norm(Ng0,axis=-1,keepdims=True),1e-9); hor=np.clip(1+1.3*(Rf*Ng0).sum(-1),0,1)**2
        sc.dbg_SO=SO*hor
        # Fresnel con aspereza (Lagarde / Karis): una piel aspera nunca llega a espejo de refilon (antes F -> 1 en el borde de la oreja y en los
        # pliegues: lineas de luz, Agustin 21/12 03:03)
        frv=(0.028+(np.maximum(1-aR,0.028)-0.028)*(1-nv)**5)[...,None]
        spE=frv*env_rad(Rf,GRASS*sunc*np.sin(el))*(SO*hor)[...,None]*0.55*(kR if np.isscalar(kR) else kR[...,None])
        spS=spS*(pd['ao'] if pd is not None else 1.0)[...,None]**2      # el sol tampoco brilla dentro del poro
        if pd is not None:
            # (21/12, Agustin: lineas de luz en los pliegues de la oreja) HORIZONTE DEL SOL para el normal map: si la normal del mapa mira al sol pero
            # la superficie real (malla) no, el sol esta tapado por la propia oreja / el pliegue: ni brillo ni luz directa ahi
            hzS=np.clip(((Ngeo_*L).sum(-1)+0.10)/0.30,0,1); hzS=hzS*hzS*(3-2*hzS)
            spS=spS*hzS[...,None]
    if iseye.any() and float(os.environ.get('LAGROSA','1'))>0 and mmpx<0.9:   # tejido mojado y arrugadito: el brillo se corta en puntitos de ~0.5 mm (fijos a la piel)
        q_=P*1000; nw_=np.stack([np.sin(q_[...,0]*7.1+2*np.sin(q_[...,1]*3.3)),np.sin(q_[...,1]*6.3+2*np.sin(q_[...,0]*4.1)),np.sin(q_[...,2]*5.7+q_[...,0]*3.0)],-1)*0.42
        mw_=np.clip(np.maximum(cjM_*1.1,0.8*np.clip(1-dE/0.7,0,1)*(bL_>0)),0,1)*isskin; hw_=np.clip((nz(Ngeo_+nw_)*Hh).sum(-1),0,1); aw_=0.13
        spS=spS+(mw_*aw_*aw_/(np.pi*(hw_*hw_*(aw_*aw_-1)+1)**2)*fr*np.maximum(sh,0.12)*np.clip((Ngeo_*L).sum(-1)+0.35,0,1)*float(os.environ.get('LAGPUNTOS','1.0'))*np.clip((0.9-mmpx)/0.5,0,1))[...,None]*sunc*0.6
    if h5 and os.environ.get('BRILLOPELO','1')=='1': spS=np.where(isskin[...,None],spS*Tsk,spS).astype(np.float32)   # (22/12, mancha blanca en el nacimiento del pelo a mediodia) la sombra de las hebras tapaba el color de la piel pero no el brillo del sol
    if os.environ.get('DBGSKIN')=='nospe': spE=spE*0
    if os.environ.get('DBGSKIN')=='nosps': spS=spS*0
    spE=spE*np.array([float(x) for x in os.environ.get('CIELOTIN','1.12,1.0,0.76').split(',')],np.float32)   # balance de blancos: el reflejo del cielo dejaba malva la cara a contraluz
    colS=dif+spS+spE
    if drop is not None: colS=dif*(1-0.06*film-0.08*drop-0.30*rim+(0.11*alb_tr if alb_tr is not None else 0))[...,None]+(spS+spE)*(1-drop)[...,None]+spD*drop[...,None]
    # ---- pelo de hebras: R blanco en banda, TRT del color del pelo, TT a contraluz, sombra entre mechones, luz global del pelo
    Tn=sc.Pv[t]; _dv=float(os.environ.get('DESVIO','0.22'))
    if _dv>0 and getattr(sc,'hmod',0)==5 and getattr(sc,'KND',None) is not None:   # costados: cada pelo apunta un poco distinto (solo para la luz); sin esto queda una franja clara recortada (igual que fisica35_video)
        if getattr(sc,'_dvT',None) is None or len(sc._dvT)<len(F)//24+1: sc._dvT=np.random.default_rng(21).normal(0,1,(len(F)//24+1,3)).astype(np.float32)
        wd_=ishair&~sc.PEL[t]&(sc.M[t]==1)&(sc.KND[t]!=0)&(P[...,1]>1.66); w_=np.clip((np.abs(P[...,0])-0.045)/0.015,0,1)*np.clip((1.80-P[...,1])/0.02,0,1)*wd_
        Tn=nz(Tn+sc._dvT[t//24]*(_dv*1.2*w_)[...,None]).astype(np.float32)
    tl=(Tn*L).sum(-1); tv=(Tn*Vw).sum(-1); sTL=np.sqrt(np.clip(1-tl*tl,0,1)); sTV=np.sqrt(np.clip(1-tv*tv,0,1)); cR=np.clip(sTL*sTV-tl*tv,0,1); shh=sh[...,None]
    difH=(np.clip(0.2+0.8*sTL,0,1)*np.clip(nl*0.55+0.45,0,1))[...,None]*shh; hc=np.clip(alb*2.2,0,1)
    TT=(np.clip(-(L*Vw).sum(-1),0,1)**3)[...,None]*np.exp(-thick[...,None]*300)*np.sqrt(hc)*1.6
    colH=hc*(difH*sunc*0.9+Ea*1.6)+(0.045*cR[...,None]**70+0.30*hc*cR[...,None]**12)*shh*sunc+TT*sunc
    if getattr(sc,'hmod',0):                             # luz del pelo con la cuenta del mod (pes_hair_bsdf.hlsli PesHairLight); hmod 2 = con la translucidez real (w645)
        if sc.hmod==5:                                   # (21/12) dispersion doble + mapa de opacidad + melanina (hair_light3)
            shSk=pcss(zls,lx,ly,lz,np.abs(nl)*0+0.6,sfp,rot); hm_=ishair
            if os.environ.get('NOSKSH')=='1': shSk=np.ones_like(shSk)   # prueba: sin la sombra de la cabeza sobre el pelo
            sunH=np.zeros(m.shape+(3,),np.float32); # (21/12) cejas: pelo grueso, corto y gastado: brillo mas ancho y mas bajo (sin chispas doradas en hilera)
            cjr=(iscjA[hm_] if iscjA is not None else np.zeros(int(hm_.sum()),bool)); kcj=float(os.environ.get('CEJA_SPEC','0.45'))
            sunH[hm_]=hair_light3(Tn[hm_],N[hm_],Vw[hm_],L,saH,jitA[hm_],shSk[hm_],nS[hm_],rough=np.where(cjr,0.46,float(os.environ.get('HROUGH','0.30'))).astype(np.float32),kspec=np.where(cjr,kcj,1.0).astype(np.float32))
            sc.dbg_parts=dict(T=Tn,N=N,nS=nS,shSk=shSk,sun=sunH,hm=hm_)
            afH=np.stack([np.interp(saH[:,i],dual_tab()['SA'],dual_tab()['af']) for i in range(3)],-1).astype(np.float32)
            nao=int(os.environ.get('HAO','6'))
            if nao<=1:
                Ld=nz(np.array([0.15,1.0,0.25])); domU=hair_dom(sc,Ld,C); nU=np.zeros(m.shape,np.float32); nU[hm_]=domU(P[hm_])
                ambC=np.ones(m.shape+(3,),np.float32); ambC[hm_]=np.exp(-0.5*nU[hm_][:,None]*(1-afH))   # el cielo tambien cruza pelos (de arriba)
            else:
                # (21/12, Agustin: "le falta algo de sombra y paso de la luz al pelo") OCLUSION DEL CIELO ENTRE PELOS desde VARIAS direcciones
                # (arriba + un anillo a 35 grados), no solo de arriba con la mitad: el cielo que llega adentro del peinado, entre mechones y en las
                # raices es mucho menos que en la capa de afuera (como el "deep opacity" de ambiente de FC / Frostbite). Lo que cruza pelos sale
                # tenido (1 - a_f: color de la luz que atraviesa un pelo). Los mapas del cielo no dependen del sol: se arman una vez por escena.
                key=('hao',nao,tuple(np.round(C,4)))
                if getattr(sc,'_hao',(None,))[0]!=key:
                    dirs=[(np.array([0.0,1.0,0.0]),0.30)]+[(nz(np.array([np.sin(a_)*np.cos(0.61),np.sin(0.61),np.cos(a_)*np.cos(0.61)])),0.70/(nao-1)) for a_ in np.arange(nao-1)*2*np.pi/(nao-1)]
                    sc._hao=(key,[(hair_dom(sc,d_,C),w_,d_) for d_,w_ in dirs])
                ambC=np.ones(m.shape+(3,),np.float32); acc_=np.zeros((int(hm_.sum()),3),np.float32); Ph=P[hm_]; Nh=N[hm_]
                kao=float(os.environ.get('HAOK','1.0'))
                for dom_,w_,d_ in sc._hao[1]:
                    acc_+=w_*np.exp(-kao*dom_(Ph)[:,None]*(1-afH))
                ambC[hm_]=acc_
                sc.dbg_ambC=ambC
            hms=np.zeros(m.shape+(3,),np.float32); hms[hm_]=hair_ms_color(saH)
            # ambiente = dispersion multiple (color de la melanina) + REFLEJO BLANCO del cielo en la cuticula (lobulo R, ~8 % entre los dos
            # lados: a_f + a_b de un pelo opaco en la tabla). En pelo oscuro el reflejo pesa mas que el color: por eso se ve castano y no rojo.
            kRA=float(os.environ.get('KRA','0.14')); rA=(dual_tab()['af'][-1]+dual_tab()['ab'][-1])/0.082*kRA
            colH=sunH*sunc+(hms+rA)*Ea*1.6*ambC
            _dp=os.environ.get('DBGPART','')
            if _dp=='sun': colH=sunH*sunc
            elif _dp=='amb': colH=(hms+rA)*Ea*1.6*ambC
            if sc.PEL.any() and os.environ.get('PELF','1')=='1':
                ispel=ispelA; sP=np.zeros(m.shape+(3,),np.float32); sP[ispel]=hair_light2(Tn[ispel],N[ispel],Vw[ispel],L,hc[ispel],jitA[ispel],shSk[ispel],thick[ispel]*0,rough=0.45,single_only=True)[0]; sc._pel=(ispel,sP*sunc+hc*Ea*0.25,pel_vis(Vw,L,shSk,mmpx*ss*W0/1920))
        elif sc.hmod==4:                                   # (20/12) luz del pelo fisica (hair_light2): sombra del sol solo por la PIEL + pelos cruzados
            Fs_=F[sc.K!=1]; zls,_,_=rast(SL[Fs_,0],SL[Fs_,1],SL[Fs_,2],sc.UV[Fs_,0],sc.UV[Fs_,1],sc.K[sc.K!=1],sc.ah,sc.af,SW,SW,0.35)
            shSk=pcss(zls,lx,ly,lz,np.abs(nl)*0+0.6,sfp,rot)
            sunH,ambC=hair_light2(Tn,N,Vw,L,hc,sc.jit[t],shSk,thick)
            colH=sunH*sunc+hc*Ea*1.6*ambC
            if getattr(sc,'PEL',None) is not None and sc.PEL.any() and os.environ.get('PELF','1')=='1':
                # (21/12) PELUSA = fibra suelta casi transparente (vello sin pigmento, 0.025 mm): no tiene la dispersion multiple de un peinado
                # (el color de la textura) ni tapa la piel; refleja ~4 % (R) y lo que la cruza sale hacia adelante (TT). Se pinta sobre lo que
                # tiene debajo con opacidad 0.35: de frente casi no se ve y a contraluz cada pelito enciende.
                ispel=ishair&sc.PEL[t]
                sP,_=hair_light2(Tn,N,Vw,L,hc,sc.jit[t],shSk,thick*0,rough=0.45,single_only=True)
                sc._pel=(ispel,sP*sunc+hc*Ea*0.25,pel_vis(Vw,L,shSk,mmpx*ss*W0/1920))
        else:
            dH,sH=hair_light(Tn,N,Vw,L,np.sqrt(np.clip(alb@np.array([0.3,0.59,0.11],np.float32),0,1)),sc.jit[t],sh,thick,(2 if sc.hmod==3 else sc.hmod==2))
            colH=hc*(dH*sunc+Ea*1.6)+sH*sunc
    col=np.where(ishair[...,None],colH,colS)
    if os.environ.get('PELOAA','1')=='1' and mmpx>0.06:   # (21/12 noche, antialiasing) barba, cejas y pestanas mas finas que un pixel salian como puntos sueltos que brillan. Lejos: se topa el brillo de cada pelito contra sus vecinos y se promedia pelo + piel en luz lineal (lo que haria un pixel real)
        hp=ishair&~ispelA if sc.hmod==5 else ishair; wA=float(np.clip((mmpx-0.06)/0.12,0,1)); G_=lambda a,s_:cv2.GaussianBlur(a.astype(np.float32),(0,0),s_)
        if hp.any():
            hf=hp.astype(np.float32); Y_=col@np.array([.2126,.7152,.0722],np.float32); mY=G_(Y_*hf,2.5)/np.maximum(G_(hf,2.5),1e-3)
            cc=np.where(hp[...,None],col*(1-wA+wA*np.minimum(1,1.25*mY/np.maximum(Y_,1e-6)))[...,None],col); bl=cv2.GaussianBlur(cc.astype(np.float32),(0,0),0.80)
            k_=(np.clip(G_(hf,1.2)*6,0,1)*wA*(~iseye))[...,None]; col=cc*(1-k_)+bl*k_
    full_=(P,Vw,Ea,shh,iseye,col,H)                       # (21/12 noche) cada ojo se calcula solo en su rectangulo, no en toda la imagen
    for c in EYE:
        P,Vw,Ea,shh,iseye,colF_,H=full_; yo,xo=np.nonzero(iseye); io=np.linalg.norm(P[yo,xo]-c,axis=-1)<ER*1.05
        if not io.any(): continue
        yo,xo=yo[io],xo[io]; so_=(slice(max(int(yo.min())-4,0),int(yo.max())+5),slice(max(int(xo.min())-4,0),int(xo.max())+5)); P,Vw,Ea,shh,iseye,col=[a_[so_] for a_ in full_[:6]]; H=P.shape[0]
        # (21/12, 8 luces en su PC: "iris casi negro") el iris tapaba el 62 % del ojo abierto (en sus fotos ~45 %): radio 5.98 -> 5.4 mm. De dia la pupila se cierra (PUPILA = radio / iris)
        IR_=float(os.environ.get('IRISR','0.443'))
        d=nz(P-c); me=iseye&(np.linalg.norm(P-c,axis=-1)<ER*1.05)
        g=nz(np.array([0.0,-0.03,1.0])); ct=(d*g).sum(-1); ex=d[...,0]-g[0]*ct; ey=d[...,1]-g[1]*ct; rr=np.sqrt(ex*ex+ey*ey)/IR_
        exI,eyI=ex,ey
        if os.environ.get('IRISREF','1')=='1':
            # (21/12, Agustin: "los ojos no me convencen, el color"; comparado con Unreal / Unity HDRP: ojo de DOS capas) el iris es un disco plano
            # ~2.4 mm detras de la cornea (camara anterior, IOR 1.376): se mira a traves de la cornea, que lo refracta. Se corre al girar el ojo
            # respecto del reflejo y del borde (profundidad), en vez de estar pintado sobre la bola. Plano del iris a IRISD radios del centro.
            eta=1/1.376; ci=np.clip((d*Vw).sum(-1),0,1); kk=1-eta*eta*(1-ci*ci); tr=-eta*Vw+(eta*ci-np.sqrt(np.maximum(kk,0)))[...,None]*d
            tz=(tr*g).sum(-1); tx=tr[...,0]-g[0]*tz; ty=tr[...,1]-g[1]*tz; zi=float(os.environ.get('IRISD','0.80'))
            sI=np.clip((ct-zi)/np.maximum(-tz,0.25),0,0.6); exI=ex+sI*tx; eyI=ey+sI*ty
        rI=np.sqrt(exI*exI+eyI*eyI)/IR_+1e-6; pT=0.36; pN=float(os.environ.get('PUPILA','0.27')); mr_=np.where(rI<pN,rI*pT/pN,np.where(rI<1,pT+(rI-pN)*(1-pT)/(1-pN),rI))/rI
        ir=bil(sc.iris,(0.5+exI*mr_/IR_*0.235).astype(np.float32),(0.5-eyI*mr_/IR_*0.235).astype(np.float32)).astype(np.float32)/255
        # iris castano oscuro real: refleja 3-8 % (medido en la textura: 0.8 / 0.16 / 0.01 %, casi negro y sin verde ni azul)
        estr=np.clip((rI-pN*0.92)/(pN*0.16),0,1)[...,None]; ir=ir**2.2*float(os.environ.get("IRISK","1.15"))+estr*np.array([float(x) for x in os.environ.get("IRISPISO","0.034,0.0200,0.0125").split(",")],np.float32)      # (22/12, fotos de julio) al sol quedaba anaranjado: en las fotos es marron muy oscuro, verde / rojo 0.3 y azul / verde 0.6
        if os.environ.get('LIMBO','1')=='1':          # anillo oscuro del limbo (borde iris / blanco, 0.5-1 mm): la textura del juego aclaraba hacia el blanco
            rrI=np.sqrt(exI*exI+eyI*eyI)/IR_; lb=np.exp(-((rr-0.97)/0.06)**2)*0.6+np.clip((rrI-0.86)/0.10,0,1)*0.35
            ir=ir*(1-np.clip(lb,0,0.75))[...,None]
        scl=np.array([float(x) for x in os.environ.get('ESCLERA','0.36,0.33,0.315').split(',')],np.float32)*(1-0.25*np.clip((rr-1.2)/1.5,0,1))[...,None]
        if os.environ.get('ESCLERA3D','1')=='1':       # (21/12 noche) la esclerotica no es un blanco parejo: rosada hacia los lagrimales y con venitas tenues, fijas al globo
            lat=np.clip((np.abs(ex)/IR_-1.25)/1.1,0,1)[...,None]; ven=0.5+0.5*np.sin(ex*38+7*np.sin(ey*21+3*np.sin(ex*13))+4*np.sin(ey*9)); ven=(ven**14*np.clip((rr-1.15)/0.8,0,1))[...,None]
            scl=scl*(1-lat*np.array([0.14,0.40,0.42],np.float32))*(1-ven*np.array([0.08,0.46,0.46],np.float32))
        k=np.clip((1.02-rr)/0.06,0,1)[...,None]*(ct>0)[...,None]; base=scl*(1-k)+ir*k*(1-0.35*np.clip((rr-0.9)/0.1,0,1))[...,None]
        ne=np.clip((d*L).sum(-1),0,1); he=np.clip((d*nz(Vw+L)).sum(-1),0,1); re=2*(d*Vw).sum(-1,keepdims=True)*d-Vw
        if getattr(sc,'ojos',1):      # (15/12, Agustin: "mejorar el sombreado de los ojos y su oclusion") el ojo no es una bola blanca suelta: esta hundido entre los parpados
            mu=me.astype(np.uint8); dl=cv2.distanceTransform(mu,cv2.DIST_L2,5)*mmpx                       # mm hasta el parpado mas cercano
            rows=np.arange(H,dtype=np.float32)[:,None]; anyc=me.any(0); ytop=np.where(anyc,me.argmax(0),0)[None,:]; ybot=np.where(anyc,H-1-me[::-1].argmax(0),0)[None,:]
            dv=(rows-ytop)*mmpx; dlow=(ybot-rows)*mmpx                                                      # mm bajo el borde del parpado de arriba / sobre el de abajo
            occA=np.clip(1-0.60*np.exp(-dv/2.2)-0.34*np.exp(-dl/1.6),0.30,1)[...,None]                      # oclusion de ambiente: el parpado de arriba tapa el cielo
            occS=(1-float(os.environ.get('PARPADO','0.68'))*np.exp(-(dv/1.9)**2))[...,None]                                                         # sombra de contacto del parpado y las pestanas sobre el ojo
            scl2=scl*0.74*(1-np.clip((rr-1.6)/1.6,0,1)[...,None]*np.array([0.04,0.16,0.18],np.float32))*(1-float(os.environ.get('ESCROSA','1'))*np.exp(-dl/1.3)[...,None]*np.array([0.05,0.24,0.23],np.float32))          # esclerotica mas rosada hacia los lagrimales
            lt=L-g*(g@L); side=np.clip(-(ex*lt[0]+ey*lt[1])/(IR_*np.linalg.norm(lt)+1e-6),-1,1)            # caustica: la luz cruza la cornea y enciende el iris del lado contrario
            base=scl2*(1-k)+ir*k*(1+0.40*side)[...,None]*(1-0.35*np.clip((rr-0.9)/0.1,0,1))[...,None]
            # (21/12, informe de la piel) el blanco del lado en sombra quedaba casi negro: la esclerotica es translucida (la luz que entra del lado
            # iluminado se difunde ~3-5 mm y sale del otro) y recibe el rebote de los parpados y del lagrimal, rosado. SCLSSS = cuanto.
            kE=float(os.environ.get('SCLSSS','0.55')); luzE=np.where(me,(0.35+0.65*ne)*shh[...,0]*occS[...,0],0).astype(np.float32); mE_=me.astype(np.float32); sE=max(3.0/mmpx,0.6)
            luzE=cv2.GaussianBlur(luzE,(0,0),sE)/np.maximum(cv2.GaussianBlur(mE_,(0,0),sE),1e-3)
            bounE=(kE*(1-k)*scl2*np.array([1.0,0.80,0.72],np.float32)*(0.34*luzE[...,None]*sunc+0.55*Ea.mean(-1,keepdims=True)*(1-occA)*1.6)).astype(np.float32)
            # LAGRIMAL (caruncula): carne rosada y mojada en el rincon del lado de la nariz; LINEA HUMEDA: menisco sobre el borde del parpado de abajo
            nas=-np.sign(c[0]); cols=np.arange(me.shape[1],dtype=np.float32)[None,:]; Xr=P[...,0]*nas; xin=float(np.percentile(Xr[me],99.7)) if me.any() else 0.0; dn=np.maximum((xin-Xr)*1000,0)   # mm desde el rincon de la nariz
            if os.environ.get('DBGOJO'): print('ojo',c,'nas',nas,'xin',xin,'ancho mm',float(np.ptp(Xr[me])*1000) if me.any() else 0,'alto mm',float(np.ptp(P[...,1][me])*1000) if me.any() else 0)
            car=(np.clip(1-dn/float(os.environ.get('CARUNC','2.6')),0,1)**0.8*me)[...,None].astype(np.float32); car=car*car*(3-2*car)
            scl2=scl2*(1-car)+np.array([0.42,0.155,0.125],np.float32)*car; base=scl2*(1-k)+ir*k*(1+0.40*side)[...,None]*(1-0.35*np.clip((rr-0.9)/0.1,0,1))[...,None]
            def PUNTO_(he_):       # (22/12, videos de ejemplo) el puntito de luz del ojo: es mas chico que un pixel y al dibujarlo se perdia. Se ensancha hasta ~1 pixel (OJOPIX) sin perder luz, y con foco grande (OJOFOCO, radianes) es un disco
                p0=float(os.environ.get('OJO_PUNTO','5000'))
                if float(os.environ.get('OJOPIX','1.0'))<=0: return he_**p0*14
                th=np.arccos(np.clip(he_,0,1)); w0=np.sqrt(2/p0); wf=float(os.environ.get('OJOFOCO','0.0'))/2; w=np.sqrt(w0*w0+wf*wf+(float(os.environ.get('OJOPIX','1.0'))*mmpx/1000/ER)**2)
                return (float(os.environ.get('OJOPUNTOF','60'))*np.clip((w0/w)**1.0,0.15,1)*np.exp(-(th/w)**4)).astype(np.float32)
            Fc=(0.025+0.975*(1-np.clip((d*Vw).sum(-1),0,1))**5)[...,None]; tear=float(os.environ.get('LAGRIMA','0.75'))*np.exp(-(np.maximum(dlow-0.05,0)/0.17)**2)[...,None]   # reflejo de la capa de lagrima y menisco del parpado de abajo
            if os.environ.get('OJORUG','1')=='1' and pd is not None:
                # (21/12, Agustin: "la rugosidad tambien para el ojo") la CORNEA (sobre el iris) es un espejo liso (lagrima sobre la cornea), pero
                # la ESCLEROTICA es conjuntiva humeda sobre un tejido con relieve (vasos, pliegues finos): brillo mas ancho (GGX a = 0.08-0.14,
                # mas aspero hacia los lagrimales) y un relieve de 0.1-0.3 mm que rompe el reflejo. Relieve FIJO sobre el ojo (coordenadas del
                # globo, no de la pantalla): no vibra al moverse.
                if not hasattr(sc,'_eyebump'):
                    rg=np.random.default_rng(21); nb=cv2.GaussianBlur(rg.standard_normal((512,512)).astype(np.float32),(0,0),3.0); nb2=cv2.GaussianBlur(rg.standard_normal((512,512)).astype(np.float32),(0,0),9.0)
                    sc._eyebump=(nb/nb.std()*0.6+nb2/nb2.std()*0.4).astype(np.float32)
                bu=(0.5+ex/IR_*0.235).astype(np.float32); bv=(0.5-ey/IR_*0.235).astype(np.float32); hb=bil(sc._eyebump[...,None].repeat(3,-1),bu,bv)[...,0]
                gyb,gxb=np.gradient(hb); amp=0.035*(1-k[...,0])                           # solo la esclerotica
                tu=nz(np.cross(np.broadcast_to(g,d.shape),d)+1e-9); tv=np.cross(d,tu); dB=nz(d+amp[...,None]*(gxb[...,None]*tu-gyb[...,None]*tv))
                aS=(0.08+0.06*np.clip((rr-1.4)/1.4,0,1))[...,None]
                heB=np.clip((dB*nz(Vw+L)).sum(-1),0,1)[...,None]; neB=np.clip((dB*L).sum(-1),0,1)[...,None]
                DS=aS*aS/(np.pi*(heB*heB*(aS*aS-1)+1)**2); FcB=0.02+0.98*(1-np.clip((dB*Vw).sum(-1,keepdims=True),0,1))**5
                specS=DS*FcB*neB*0.25; specC=(PUNTO_(he)+he**400*0.05)[...,None]   # (21/12 noche) el sol en la cornea es un punto de ~0.3 mm, no una mancha
                reB=2*(dB*Vw).sum(-1,keepdims=True)*dB-Vw
                envB=k*env_rad(re,GRASS*sunc*np.sin(el))+(1-k)*(0.55*env_rad(reB,GRASS*sunc*np.sin(el))+0.45*env_rad(dB,GRASS*sunc*np.sin(el)))   # la esclerotica refleja borroso
                # (21/12, Agustin: brillo verde en el borde del ojo) el globo es una esfera metida entre los parpados: en el borde visible la normal
                # queda de refilon (Fresnel ~1) y reflejaba el cielo y el pasto como un anillo. En el ojo real ese borde esta tapado por el parpado
                # (contacto, pestanas, sombra): el reflejo del entorno y el menisco se apagan en los ultimos 0.8 mm junto al parpado.
                lidO=np.clip(dl/0.8,0,1)[...,None]; lidO=lidO*lidO*(3-2*lidO); FcL=np.minimum(Fc,0.25)
                # (21/12, prueba de 8 luces) en sombra, nublado y contraluz los ojos quedaban dos agujeros negros: el blanco recibe el cielo que rebota en mejilla y
                # parpados (OJOAMB) y la cornea refleja el cielo como un espejo curvo: la tribuna y el techo tapan hasta ~20 grados
                # (OJOBORDE = seno) y arriba queda la abertura clara del estadio: ese es el brillo que da vida al ojo (OJOCIELO)
                hm_e=nz(Vw[me].mean(0)+L); brk_=(0.12+1.1*np.exp(-((ex-hm_e[0])/0.20)**2)*np.clip(hm_e[2]/0.3,0,1))[...,None]   # el menisco es un cilindro acostado: brilla en un solo tramo, donde refleja la luz
                ojA=float(os.environ.get('OJOAMB','2.7')); ojC=float(os.environ.get('OJOCIELO','9.0')); vq=np.clip((re[...,1:2]-float(os.environ.get('OJOBORDE','0.34')))/0.16,0,1); vq=vq*vq*(3-2*vq)
                # (22/12, 8 luces) el reflejo tapaba medio iris de celeste y los ojos marrones parecian azules: la abertura del estadio es angosta (OJOANCHO), el parpado y las pestanas de arriba
                # tapan sus primeros 1.6 mm, y sale casi blanco (la camara lo ve quemado)
                az_=np.arctan2(re[...,0:1],re[...,2:3])-float(os.environ.get('OJOAZ','-0.30')); vq=vq*np.exp(-(az_/float(os.environ.get('OJOANCHO','0.32')))**4)*np.clip((dv-0.9)/0.9,0,1)[...,None]
                vent=1+k*((ojC-1)*vq-0.45*(1-vq)); eg_=envB.mean(-1,keepdims=True); envB=envB*(1-0.75*k)+eg_*0.75*k
                ce=base*((0.35+0.65*ne)[...,None]*shh*occS*sunc*0.8+(Ea*0.45+0.55*Ea.mean(-1,keepdims=True)*np.array([1.07,0.97,0.94],np.float32))*1.25*ojA*(0.25+0.75*occA))+(specC*k+specS*(1-k))*shh*occS*sunc+np.maximum(FcL,0.03)*envB*vent*(0.35+0.65*occA)*lidO+tear*(Ea*0.9+(0.14+float(os.environ.get('LAGSOL','0.30'))*brk_)*shh*sunc)*np.maximum(occA,0.45)*(0.45+0.55*lidO)+bounE+car*((0.06*np.clip(heB,0,1)**60)*shh*sunc+0.05*Ea)
            else:
                ce=base*((0.35+0.65*ne)[...,None]*shh*occS*sunc*0.8+Ea*1.25*occA)+(he**900*6+he**120*0.10)[...,None]*shh*occS*sunc+np.maximum(Fc,0.03)*env_rad(re,GRASS*sunc*np.sin(el))*occA+tear*(Ea*1.6+0.10*shh*sunc)*occA
        else: ce=base*((0.25+0.75*ne)[...,None]*shh*sunc*0.8+Ea*1.25)+(he**900*6+he**120*0.25)[...,None]*shh*sunc+0.03*env_rad(re,GRASS*sunc*np.sin(el))
        colF_[so_]=np.where(me[...,None],ce,col)
    P,Vw,Ea,shh,iseye,col,H=full_
    # ---- fondo: cancha y tribuna fuera de foco
    gy,gx=np.mgrid[0:H0,0:W0].astype(np.float32); dc=np.stack([(gx+0.5-W0/2)/(fpx/ss),(H0/2-gy-0.5)/(fpx/ss),-np.ones_like(gx)],-1); dw=nz(dc@R); y=dw[...,1:2]
    nzg=cv2.GaussianBlur(np.random.default_rng(5).random((H0,W0)).astype(np.float32),(0,0),3)[...,None]
    bg=np.where(y>0.16,sky_rad(dw)*1.15,np.where(y>0.0,np.array([0.16,0.17,0.20],np.float32)*(0.5+1.2*nzg),np.array([0.05,0.105,0.035],np.float32)*(sunc*np.sin(el)+0.4)*(0.75+0.5*nzg)))
    if os.environ.get('TRIBUNA','1')=='1':                     # (22/12, contra la foto de la medalla) atras de la cara hay una tribuna llena fuera de foco, no una franja gris y pasto liso
        if not hasattr(sc,'_trib'):
            rg_=np.random.default_rng(17); nh,nw=150,1200; pal=np.float32([[.62,.66,.72],[.55,.60,.66],[.20,.34,.62],[.10,.17,.42],[.42,.10,.12],[.50,.42,.34],[.07,.07,.09],[.12,.11,.13],[.40,.24,.17],[.30,.38,.55]]); tb=pal[rg_.choice(10,(nh,nw),p=[.17,.10,.15,.12,.07,.06,.12,.08,.07,.06])]*rg_.uniform(.55,1.15,(nh,nw,1)).astype(np.float32)
            zo=cv2.GaussianBlur(rg_.standard_normal((nh,nw)).astype(np.float32),(0,0),14); zo/=zo.std(); zc=cv2.GaussianBlur(rg_.standard_normal((nh,nw)).astype(np.float32),(0,0),12); zc/=zc.std(); zd=cv2.GaussianBlur(rg_.standard_normal((nh,nw)).astype(np.float32),(0,0),9); zd/=zd.std(); tb=tb*(1+0.34*zo[...,None])*(1+0.16*zc[...,None]*np.float32([-.7,-.2,1.0])+0.14*np.clip(zd,0,2)[...,None]*np.float32([1.0,-.5,-.4])); tb[::25]*=0.35; tb[:, ::97]*=0.55; tb[78:84]=tb[78:84]*0.25+np.float32([.10,.16,.34])*0.75; sc._trib=np.clip(tb,0.01,1.3).astype(np.float32)
        yt=dw[...,1]; az_t=np.arctan2(dw[...,0],-dw[...,2]); mv=np.clip((0.62-yt)/1.04*150,0,149).astype(np.float32); mu=((az_t/(2*np.pi)+0.5)*1200%1199).astype(np.float32)
        tri=cv2.remap(sc._trib,mu,mv,cv2.INTER_LINEAR)*(STANDS/np.float32([0.34,0.32,0.30]))*float(os.environ.get('TRIBK','0.48')); wt=(np.clip((yt+0.42)/0.04,0,1)*np.clip((0.62-yt)/0.05,0,1))[...,None]; bg=bg*(1-wt)+tri*wt
    bg=bg*getattr(sc,'fondok',1.0); bg=cv2.GaussianBlur(bg.astype(np.float32),(0,0),W0/float(os.environ.get('BOKEH','34'))); bgL_=bg; bg=cv2.resize(bg,(Wf,Hf),interpolation=cv2.INTER_LINEAR)[y0_:y0_+H,x0_:x0_+W]
    col=np.where(m[...,None],col,bg)
    if getattr(sc,'_pel',None) is not None:
        ispel,cP,kP=sc._pel; sc._pel=None; ok_=(~ispel).astype(np.float32); wq=cv2.GaussianBlur(ok_,(0,0),1.5)
        under=np.stack([cv2.GaussianBlur(col[...,i]*ok_,(0,0),1.5)/np.maximum(wq,1e-4) for i in range(3)],-1)   # lo que queda debajo del pelito (piel o fondo)
        kP=np.asarray(kP,np.float32).reshape(kP.shape[:2]+(1,)) if np.ndim(kP)>=2 else np.float32(kP)
        cn_=np.where(ispel[...,None],under*(1-0.35*kP)+cP*kP,col); wP=float(np.clip((mmpx-0.06)/0.08,0,1)) if os.environ.get('PELOAA','1')=='1' else 0.0
        if wP>0:                                             # vello mas fino que un pixel: a contraluz eran puntos blancos sueltos. Se topa su brillo y se reparte entre los vecinos
            b0_=np.where(ispel[...,None],under,col); dl_=(cn_-b0_).astype(np.float32); tp=np.abs(dl_).max(-1,keepdims=True); tope=0.60/max(wP,1e-3); dl_=dl_*np.minimum(1,tope/np.maximum(tp,1e-6)); cn_=b0_+dl_*(1-wP)+wP*cv2.GaussianBlur(dl_,(0,0),1.6)
        col=cn_
    ry_,rx_=y0_//ss,x0_//ss; hc_,wc_=H//ss,W//ss
    hm8=np.zeros((H0,W0),np.float32); hm8[ry_:ry_+hc_,rx_:rx_+wc_]=cv2.resize((ishair&~(sc.PEL[t] if getattr(sc,'PEL',None) is not None else False)).astype(np.float32),(wc_,hc_),interpolation=cv2.INTER_AREA); sc.dbg_hm=hm8   # mascara del pelo (medir)
    out_=(aces(bgL_*expo)**(1/2.2)).astype(np.float32); col=aces(f4(col)*expo)**(1/2.2)
    out_[ry_:ry_+hc_,rx_:rx_+wc_]=cv2.resize(col.astype(np.float32),(wc_,hc_),interpolation=cv2.INTER_AREA)
    return (np.clip(out_,0,1)*255+0.5).astype(np.uint8)
VIEWS={'frente_linea_del_pelo':dict(yaw=6,pitch=-8,sunAz=-30,sunEl=46,fpx=3000,cy=1.775,cz=0.10),      # (15/12) linea del nacimiento del pelo en la frente
       'barba_tres_cuartos':dict(yaw=-28,pitch=-2,sunAz=-55,sunEl=38,fpx=3000,cy=1.64,cz=0.08),      # (20/12) barba y bigote de cerca
       'pelo_2026_frente':dict(yaw=16,pitch=-2,sunAz=-25,sunEl=42,fpx=1700,cy=1.725,cz=0.06),      # (20/12 noche) como la foto de Messi 2026
       'pelo_2026_perfil':dict(yaw=-80,pitch=-3,sunAz=-40,sunEl=40,fpx=1500,cy=1.73,cz=0.06),
       'pelusa_contraluz_perfil':dict(yaw=-75,pitch=-3,sunAz=105,sunEl=20,fpx=2600,cy=1.715,cz=0.10,expo=0.9),   # (20/12) pelusa y SSS a contraluz
       'pelo_entero_perfil_izq':dict(yaw=80,pitch=-3,sunAz=40,sunEl=40,fpx=1450,cy=1.74,cz=0.03),      # (21/12) pelo entero: su lado izquierdo
       'pelo_entero_atras':dict(yaw=180,pitch=-5,sunAz=150,sunEl=42,fpx=1450,cy=1.74,cz=0.02),
       'pelo_entero_tres_cuartos_atras':dict(yaw=-140,pitch=-8,sunAz=-120,sunEl=40,fpx=1450,cy=1.74,cz=0.03),
       'pelo_entero_arriba':dict(yaw=10,pitch=-55,sunAz=-30,sunEl=55,fpx=1450,cy=1.76,cz=0.04),
       'final_mundial_3q':dict(yaw=-62,pitch=-3,sunAz=-40,sunEl=55,fpx=1500,cy=1.70,cz=0.05),      # (21/12) como la foto de la final del Mundial (19/7/2026)
       'barba_final_3q':dict(yaw=-62,pitch=-2,sunAz=-40,sunEl=55,fpx=2800,cy=1.655,cz=0.08),
       'cejas_final_3q':dict(yaw=-45,pitch=-3,sunAz=-40,sunEl=55,fpx=4200,cy=1.722,cz=0.12),
       'flequillo_desde_abajo':dict(yaw=20,pitch=22,sunAz=-25,sunEl=42,fpx=2400,cy=1.775,cz=0.11),      # (21/12) el flequillo mirado desde abajo: aire debajo?
       'nuca_y_oreja':dict(yaw=115,pitch=-2,sunAz=120,sunEl=38,fpx=2200,cy=1.70,cz=0.02),              # detras de la oreja y nuca: pelo flotando?
       'pelusa_zoom_frente':dict(yaw=-75,pitch=-3,sunAz=105,sunEl=20,fpx=8000,cy=1.745,cz=0.16,expo=0.9),   # (21/12) borde de la frente de cerca
       'barba_contraluz':dict(yaw=24,pitch=-2,sunAz=150,sunEl=28,fpx=3000,cy=1.64,cz=0.08,expo=0.85),
       'cejas_sol_bajo_de_costado':dict(yaw=14,pitch=-4,sunAz=-80,sunEl=22,fpx=4400,cy=1.722,cz=0.12),
       'pelo_luz_sol_de_frente':dict(yaw=-30,pitch=-6,sunAz=-40,sunEl=38,fpx=2100,cy=1.775,cz=0.03),   # (15/12) el mismo pelo con cuatro luces: color
       'pelo_luz_sol_alto':dict(yaw=-30,pitch=-6,sunAz=-10,sunEl=72,fpx=2100,cy=1.775,cz=0.03),
       'pelo_luz_sol_bajo_de_costado':dict(yaw=-30,pitch=-6,sunAz=-110,sunEl=11,fpx=2100,cy=1.775,cz=0.03,expo=0.8),
       'pelo_luz_contraluz':dict(yaw=-30,pitch=-6,sunAz=140,sunEl=26,fpx=2100,cy=1.775,cz=0.03,expo=0.85),
       'tres_cuartos_sol_de_tarde':dict(yaw=-26,pitch=-3,sunAz=-62,sunEl=36,fpx=1800,cy=1.69,cz=0.05),
       'contraluz':dict(yaw=24,pitch=-3,sunAz=152,sunEl=30,fpx=1800,cy=1.69,cz=0.05,expo=0.85),
       'ojos_y_cejas_sol_alto':dict(yaw=12,pitch=-2,sunAz=-38,sunEl=56,fpx=3800,cy=1.705,cz=0.12),
       'pelo_contraluz':dict(yaw=18,pitch=-6,sunAz=168,sunEl=24,fpx=2500,cy=1.765,cz=0.02,expo=0.9),
       'pelo_sol_de_costado_atras':dict(yaw=-38,pitch=-4,sunAz=118,sunEl=30,fpx=2500,cy=1.76,cz=0.0,expo=0.7),
       'frente_y_nariz':dict(yaw=16,pitch=-5,sunAz=-34,sunEl=48,fpx=3300,cy=1.725,cz=0.10),
       'ojos_de_cerca':dict(yaw=10,pitch=-2,sunAz=-38,sunEl=50,fpx=5600,cy=1.705,cz=0.12),
       'ojos_sol_bajo_de_frente':dict(yaw=10,pitch=-2,sunAz=-22,sunEl=20,fpx=5600,cy=1.705,cz=0.12),
       'ojo_frente_cerca':dict(yaw=6,pitch=-2,sunAz=-30,sunEl=32,fpx=11000,cx=-0.032,cy=1.704,cz=0.15),    # (21/12) pestanas de un ojo
       'ojo_tres_cuartos_cerca':dict(yaw=-42,pitch=-3,sunAz=-50,sunEl=32,fpx=10000,cx=-0.032,cy=1.704,cz=0.15),
       'ojo_perfil_cerca':dict(yaw=-82,pitch=-2,sunAz=-60,sunEl=30,fpx=9000,cx=-0.040,cy=1.704,cz=0.14),
       'perfil_sol_bajo':dict(yaw=-74,pitch=-2,sunAz=-128,sunEl=16,fpx=1900,cy=1.685,cz=0.04,expo=0.6)}
if __name__=='__main__':
    import os; from PIL import Image
    out=sys.argv[1]; name=sys.argv[2]; gion=(len(sys.argv)<4 or sys.argv[3]!='plano')
    sc=Scene([os.environ.get('STR','/tmp/mr/strands_full.npz'),os.environ.get('FILL','/tmp/mr/fill.npz')],'/tmp/mr/out/tex/face_bsm_alp.png'); own=np.asarray(Image.open('/tmp/mr/sss2/own/966b8f46d9e7_para_ver.png').convert('RGB')).astype(np.float32)/255
    if os.environ.get('SINCAP')=='1':                  # sin el casquete del pelo viejo (hair_high malla 1: las primeras 783 caras con textura de pelo)
        kp=np.ones(len(sc.F),bool); kp[np.nonzero(sc.M==1)[0][:783]]=False; sc.F,sc.K,sc.M,sc.Pv,sc.PEL,sc.KND=sc.F[kp],sc.K[kp],sc.M[kp],sc.Pv[kp],sc.PEL[kp],sc.KND[kp]
    sc.occ=np.ascontiguousarray(own[...,2]); sc.occk=0.55; sc.own=np.ascontiguousarray(own); prep(sc)
    hm=int(os.environ.get('HMOD','0')); sc.hmod=hm; sc.jit=np.random.default_rng(9).random(len(sc.F)).astype(np.float32)[np.arange(len(sc.F))//24*24%len(sc.F)]
    sc.ojos=int(os.environ.get('OJOS','1'))
    if float(os.environ.get('SUDOR','0'))>0: sweat_maps(sc,float(os.environ['SUDOR']))
    if os.environ.get('SRM'): sc.srm=np.ascontiguousarray(np.asarray(Image.open(os.environ['SRM']).convert('RGB'))[...,:2].astype(np.float32)/255)
    pw=int(os.environ.get('PW','760')); kw=dict(VIEWS[name]); kw['fpx']=kw['fpx']*pw/760
    Image.fromarray(render(sc,W=pw,H=pw,gion=gion,**kw)).save(out); print(out)
