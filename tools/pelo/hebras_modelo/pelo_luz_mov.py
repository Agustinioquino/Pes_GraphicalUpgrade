# (21/12 mg7osx, Agustin 17:20 local: "revisa las sombras con el movimiento y el detalle de la luz al mover la camara")
# LUZ Y SOMBRA DEL PELO QUE SIGUEN AL MOVIMIENTO (vista previa). Lo que fallaba en fisica26_video.py:
#   1. el grosor de pelo hacia el sol se calculaba UNA vez con el cuadro 0: al moverse el pelo la sombra quedaba pegada al peinado de reposo;
#   2. el pelo de la cabeza no le hacia sombra a la piel (el flequillo no oscurecia la frente) ni a la barba, cejas y patillas;
#   3. la oclusion del cielo tambien era la de reposo, y la luz era hair_light2 en vez de la aprobada (hmod 5 = hair_light3);
#   4. cada muestra de hebra caia en UN pixel (int): al mover la camara las hebras saltaban de pixel en pixel (titilaban).
# Aca los mapas de opacidad se rehacen en cada cuadro con las hebras en su lugar (mismas capas y mismo peso que prev4.hair_dom) y TODOS los
# pelos (simulados, finos y gruesos) pasan por la misma cuenta de luz (Agustin 17:36 local: "que esos pelos nuevas tengan los mismos
# efectos de luz rebote translucidez y sombras", "que no se sientan diferewntes"):
#   sol = hair_light3 (brillo blanco, luz que cruza el pelo, segundo brillo con color, dispersion entre pelos), sombra de la cabeza con
#   penumbra (prev4.pcss) y pelos cruzados (mapa del sol); cielo + rebote del pasto, la camiseta y la piel = prev4.gi, tapado por los pelos
#   que hay en 6 direcciones y teñido por lo que cruza.
import os, math, numpy as np, cv2, numba
from numba import prange
from scipy.spatial import cKDTree
import prev4
nz=lambda a:a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-12)
LUZ=dict(KTT='0.46',KABS='2.7',KCE='1.15',HTRT='0.6',HRK='1.4',HROUGH='0.42')              # v36e (Agustin: "perdio reactividad con la luz", "no muy oscuro", "siii mejor"); v36: KTT 0.34, KABS 2.5, KCE 1.5, HTRT 0.3, HRK 1.2; v35: HTRT 0.35, HRK 1.8
def valores_aprobados():
    # se imponen: los lanzadores viejos (correr36.py, correr_final.py) mandan los de v35 por entorno. Para probar otros: HRK_V36, HTRT_V36...
    for k,v in LUZ.items(): os.environ[k]=os.environ.get(k+'_V36',v)
def ejes(Ld):
    up=np.array([0,1.0,0]) if abs(Ld[1])<0.95 else np.array([1.0,0,0]); xx=nz(np.cross(up,Ld)); return np.stack([xx,np.cross(Ld,xx),Ld])
# ---- mapa de opacidad ---------------------------------------------------------------------------------------------------------------
@numba.njit(cache=True)
def _frente(q,val,px,Wd):
    z0=np.full((Wd,Wd),-1e3,np.float32); Ns,M=val.shape
    for i in range(Ns):
        for j in range(M-1):
            if not(val[i,j] and val[i,j+1]): continue
            a=q[i,j]; b=q[i,j+1]; n=int(math.hypot(b[0]-a[0],b[1]-a[1])/px*1.5)+1
            for k in range(n):
                f=(k+0.5)/n; x=int((a[0]+(b[0]-a[0])*f)/px+Wd/2); y=int(-(a[1]+(b[1]-a[1])*f)/px+Wd/2); z=a[2]+(b[2]-a[2])*f
                if 0<=x<Wd and 0<=y<Wd and z>z0[y,x]: z0[y,x]=z
    return z0
