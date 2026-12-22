# el archivo del juego (pes_hairsim.hlsli, compilado en C++) contra los cuadros de fisica35.py: comparar_hlsl.py carpeta [carpeta de juego.npz]
import os,sys,ctypes as C,numpy as np,time
d=sys.argv[1]; J=np.load((sys.argv[2] if len(sys.argv)>2 else d)+'/juego.npz'); H,P=J['hebras'],np.ascontiguousarray(J['nodos'],np.float32); q=np.load(d+'/const.npz'); L=C.CDLL(os.path.join(os.path.dirname(os.path.abspath(__file__)),'hlsl_sim.so')); L.hs_crear.restype=C.c_void_p
assert H.itemsize==112 and L.hs_tam()==112064; f=C.c_float; vp=lambda a:a.ctypes.data_as(C.c_void_p); h=C.c_void_p(L.hs_crear(len(P))); Ns=len(H); NC=int(H['cid'].max())+1; Ref=np.load(d+'/frames.npy',mmap_mode='r'); mt=q['mats'].astype(np.float32); DT=1/120; W=[float(x) for x in os.environ.get('VIENTO','2,4,1').split(',')]
def paso(i,zk,mem,reset=0):
    m=np.ascontiguousarray(mt[i+1:i+4]); t=i*DT; a=np.radians(-60+25*np.sin(2*np.pi*t/7)); w=np.array(W+[np.sin(a),0.06,np.cos(a)],np.float32); L.hs_paso(h,vp(H),Ns,NC,vp(P),vp(m),vp(w),f(t),f(DT),f(zk),mem,reset)
for k in range(90): paso(2,3.0,0,int(k==0))
t0=time.time(); X=np.zeros((Ns,3),np.float32); I=np.arange(Ns); tip=H['n'].astype(int)-1; X0=q['X0'][I,tip]; PE=[]; mv=[]
for k in range(len(Ref)):
    for s in range(4): paso(k*4+s+1,1.0,1)
    L.hs_puntas(h,vp(H),Ns,vp(P),vp(X)); r=Ref[k][I,tip]; e=np.linalg.norm(X-r,axis=-1)*1000; PE.append(np.r_[np.percentile(e,[50,95]),e.max()]); mv.append(np.r_[np.percentile(np.linalg.norm(r-X0,axis=-1)*1000,[50,95]),np.percentile(np.linalg.norm(X-X0,axis=-1)*1000,[50,95])])
PE,mv=np.array(PE),np.array(mv); print('%s: %d cuadros, %d hebras. Movimiento de la punta (p50 / p95, peor cuadro): vista previa %.1f / %.1f mm, juego %.1f / %.1f mm. Diferencia: p50 %.2f, p95 %.2f, peor p95 %.2f, max %.1f mm. %.0f ms por paso'%(os.path.basename(d),len(Ref),Ns,mv[:,0].max(),mv[:,1].max(),mv[:,2].max(),mv[:,3].max(),PE[:,0].mean(),PE[:,1].mean(),PE[:,1].max(),PE[:,2].max(),(time.time()-t0)/len(Ref)/4*1000))
