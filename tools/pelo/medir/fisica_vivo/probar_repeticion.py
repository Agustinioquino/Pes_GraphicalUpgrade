# el pelo en repeticiones, camara lenta, para atras, pausa y cortes (hairsim_pose.h Track, lo mismo que corre la DLL): probar_repeticion.py carpeta_ref carpeta_de_juego.npz
# primero "se juega" la animacion a 60 FPS y despues se la vuelve a mostrar de distintas formas; el pelo tiene que quedar como en ese momento del juego y sin saltos.
# CADA=8 = 1 de cada 8 mechones; CUANTO=0.004 = la repeticion guarda la posicion de a 4 mm
import os,sys,ctypes as C,numpy as np
d=sys.argv[1]; J=np.load(sys.argv[2]+'/juego.npz'); L=C.CDLL(os.path.join(os.path.dirname(os.path.abspath(__file__)),'hlsl_sim.so')); L.hs_crear.restype=C.c_void_p
H,P=J['hebras'],np.ascontiguousarray(J['nodos'],np.float32); H=H[H['cid']%int(os.environ.get('CADA','8'))==0].copy(); Ns=len(H); NC=int(H['cid'].max())+1; mt=np.load(d+'/const.npz')['mats'].astype(np.float32); DT=1/120; f=C.c_float; vp=lambda a:a.ctypes.data_as(C.c_void_p); T=(len(mt)-4)*DT; Q=float(os.environ.get('CUANTO','0'))
W=np.array([2,4,1,-0.87,0.06,0.5],np.float32)
def pose(t,rep=False):
    u=np.clip(t,0,T-DT)/DT+2; k=min(int(u),len(mt)-2); a=u-k; m=mt[k]*(1-a)+mt[k+1]*a; U,_,V=np.linalg.svd(m[:9].reshape(3,3)); p=m[9:].copy()
    if rep and Q: p=np.round(p/Q)*Q
    return np.ascontiguousarray(np.r_[(U@V).ravel(),p].astype(np.float32))
class Juego:
    def __init__(s): s.h=C.c_void_p(L.hs_crear(len(P))); s.game=s.real=0.; s.cur=0.; s.info=np.zeros(8)
    def cuadro(s,m,dg=0,dr=1/60,cur=None,vis=1,rate=1.):
        s.game+=dg; s.real+=dr; ok=cur is not None; X=np.zeros((Ns,3),np.float32); L.hs_vivo(s.h,vp(H),Ns,NC,vp(P),vp(m),vp(W),C.c_double(s.game),C.c_double(s.real),f(cur if ok else 0),int(ok),f(rate),vis,vp(X),vp(s.info)); return X
FP=1/60; N=int(T/FP); p95=lambda a,b:np.percentile(np.linalg.norm(a-b,axis=-1),95)*1000
def jugar():
    g=Juego(); V=[g.cuadro(pose(i*FP),FP if i else 0,cur=0.) for i in range(N)]; return g,V
def en(V,t): u=np.clip(t/FP,0,N-1); k=min(int(u),N-2); a=u-k; return V[k]*(1-a)+V[k+1]*a
g,V=jugar(); base=max(p95(V[i],V[i-1]) for i in range(20,N)); print('%s: %d hebras, %.1f s jugados; lo mas rapido que se mueve la punta jugando: %.1f mm por cuadro (p95)'%(os.path.basename(d),Ns,T,base))
lejos=pose(0).copy(); lejos[9:]+=np.array([20,0,9],np.float32)
def prueba(nombre,plan,g=None,desde=0,cursor=True,**k):          # plan = tiempos de la animacion cuadro por cuadro
    if g is None:
        g,_=jugar(); 
        for i in range(30): m=lejos.copy(); m[9]+=i*0.05; g.cuadro(m,FP,cur=0.)          # Messi sigue en otra parte de la cancha
    err=[];sal=[];ant=None;ta=None;pa=[]; mx=0
    for t in plan:
        X=g.cuadro(pose(t,True),0,cur=1000+t*60 if cursor else None,**k); mx=max(mx,g.info[2]); pa.append(g.info[2]); err.append(p95(X,en(V,t)))
        if ant is not None: sal.append(p95(X,ant)-p95(en(V,t),en(V,ta)))
        ant,ta=X,t
    print('%-46s contra el juego: 1er cuadro %.1f, tipico %.1f, peor %.1f mm | salto de mas entre cuadros: peor %.1f mm | arranques con / sin recorrido %d / %d, pasos por cuadro: max %d, promedio %.1f'%(nombre,err[0],np.median(err),max(err),max(sal),g.info[3],g.info[4],mx,np.mean(pa[1:]))); return g