@numba.njit(cache=True)
def _capas(q,hw,val,px,Wd,z0,edg):
    nb=len(edg)-1; C=np.zeros((nb,Wd,Wd),np.float32); Ns,M=val.shape
    for i in range(Ns):
        for j in range(M-1):
            if not(val[i,j] and val[i,j+1]): continue
            a=q[i,j]; b=q[i,j+1]; l2=math.hypot(b[0]-a[0],b[1]-a[1]); n=int(l2/px*1.5)+1
            for k in range(n):
                f=(k+0.5)/n; fx=(a[0]+(b[0]-a[0])*f)/px+Wd/2-0.5; fy=-(a[1]+(b[1]-a[1])*f)/px+Wd/2-0.5; x=int(math.floor(fx)); y=int(math.floor(fy))
                if x<0 or y<0 or x>=Wd-1 or y>=Wd-1: continue
                z=a[2]+(b[2]-a[2])*f; w=2*(hw[i,j]+(hw[i,j+1]-hw[i,j])*f)*l2/n/(px*px); d=z0[int(fy+0.5),int(fx+0.5)]-z; c=0       # ancho x largo visto desde la luz / area del texel
                while c<nb-1 and d>edg[c+1]: c+=1
                u=fx-x; v=fy-y
                C[c,y,x]+=w*(1-u)*(1-v); C[c,y,x+1]+=w*u*(1-v); C[c,y+1,x]+=w*(1-u)*v; C[c,y+1,x+1]+=w*u*v
    return C
@numba.njit(parallel=True,cache=True)
def _leer(cum,z0,edg,Q,px,bias):
    Wd=z0.shape[0]; nb=len(edg)-1; o=np.zeros(len(Q),np.float32)
    for i in prange(len(Q)):
        fx=Q[i,0]/px+Wd/2-0.5; fy=-Q[i,1]/px+Wd/2-0.5
        if not(fx>=0 and fy>=0 and fx<Wd-1 and fy<Wd-1): continue
        x=int(fx); y=int(fy); u=fx-x; v=fy-y; s=0.0
        for dy in range(2):
            for dx in range(2):
                d=z0[y+dy,x+dx]-Q[i,2]-bias
                if d<=0: continue
                j=0
                while j<nb-1 and d>edg[j+1]: j+=1
                t=min(1.0,(d-edg[j])/(edg[j+1]-edg[j])); a=cum[j,y+dy,x+dx]; s+=(u if dx else 1-u)*(v if dy else 1-v)*(a+t*(cum[j+1,y+dy,x+dx]-a))
        o[i]=s
    return o
C0=np.array([0.0,1.74,0.03])                                           # centro fijo en la cabeza: el mismo mapa sirve para todas las camaras
BORRA=float(os.environ.get('BORRA','0.08'))
def opacidad(X,HW,VAL,Ld,px=0.35e-3,half=0.15,bias=1e-3):
    """n(P): pelos que cruza la luz de direccion Ld hasta P, con las hebras X [Ns,M,3] de ESTE cuadro"""
    RL=ejes(Ld); Wd=int(2*half/px); edg=prev4.EDG_DOM.astype(np.float32); q=((X-C0)@RL.T).astype(np.float32); hw=HW.astype(np.float32)
    z0=cv2.dilate(_frente(q,VAL,px,Wd),np.ones((3,3),np.uint8)); B=_capas(q,hw,VAL,px,Wd,z0,edg); nb=len(edg)-1
    cum=np.zeros((nb+1,Wd,Wd),np.float32)
    for j in range(nb): cum[j+1]=cum[j]+cv2.GaussianBlur(B[j],(0,0),0.7+BORRA*min(float(edg[j]+edg[j+1])/2,0.02)/px)     # cuanto mas lejos del pelo que tapa, mas blanda la sombra (sol + luz que se desparrama entre pelos)
    z0a=cv2.dilate(z0,np.ones((3,3),np.uint8))                          # para la piel (como prev4 desde 8420f9a): el borde ablandado llega mas lejos que z0
    def n(P,piel=False):
        sh=P.shape[:-1]; Q=((P.reshape(-1,3)-C0)@RL.T).astype(np.float32); return _leer(cum,z0a if piel else z0,edg,Q,px,bias).reshape(sh)
    return n
