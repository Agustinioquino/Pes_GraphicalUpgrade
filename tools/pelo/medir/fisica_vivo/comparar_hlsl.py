# el archivo del juego (pes_hairsim.hlsli, compilado en C++) contra los cuadros de fisica35.py: comparar_hlsl.py carpeta [carpeta de juego.npz]
# FPS=60 (o 45, 90...): como en el juego, una pose por cuadro con la cantidad de pasos de hairsim_pose.h; IRREG=0.3 = cuadros desparejos; CADA=2 = 1 de cada 2 mechones
import os,sys,ctypes as C,numpy as np,time
d=sys.argv[1]; J=np.load((sys.argv[2] if len(sys.argv)>2 else d)+'/juego.npz'); H,P=J['hebras'],np.ascontiguousarray(J['nodos'],np.float32); q=np.load(d+'/const.npz'); L=C.CDLL(os.path.join(os.path.dirname(os.path.abspath(__file__)),'hlsl_sim.so')); L.hs_crear.restype=C.c_void_p
assert H.itemsize==112 and L.hs_tam()==112064; f=C.c_float; vp=lambda a:a.ctypes.data_as(C.c_void_p); h=C.c_void_p(L.hs_crear(len(P))); ca=int(os.environ.get('CADA','1')); SEL=np.flatnonzero(H['cid']%ca==0); H=H[SEL].copy(); Ns=len(H); NC=int(H['cid'].max())+1; Ref=np.load(d+'/frames.npy',mmap_mode='r'); mt=q['mats'].astype(np.float32); DT=1/120; W=[float(x) for x in os.environ.get('VIENTO','2,4,1').split(',')]
def paso(i,zk,mem,reset=0):
    m=np.ascontiguousarray(mt[i+1:i+4]); t=i*DT; w=viento(t); L.hs_paso(h,vp(H),Ns,NC,vp(P),vp(m),vp(w),f(t),f(DT),f(zk),mem,reset)
FPS=float(os.environ.get('FPS','0')); IR=float(os.environ.get('IRREG','0')); saltos=0; rg=np.random.default_rng(1)
def pose(t):                        # mats[k] = cabeza en (k - 2) / 120 s
    u=t/DT+2; k=min(int(u),len(mt)-2); a=u-k; m=mt[k]*(1-a)+mt[k+1]*a; R=m[:9].reshape(3,3); U,_,V=np.linalg.svd(R); return np.ascontiguousarray(np.r_[(U@V).ravel(),m[9:]].astype(np.float32))
if os.environ.get('VIENTO37'): sys.path.insert(0,os.environ.get('CODIGO','.')); import viento37
def viento(t):                      # VIENTO37=1: la prueba de viento por etapas
    if os.environ.get('VIENTO37'): a=np.radians(viento37.direccion(t)); v=viento37.vel(t); return np.array([0.75*v,0.5*v,1,np.sin(a),0.06,np.cos(a)],np.float32)
    a=np.radians(-60+25*np.sin(2*np.pi*t/7)); return np.array(W+[np.sin(a),0.06,np.cos(a)],np.float32)
if FPS: L.hs_cuadro(h,vp(H),Ns,NC,vp(P),vp(pose(0)),vp(viento(0)),f(0),int(os.environ.get('ARRANQUE','8'))); tg=0.0
else:
    for k in range(90): paso(2,3.0,0,int(k==0))
t0=time.time(); X=np.zeros((Ns,3),np.float32); tip=H['n'].astype(int)-1; X0=q['X0'][SEL,tip]; PE=[]; mv=[]
for k in range(len(Ref)):
    if FPS:                          # mismos instantes: el paso i de la vista termina con la cabeza en (i + 1) / 120 s
        te=(k*4+5)*DT
        while tg<te-1e-6:
            d_=min((1/FPS)*(1+IR*rg.uniform(-1,1)),te-tg); d_=te-tg if te-tg-d_<0.3/FPS else d_; tg+=d_; saltos+=L.hs_cuadro(h,vp(H),Ns,NC,vp(P),vp(pose(tg)),vp(viento(tg)),f(d_),0)<0
    else:
        for s in range(4): paso(k*4+s+1,1.0,1)
    L.hs_puntas(h,vp(H),Ns,vp(P),vp(X)); r=Ref[k][SEL,tip]; e=np.linalg.norm(X-r,axis=-1)*1000; PE.append(np.r_[np.percentile(e,[50,95]),e.max()]); mv.append(np.r_[np.percentile(np.linalg.norm(r-X0,axis=-1)*1000,[50,95]),np.percentile(np.linalg.norm(X-X0,axis=-1)*1000,[50,95])])
PE,mv=np.array(PE),np.array(mv); print('%s%s: %d cuadros, %d hebras. Movimiento de la punta (p50 / p95, peor cuadro): vista previa %.1f / %.1f mm, juego %.1f / %.1f mm. Diferencia: p50 %.2f, p95 %.2f, peor p95 %.2f, max %.1f mm (peor cuadro %d; desde 0.5 s: p95 %.2f, max %.1f). %.0f ms por paso'%(os.path.basename(d),' a %g FPS (%d saltos)'%(FPS,saltos) if FPS else '',len(Ref),Ns,mv[:,0].max(),mv[:,1].max(),mv[:,2].max(),mv[:,3].max(),PE[:,0].mean(),PE[:,1].mean(),PE[:,1].max(),PE[:,2].max(),PE[:,1].argmax(),PE[15:,1].max(),PE[15:,2].max(),(time.time()-t0)/len(Ref)/4*1000))