a,b=0.35*T,0.9*T; r=lambda v:np.arange(a,b,FP*v)
def seguida(nombre,cuadros,g=None):  # cuadros = (t, dt del juego, dt real, cursor, se dibuja): compara con lo jugado y busca saltos mientras la imagen es seguida
    g=g or Juego(); err=[];sal=[];ant=None
    for t,dg,dr,cur,vis,corte in cuadros:
        X=g.cuadro(pose(t),dg,dr,cur,vis)
        if not vis or corte: ant=None
        if vis:
            err.append(p95(X,en(V,t)))
            if ant is not None: sal.append(p95(X,ant[0])-p95(en(V,t),en(V,ant[1])))
            ant=(X,t)
    err=np.array(err); print('%-46s contra el juego: tipico %.1f, peor desde 0.3 s %.1f mm | salto de mas entre cuadros: peor %.1f mm | arranques con / sin recorrido %d / %d'%(nombre,np.median(err),err[18:].max(),max(sal),g.info[3],g.info[4]))
if os.environ.get('SOLO')=='3':
    rg=np.random.default_rng(3); n=int(T/FP); seguida('jugando: la camara lo pierde 0.4 s y vuelve',[(i*FP,FP*(i>0),FP,0.,not 40<=i<64,i==64) for i in range(n)])
    seguida('jugando: tirones de 0.1 y 0.25 s',[(t,d,d,0.,1,0) for t,d in zip(*(lambda D:(np.cumsum(D)-D[0],D))(np.where(np.arange(int(T/FP)-20)==30,.1,np.where(np.arange(int(T/FP)-20)==60,.25,FP))))])
    seguida('jugando: 144 FPS, juego a 60',[(np.floor(i*60/144+1e-6)/60,(np.floor(i*60/144+1e-6)-np.floor((i-1)*60/144+1e-6))/60 if i else 0,1/144,0.,1,0) for i in range(int(T*144)-2)])
    seguida('jugando: 30 FPS',[(i/30,1/30*(i>0),1/30,0.,1,0) for i in range(int(T*30)-1)])
    seguida('jugando: pausa de 0.5 s',[(min(i,50)*FP+max(i-80,0)*FP,FP*(0<i<=50 or i>80),FP,0.,1,0) for i in range(n+25)])
    g=Juego(); g.cuadro(lejos,0,cur=0.); seguida('corte a una jugada nunca vista',[(i*FP,FP,FP,0.,1,i==int(.35*N)) for i in range(int(.35*N),N)],g)
    g=jugar()[0]; seguida('pausa, repeticion y vuelta al partido',[(a+i*FP,0,FP,1000+i,1,i==0) for i in range(40)]+[(a+39*FP,0,FP,1039.,1,0)]*20+[(a+39*FP-i*FP*.5,0,FP,1039-i*.5,1,0) for i in range(30)]+[((N-1)*FP-.02,0,FP,1024.5,1,1)],g)
elif os.environ.get('SOLO')!='2':
    prueba('repeticion normal',r(1)); prueba('camara lenta x0.25',r(.25)); prueba('camara lenta x0.06',r(.06)[:400])
    prueba('para atras x1',r(1)[::-1]); prueba('para atras lento x0.25',r(.25)[::-1])
else:
    z=np.r_[r(1)[:40],r(.5)[80:20:-1],[r(.5)[21]]*30,r(.25)[42:160],r(1)[40:10:-1],r(1)[10:]]; prueba('ida, vuelta, pausa, lento, vuelta, ida',z); prueba('adelanto rapido x4',r(4)); prueba('atras rapido x8',np.arange(a,b,FP*8)[::-1]) if b-a>1 else None
    prueba('sin cursor, reloj quieto (repeticion del gol)',r(1),cursor=False); prueba('sin cursor, lento x0.5',r(.5),cursor=False,rate=.5); prueba('sin cursor, para atras',r(1)[::-1],cursor=False,rate=-1.)