CIELO=[(np.array([0.0,1.0,0.0]),0.30)]+[(nz(np.array([np.sin(a)*np.cos(0.61),np.sin(0.61),np.cos(a)*np.cos(0.61)])),0.14) for a in np.arange(5)*2*np.pi/5]
# ---- la misma cuenta que prev4.hair_light3, compilada (2.6 millones de nodos por cuadro) ------------------------------------------------
@numba.njit(cache=True)
def _it(x,xs,ys):
    n=len(xs)
    if x<=xs[0]: return ys[0]
    if x>=xs[n-1]: return ys[n-1]
    a=0; b=n-1
    while b-a>1:
        m=(a+b)//2
        if xs[m]<=x: a=m
        else: b=m
    return ys[a]+(ys[b]-ys[a])*(x-xs[a])/(xs[b]-xs[a])
@numba.njit(cache=True)
def _G(B,th): return math.exp(-0.5*th*th/(B*B))/(2.5066283*B)
@numba.njit(cache=True)
def _Fr(c): m=1-min(max(c,0.0),1.0); return 0.04652+(1-0.04652)*m**5
@numba.njit(parallel=True,cache=True,fastmath=True)
def _luz3(T,V,L,sa,jit,vis,nS,act,SA,tb,shf0,rough,db,kspec,HRK,HTRT,KTT,KABS):
    N=len(T); out=np.zeros((N,3),np.float32)
    for i in prange(N):
        if not act[i]: continue
        sL=min(max(T[i,0]*L[0]+T[i,1]*L[1]+T[i,2]*L[2],-1.0),1.0); sV=min(max(T[i,0]*V[i,0]+T[i,1]*V[i,1]+T[i,2]*V[i,2],-1.0),1.0); VoL=V[i,0]*L[0]+V[i,1]*L[1]+V[i,2]*L[2]
        cD=max(math.cos(0.5*abs(math.asin(sV)-math.asin(sL))),0.05); cTt=math.sqrt(min(max(1-(sV/1.55)**2,0.05),1.0))
        a=0.0; b=0.0; c=0.0
        for k in range(3):
            lp=L[k]-sL*T[i,k]; vp=V[i,k]-sV*T[i,k]; a+=lp*vp; b+=lp*lp; c+=vp*vp
        cPhi=min(max(a/math.sqrt(b*c+1e-8),-1.0),1.0); cH=math.sqrt(min(max(0.5+0.5*cPhi,0.0),1.0)); r=rough[i]+(jit[i]-0.5)*0.05; shf=shf0+(jit[i]-0.5)*0.02
        BR=r*r; BT=0.5*r*r; BTR=2*r*r; npp=1.19/cD+0.36*cD; ia=1/npp; hh=min(max(cH*(1+ia*(0.6-0.8*cPhi)),0.0),1.0)
        cGt=math.sqrt(min(max(1-(hh*ia)**2,0.0),1.0)); cGt2=math.sqrt(1-(0.5*ia)**2); n=nS[i]; e0=math.exp(-n); kAz=1-e0
        fT=_Fr(cD*math.sqrt(min(max(1-hh*hh,0.0),1.0))); fTR=_Fr(cD*0.5); fR=_Fr(math.sqrt(min(max(0.5+0.5*VoL,0.0),1.0)))
        NR=0.25*cH; NT=math.exp(-3.65*cPhi-3.98); NTR=math.exp(17*cPhi-16.78); xs=sL+sV; cd2=cD*cD
        q=np.empty((6,3)); sf2=0.0
        for k in range(3):
            for m in range(6): q[m,k]=_it(sa[i,k],SA,tb[m])
            sf2+=n*q[4,k]*q[4,k]/3
        l0=np.empty((2,3))
        for w in range(2):
            ex=sf2 if w else 0.0; mx=kAz if w else 0.0
            R=_G(math.sqrt((BR*1.41421356*max(cH,0.05))**2+ex),xs+2*shf)*(NR*(1-mx)+0.159*mx)*fR
            TT=_G(math.sqrt(BT*BT+ex),xs-shf)*(NT*(1-mx)+0.131*mx)*(1-fT)**2*KTT; TR=_G(math.sqrt(BTR*BTR+ex),xs-4*shf)*(NTR*(1-mx)+0.120*mx)*(1-fTR)**2*fTR
            for k in range(3): l0[w,k]=R*kspec[i]*HRK+TT*math.exp(-KABS*sa[i,k]*2*cGt/cTt)+TR*math.exp(-sa[i,k]*4*cGt2/cTt)*kspec[i]*HTRT
        for k in range(3):
            af=q[0,k]; ab=q[1,k]; alf=q[2,k]; alb=q[3,k]; btf=q[4,k]; btb=q[5,k]; af2=af*af; q1=max(1-af2,1e-3); Ab=ab*af2/q1+ab**3*af2/q1**3
            Db=alb*(1-2*ab*ab/q1**2)+alf*(2*q1**2+4*af2*ab*ab)/q1**3
            Sb=(1+db*af2)*(ab*math.sqrt(2*btf**2+btb**2)+ab**3*math.sqrt(2*btf**2+3*btb**2))/(ab+ab**3*(2*btf+3*btb))
            fb=2*Ab*_G(Sb,xs-Db)/(math.pi*cd2); fbs=2*Ab*_G(math.sqrt(Sb*Sb+sf2),xs-Db)/(math.pi*cd2)
            Tg=e0*vis[i]; Ts=KTT*max(math.exp(-n*(1-af))-e0,0.0)*vis[i]*math.exp(-(KABS-1)*sa[i,k]*2)
            out[i,k]=math.pi*(Tg*(l0[0,k]+db*fb)+Ts*(l0[1,k]+math.pi*db*fbs))
    return out
def luz3(T,V,L,sa,jit,vis,n,act=None,rough=None,db=0.7,kspec=1.0):
    D=prev4.dual_tab(); sh=T.shape[:-1]; f=lambda a,k:np.ascontiguousarray(np.broadcast_to(a,sh+((3,) if k else ())).reshape((-1,3) if k else (-1,)),np.float32)
    tb=np.stack([np.asarray(D[k],np.float64) for k in ('af','ab','alf','alb','btf','btb')])
    act=np.ones(int(np.prod(sh)),bool) if act is None else act.ravel()
    return _luz3(f(T,1),f(V,1),np.asarray(L,np.float64),f(sa,1),f(jit,0),f(vis,0),f(n,0),act,np.asarray(D['SA'],np.float64),tb,float(D.get('SHF',0.05)),
                 f(float(os.environ.get('HROUGH','0.42')) if rough is None else rough,0),db,f(kspec,0),float(os.environ.get('HRK','1')),float(os.environ.get('HTRT','1')),float(os.environ.get('KTT','1')),float(os.environ.get('KABS','1'))).reshape(sh+(3,))
# KTT = cuanta luz atraviesa los pelos, KABS = cuanto la tine la melanina: a contraluz el pelo marron oscuro de Messi salia rubio casi blanco (v36)
def color_sol(L,sun=3.3):                                              # el color del sol de prev4.render (SUNC: segun la altura)
    k=float(np.clip((np.degrees(np.arcsin(np.clip(L[1],-1,1)))-5)/55,0,1)); k=1.0 if os.environ.get('SOLBLANCO','0')=='1' else k; return ((np.array([1.0,0.86,0.70])*(1-k)+np.array([1.0,0.97,0.93])*k)*sun).astype(np.float32)
# ---- cielo + rebotes en el pelo ----------------------------------------------------------------------------------------------------------
class Rebote:
    """luz del cielo y rebote (pasto, camiseta, piel) que recibe el pelo: prev4.gi en NM puntos del peinado, en cada cuadro. Los rayos de prev4
    chocaban tambien con las hebras; rehacer esa escena por cuadro es lento, asi que se mide una vez (escena con hebras / sin hebras, en
    reposo) cuanta luz queda segun cuanto cielo le llega al nodo, y en cada cuadro se usa el cielo de ESE cuadro (mapas CIELO)."""
    def __init__(s,P,N,L,sc,cielo,scPelo=None,NM=6000,seed=4,cache=None):
        # cielo = cuanto cielo llega a cada nodo en reposo (0..1). TAPA: tabla cielo -> cuanta luz de prev4.gi queda (R,G,B)
        # LMIN: las raices que quedan debajo de la piel no ven nada (cero contra cero) y no sirven para medir
        g=np.random.default_rng(seed); s.i=np.sort(g.choice(len(P),min(NM,len(P)),replace=False)); s.N=N[s.i]; s.tx=np.array([0.0,1.0]); s.ty=np.ones((2,3)); LMIN=0.03
        if cache and os.path.exists(cache): z=np.load(cache); s.tx,s.ty,ok=z['tx'],z['ty'],z['ok']
        else:
            b=s._gi(sc,P[s.i],L,96); ok=b[:,1]>LMIN
            if scPelo is not None:
                a=s._gi(scPelo,P[s.i],L,96); q=ok&(s.N[:,1]>0.3); r=np.clip(a[q]/b[q],0,1); c=cielo[s.i][q]; e=np.linspace(0,1,13); u=np.clip(np.searchsorted(e,c,'right')-1,0,11)
                k=[j for j in range(12) if (u==j).sum()>=20]; s.tx=np.array([c[u==j].mean() for j in k]); s.ty=np.maximum.accumulate(np.array([np.median(r[u==j],0) for j in k]),0)
                if cache: np.savez(cache,tx=s.tx,ty=s.ty,ok=ok)
        s.i=s.i[ok]; s.N=s.N[ok]; d,k=cKDTree(P[s.i]).query(P,k=6,workers=-1); w=1/(d+2e-3); s.k=k; s.w=(w/w.sum(1,keepdims=True)).astype(np.float32)
    def _gi(s,sc,P,L,nray):
        C=C0; up=np.array([0,1.0,0]); xx=nz(np.cross(up,L)); RL=np.stack([xx,np.cross(L,xx),L]); SW=1500; sfp=SW/0.36; F=sc.F
        SL=sc.proj(RL,C,1.0,sfp,SW,SW,ortho=True); zl,_,_=prev4.rast(SL[F,0],SL[F,1],SL[F,2],sc.UV[F,0],sc.UV[F,1],sc.K,sc.ah,sc.af,SW,SW,0.35)
        def litf(c):
            qq=(c-C)@RL.T; ix=np.clip((sfp*qq[:,0]+SW/2).astype(int),0,SW-1); iy=np.clip((-sfp*qq[:,1]+SW/2).astype(int),0,SW-1); return (zl[iy,ix]<=-(1.0-qq[:,2])+0.002).astype(np.float32)
        return prev4._gi_solo(sc,P[:,None].astype(np.float32),s.N[:,None].astype(np.float32),np.ones((len(P),1),bool),L,color_sol(L),float(np.degrees(np.arcsin(L[1]))),litf,nray,luz=(zl,C,RL,sfp,SW))[:,0]
    def __call__(s,sc,P,L):
        """Ea en cada nodo de las hebras simuladas, posicion P de este cuadro"""
        e=s._gi(sc,P[s.i],L,int(os.environ.get('NRAY','48'))); return (e[s.k]*s.w[...,None]).sum(1).astype(np.float32)
def tangentes(X,VAL):
    T=nz(np.diff(X,axis=1)); T=np.concatenate([T,T[:,-1:]],1); u=np.zeros(VAL.shape,bool); u[:,:-1]=VAL[:,:-1]&~VAL[:,1:]; u[:,-1]=VAL[:,-1]     # la punta sigue al tramo anterior
    i,j=np.nonzero(u); T[i,j]=T[i,np.maximum(j-1,0)]; return np.where(VAL[...,None],T,[0,1.0,0]).astype(np.float32)
AMBH=float(os.environ.get('AMBH','2.4')); AMBNEU=float(os.environ.get('AMBNEU','0.95'))          # v36: medido contra las fotos (pelo en sombra ~1/5 del claro de la piel, gris neutro, no azul)
# v35: AMBH=0.65, AMBNEU=0:                                            # ajustado para que el pelo en sombra mida lo mismo que en la imagen aprobada (daba 1.55 veces mas)
@numba.njit(parallel=True,cache=True)
def _amb(o,sol,sunc,n6,w6,af,hms,rA,Ea,act,tx,ty,kc,amb,neu):
    for i in prange(len(o)):
        if not act[i]: continue
        q=0.0
        for d in range(len(w6)): q+=w6[d]*math.exp(-n6[d,i]*kc)
        Ey=0.2126*Ea[i,0]+0.7152*Ea[i,1]+0.0722*Ea[i,2]
        for k in range(3):
            s=0.0
            for d in range(len(w6)): s+=w6[d]*math.exp(-n6[d,i]*(1-af[i,k]))
            o[i,k]=sol[i,k]*sunc[k]+(hms[i,k]+rA)*(Ea[i,k]*(1-neu)+Ey*neu)*_it(q,tx,ty[k])*1.6*amb[i]*s
KCIELO=0.35                                                             # cuanto apaga cada pelo al cielo (para la tabla TAPA)
def cielo_en(ns): return sum(w*np.exp(-KCIELO*n) for n,(_,w) in zip(ns,CIELO))
def _por_nodo(a,sh): a=np.asarray(a,np.float32); return np.ascontiguousarray(np.broadcast_to(a if a.ndim==0 else a[:,None],sh)).ravel()      # un valor, o uno por pelo (barba / cejas)
def luz_nodos(X,VAL,SA,JIT,L,ojo,visSk,Ea,mapas,relleno=None,act=None,tapa=(np.array([0.0,1.0]),np.ones((2,3))),incl=None,brillo=None,amb=None,neu=None,rough=None):
    """color lineal de cada nodo (cualquier pelo). mapas = (sol, [6 del cielo]) de este cuadro; relleno = (n sol, n[6] cielo) de la barba, nuca y
    patillas (casi quietas en la cabeza); act = nodos que se van a ver"""
    sh=VAL.shape; act=(VAL if act is None else act&VAL); T=tangentes(X,VAL); T=T if incl is None else nz(T+incl).astype(np.float32); V=nz(ojo-X).astype(np.float32); ia=np.nonzero(act.ravel())[0]; Q=X.reshape(-1,3)[ia]
    def lee(f,extra):
        o=np.zeros(VAL.size,np.float32); o[ia]=f(Q)
        return o if extra is None else o+extra.ravel()
    nS=lee(mapas[0],None if relleno is None else relleno[0]); sol=luz3(T,V,L,SA,JIT,visSk,nS.reshape(sh),act,kspec=1.0 if brillo is None else brillo[:,None],rough=rough)
    D=prev4.dual_tab(); af=np.stack([np.interp(SA[...,i],D['SA'],D['af']) for i in range(3)],-1).astype(np.float32); rA=float((D['af'][-1]+D['ab'][-1])/0.082*float(os.environ.get('KRA','0.14')))
    n6=np.stack([lee(f,None if relleno is None else relleno[1][d]) for d,f in enumerate(mapas[1])]); o=np.zeros((VAL.size,3),np.float32)
    _amb(o,sol.reshape(-1,3),color_sol(L),n6,np.array([w for _,w in CIELO],np.float32),af.reshape(-1,3),prev4.hair_ms_color(SA).reshape(-1,3).astype(np.float32),rA,np.ascontiguousarray(Ea.reshape(-1,3),np.float32),act.ravel(),np.asarray(tapa[0],np.float64),np.ascontiguousarray(tapa[1].T,np.float64),KCIELO,_por_nodo(AMBH if amb is None else amb,sh),AMBNEU if neu is None else neu)
    return o.reshape(sh+(3,))
def mapas_de(X,HW,VAL,L): return (opacidad(X,HW,VAL,L),[opacidad(X,HW,VAL,d) for d,_ in CIELO])
# ---- sombra de las hebras en todo lo que dibuja prev4 (piel, ojos, barba, cejas): se suma a su mapa de opacidad, sin tocar prev4 ---------
HEBRAS={}                                                              # direccion de luz -> n(P) de este cuadro
def _clave(d): return tuple(np.round(np.asarray(d,float),3))
def poner_hebras(mapas,L): HEBRAS.clear(); HEBRAS[_clave(L)]=mapas[0]; HEBRAS.update({_clave(d):f for (d,_),f in zip(CIELO,mapas[1])})
if not hasattr(prev4,'_dom_solo'):
    prev4._dom_solo=prev4.hair_dom
    def _dom_con_hebras(sc,Ld,C,*a,**k):
        f=prev4._dom_solo(sc,Ld,C,*a,**k); g=HEBRAS.get(_clave(Ld)) if getattr(sc,'con_hebras',False) else None
        return f if g is None else (lambda P,piel=False: f(P,piel)+g(P,piel))       # la sombra de las hebras va afuera del mapa que guarda prev4
    prev4.hair_dom=_dom_con_hebras
    # el cielo que las hebras le tapan a la piel (bajo el flequillo quedaba azulada: los rayos de prev4.gi no ven las hebras simuladas)
    prev4._gi_solo=prev4.gi
    def _gi_con_hebras(sc,P,N,msk,*a,**k):
        E=prev4._gi_solo(sc,P,N,msk,*a,**k)
        if not(getattr(sc,'con_hebras',False) and HEBRAS): return E
        i=np.nonzero(msk.ravel())[0]; p=P.reshape(-1,3)[i]; n=N.reshape(-1,3)[i]; t=np.zeros(len(i)); t0=np.zeros(len(i)); s=0.15*(1-n[:,1])          # s: lo que llega de abajo (pasto, camiseta) no lo tapa el pelo
        for d,w in CIELO: c=w*np.clip(n@d,0,1); t0=t0+c; t+=c*np.exp(-HEBRAS[_clave(d)](p,True))
        E=E.copy(); E.reshape(-1,3)[i]*=((t+s)/np.maximum(t0+s,1e-3))[:,None].astype(np.float32); return E
    prev4.gi=_gi_con_hebras
# ---- dibujo de las hebras ----------------------------------------------------------------------------------------------------------------
CAPAS=np.array([0,.25,.5,.8,1.2,1.7,2.4,3.4,5.0,8.0,14.0],np.float32)*1e-3   # profundidad (m) detras del pelo de adelante de cada capa del dibujo
@numba.njit(cache=True)
def _frente_pant(P0,P1,Z0,Z1,zb,W,H):
    zf=np.full((H,W),-1e9,np.float32)
    for i in range(P0.shape[0]):
        ex=P1[i,0]-P0[i,0]; ey=P1[i,1]-P0[i,1]; n=int(math.hypot(ex,ey)*1.5)+1
        for k in range(n):
            f=(k+0.5)/n; ix=int(math.floor(P0[i,0]+ex*f)); iy=int(math.floor(P0[i,1]+ey*f)); z=Z0[i]+(Z1[i]-Z0[i])*f
            if 0<=ix<W and 0<=iy<H and z>zf[iy,ix] and z>=zb[iy,ix]-0.0015: zf[iy,ix]=z
    return zf
@numba.njit(parallel=True,cache=True)
def _componer(P0,P1,Z0,Z1,C0,C1,W0,W1,zb,zf,W,H,edg,NB):
    ac=np.zeros((H,W,3),np.float32); aw=np.zeros((H,W),np.float32); tr=np.ones((H,W),np.float32); nc=len(edg)
    for b in prange(NB):                                                # por franjas de la imagen: poca memoria y un hilo por franja
        y0=H*b//NB; y1=H*(b+1)//NB; B=np.zeros((y1-y0,W,nc,4),np.float32)
        for i in range(P0.shape[0]):
            if max(P0[i,1],P1[i,1])<y0-1 or min(P0[i,1],P1[i,1])>y1+1: continue
            ex=P1[i,0]-P0[i,0]; ey=P1[i,1]-P0[i,1]; L=math.hypot(ex,ey); n=int(L*2)+1
            for k in range(n):
                f=(k+0.5)/n; x=P0[i,0]+ex*f-0.5; y=P0[i,1]+ey*f-0.5; ix=int(math.floor(x)); iy=int(math.floor(y))
                if ix<0 or iy<0 or ix>=W-1 or iy>=H-1 or iy+1<y0 or iy>=y1: continue
                z=Z0[i]+(Z1[i]-Z0[i])*f; u=x-ix; v=y-iy; a0=(W0[i]+(W1[i]-W0[i])*f)*L/n                  # cobertura = ancho x largo de la muestra
                for q in range(4):
                    dx=q&1; dy=q>>1; X=ix+dx; Y=iy+dy
                    if Y<y0 or Y>=y1 or z<zb[Y,X]-0.0015: continue
                    a=a0*(u if dx else 1-u)*(v if dy else 1-v); d=zf[Y,X]-z; c=0
                    if d>=edg[nc-1]: c=nc-2; t=1.0
                    elif d<=0: t=0.0
                    else:
                        while d>edg[c+1]: c+=1
                        t=(d-edg[c])/(edg[c+1]-edg[c])
                    for e in range(2):
                        w=a*(t if e else 1-t)
                        if w<=0: continue
                        for m in range(3): B[Y-y0,X,c+e,m]+=w*(C0[i,m]+(C1[i,m]-C0[i,m])*f)
                        B[Y-y0,X,c+e,3]+=w
        for Y in range(y0,y1):
            for X in range(W):
                T=1.0
                for c in range(nc):
                    A=B[Y-y0,X,c,3]
                    if A<=0: continue
                    q=min(A,1.0); o=T*q                                 # en una capa fina los pelos van uno al lado del otro: tapan lo que miden (con exp(-A) un pelo entero dejaba pasar 37 %)
                    for m in range(3): ac[Y,X,m]+=o*B[Y-y0,X,c,m]/A
                    T*=1-q
                    if T<1e-3: break
                tr[Y,X]=T; aw[Y,X]=1-T
    return ac,aw,tr
def dibujar(P0,P1,Z0,Z1,C0,C1,W0,W1,zb,W,H):
    """cada pelo tapa lo que tiene atras segun cuanto pixel cubre de verdad (capas de adelante hacia atras) y se reparte entre los 4 pixeles
    vecinos: el pelo fino se ve fino y se corre suave al mover la camara. Antes: un pixel entero por muestra y mezcla de 3 mm de fondo."""
    zf=_frente_pant(P0,P1,Z0,Z1,zb,W,H); k=np.ones((7,7),np.uint8); zf=cv2.dilate(zf,k); hay=(zf>-1e8).astype(np.float32); g=cv2.GaussianBlur(np.where(hay>0,zf,0),(0,0),2.5)/np.maximum(cv2.GaussianBlur(hay,(0,0),2.5),1e-3)
    return _componer(P0,P1,Z0,Z1,C0,C1,W0,W1,zb,np.where(hay>0,g,-1e9).astype(np.float32),W,H,CAPAS,int(os.environ.get('FRANJAS','12')))
